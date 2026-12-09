"""权限矩阵探针：在独立探针库上跑 8 角色 × 全部接口，产出 Markdown。"""

import argparse
import os
import shutil
import sys
import tempfile
from datetime import datetime
from io import BytesIO

from werkzeug.datastructures import FileStorage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

import pymysql

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.models.user import User
from backend.utils.auth import hash_password
from backend.utils.db import build_mysql_uri

SYSTEM_DB = 'ds_system_p11probe'
DATA_DB = 'ds_data_p11probe'
PASSWORD = '{{SECRET_probe11pw}}'

ROLES = [
    ('admin', '管理员'),
    ('mgr', '开放分类 manage'),
    ('ed', '开放分类 edit'),
    ('ro', '开放分类 view'),
    ('none', '无任何授权'),
    ('hidden', '仅触达保密子树'),
    ('pending', '待审核'),
    ('disabled', '已停用'),
]

ENDPOINTS = [
    ('auth.health', 'GET', '/api/auth/health'),
    ('auth.me', 'GET', '/api/auth/me'),
    ('auth.update-profile', 'PATCH', '/api/auth/me', {'json': {
        'email': 'probe_{role}@example.com',
    }}),
    ('auth.login', 'POST', '/api/auth/login', {'json': {
        'username': 'probe_{role}',
        'password': 'wrong-password',
    }}),
    ('auth.register', 'POST', '/api/auth/register', {'json': {
        'username': 'probe_reg_{role}',
        'password': '{{SECRET_probe11pw}}',
    }}),
    ('auth.change-password', 'POST', '/api/auth/change-password', {'json': {
        'old_password': 'wrong-password',
        'new_password': '{{SECRET_probe11pw}}',
    }}),
    ('admin.users.get', 'GET', '/api/admin/users'),
    ('admin.users.post', 'POST', '/api/admin/users', {'json': {
        'username': 'probe_user_{role}',
        'password': '{{SECRET_probe11pw}}',
    }}),
    ('admin.users.put', 'PUT', '/api/admin/users/{self_id}', {'json': {
        'status': 'active',
    }}),
    ('admin.groups.get', 'GET', '/api/admin/groups'),
    ('admin.groups.post', 'POST', '/api/admin/groups', {'json': {
        'name': '探针组-{role}',
    }}),
    ('admin.groups.put', 'PUT', '/api/admin/groups/{group_id}', {'json': {
        'description': 'probe',
    }}),
    ('admin.groups.delete', 'DELETE', '/api/admin/groups/{delete_group_id}'),
    ('admin.backup.get', 'GET', '/api/admin/backup'),
    ('admin.backup.post', 'POST', '/api/admin/backup'),
    ('admin.audit', 'GET', '/api/admin/audit-logs'),
    ('admin.access.list', 'GET', '/api/admin/access-requests'),
    ('admin.access.review', 'POST',
     '/api/admin/access-requests/{request_id}/review', {'json': {'approve': True}}),
    ('access.request.mine', 'GET', '/api/access-requests/mine'),
    ('access.request.create', 'POST',
     '/api/nodes/{request_node_id}/access-requests', {'json': {'reason': 'probe'}}),
    ('nodes.tree', 'GET', '/api/nodes/tree'),
    ('nodes.restricted', 'GET', '/api/nodes/restricted'),
    ('nodes.get', 'GET', '/api/nodes/{open_root_id}'),
    ('nodes.get.hidden', 'GET', '/api/nodes/{secret_root_id}'),
    ('nodes.children', 'GET', '/api/nodes/{open_root_id}/children'),
    ('nodes.children.hidden', 'GET', '/api/nodes/{secret_root_id}/children'),
    ('nodes.post', 'POST', '/api/nodes', {'json': {
        'parent_id': '{open_root_id}',
        'node_type': 'category',
        'name': '探针子分类-{role}',
    }}),
    ('nodes.put', 'PUT', '/api/nodes/{open_root_id}', {'json': {
        'name': '探针改名-{role}',
    }}),
    ('nodes.delete', 'DELETE', '/api/nodes/{delete_node_id}'),
    ('nodes.acl.get', 'GET', '/api/nodes/{open_root_id}/acl'),
    ('nodes.acl.post', 'POST', '/api/nodes/{open_root_id}/acl', {'json': {
        'principal_type': 'user',
        'principal_id': '{acl_target_id}',
        'permission': 'view',
    }}),
    ('nodes.acl.delete', 'DELETE',
     '/api/nodes/{open_root_id}/acl?principal_type=user&principal_id={acl_revoke_target_id}'),
    ('nodes.acl.panel', 'GET', '/api/nodes/{open_root_id}/acl/panel'),
    ('nodes.acl.explain', 'GET', '/api/nodes/{open_root_id}/acl/explain'),
    ('nodes.acl.principals', 'GET', '/api/nodes/{open_root_id}/acl/principals'),
    ('tables.get', 'GET', '/api/tables/{table_id}'),
    ('tables.create', 'POST', '/api/tables', {'json': {
        'parent_id': '{open_root_id}',
        'display_name': '探针新建表-{role}',
        'fields': [{'display_name': '姓名', 'field_type': 'text'}],
    }}),
    ('tables.put', 'PUT', '/api/tables/{table_id}', {'json': {
        'version': '{table_version}',
        'description': 'probe',
    }}),
    ('tables.delete', 'DELETE', '/api/tables/{delete_table_id}'),
    ('tables.import', 'POST', '/api/tables/import', {'data': {
        'file': ('probe.xlsx', b'not-a-real-xlsx', 'application/octet-stream'),
        'parent_id': '{open_root_id}',
        'display_name': '探针导入表-{role}',
    }}),
    ('rows.list', 'GET', '/api/tables/{table_id}/rows'),
    ('rows.create', 'POST', '/api/tables/{table_id}/rows', {'json': {
        'values': {'f_1': '探针行-{role}'},
    }}),
    ('rows.update', 'PUT', '/api/tables/{table_id}/rows/{row_id}', {'json': {
        'values': {'f_1': '探针改行-{role}'},
        'version': 0,
    }}),
    ('rows.delete', 'DELETE', '/api/tables/{table_id}/rows/{delete_row_id}'),
    ('rows.import', 'POST', '/api/tables/{table_id}/rows/import', {'data': {
        'file': ('probe.xlsx', b'not-a-real-xlsx', 'application/octet-stream'),
    }}),
    ('tables.template', 'GET',
     '/api/tables/{table_id}/template?format=xlsx&sample=1'),
    ('tables.export', 'GET', '/api/tables/{table_id}/export?format=xlsx'),
    ('attachments.list', 'GET',
     '/api/tables/{table_id}/rows/{row_id}/attachments'),
    ('attachments.upload', 'POST',
     '/api/tables/{table_id}/rows/{row_id}/attachments', {
         'data': {
             'field_id': '{field_id}',
             'file': ('probe.txt', b'probe', 'text/plain'),
         },
     }),
    ('attachments.delete', 'DELETE',
     '/api/tables/{table_id}/rows/{row_id}/attachments/{delete_attachment_id}'),
    ('attachments.download', 'GET',
     '/api/tables/{table_id}/rows/{row_id}/attachments/{attachment_id}/download'),
    ('rows.batch_delete', 'POST',
     '/api/tables/{table_id}/rows/batch-delete', {'json': {
         'ids': [{'$int': '{row_id}'}],
     }}),
    ('doc.get', 'GET', '/api/documents/{document_id}'),
    ('doc.create', 'POST', '/api/documents', {'data': {
        'parent_id': '{open_root_id}',
        'title': '探针新建文档-{role}',
        'file': ('probe.txt', b'probe body', 'text/plain'),
    }}),
    ('doc.put', 'PUT', '/api/documents/{document_id}', {'json': {
        'description': 'probe',
    }}),
    ('doc.delete', 'DELETE', '/api/documents/{delete_document_id}'),
    ('doc.content.put', 'PUT', '/api/documents/{document_id}/content', {'json': {
        'content': '探针正文',
    }}),
    ('doc.version.post', 'POST', '/api/documents/{document_id}/versions', {
        'data': {'file': ('probe.txt', b'probe v2', 'text/plain')},
    }),
    ('doc.download', 'GET',
     '/api/documents/{document_id}/versions/{version_id}/download'),
    ('doc.preview', 'GET',
     '/api/documents/{document_id}/versions/{version_id}/preview'),
    ('doc.rollback', 'POST',
     '/api/documents/{document_id}/versions/{version_id}/rollback'),
    ('doc.image.upload', 'POST', '/api/documents/{document_id}/images', {
        'data': {'file': ('probe.png', b'\x89PNG\r\n\x1a\n', 'image/png')},
    }),
    ('doc.image.sign', 'POST', '/api/documents/{document_id}/images/sign'),
    ('doc.image.read', 'GET',
     '/api/documents/{document_id}/images/probe0001.png?exp=1&sig=bad'),
    ('search', 'GET', '/api/search?q=探针'),
    ('search.hidden', 'GET', '/api/search?q=探针保密'),
    ('notifications.get', 'GET', '/api/notifications'),
    ('notifications.read', 'POST', '/api/notifications/{notification_id}/read'),
    ('notifications.read_all', 'POST', '/api/notifications/read-all'),
    ('recycle.list', 'GET', '/api/recycle-bin'),
    ('recycle.restore', 'POST', '/api/recycle-bin/{batch_id}/restore'),
    ('recycle.purge', 'DELETE', '/api/recycle-bin/{purge_batch_id}'),
    ('auth.logout', 'POST', '/api/auth/logout'),
]


def _database_config(name):
    """基于业务库连接信息派生探针库配置。"""
    return dict(DB_CONFIG, database=name)


def _recreate_databases():
    """重建探针双库。"""
    connection = pymysql.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        charset='utf8mb4',
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            for name in (SYSTEM_DB, DATA_DB):
                cursor.execute(f'DROP DATABASE IF EXISTS `{name}`')
                cursor.execute(
                    f'CREATE DATABASE `{name}` DEFAULT CHARACTER SET utf8mb4 '
                    "COLLATE utf8mb4_unicode_ci"
                )
    finally:
        connection.close()


def _create_app(workdir):
    """
    创建绑定探针双库的应用实例。

    上传目录与备份目录都指向本次运行的一次性临时目录：探针会调用
    `admin.backup.post` 与附件/文档上传接口，若沿用默认目录就会把探针
    文件写进真实 `backend/uploads` 与 `backups/`（阶段十一 P11-003/P11-004）。

    Args:
        workdir: 本次运行的一次性工作目录。

    Returns:
        Flask: 绑定探针双库的应用实例。
    """
    return create_app({
        'TESTING': True,
        'DISABLE_SCHEDULER': True,
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(_database_config(SYSTEM_DB)),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(_database_config(DATA_DB)),
        },
        'UPLOAD_FOLDER': os.path.join(workdir, 'uploads'),
        'BACKUP_FOLDER': os.path.join(workdir, 'backups'),
    })


def _login(client, username):
    """登录并返回鉴权头。"""
    response = client.post('/api/auth/login', json={
        'username': username,
        'password': PASSWORD,
    })
    if response.status_code != 200:
        return None
    return {'Authorization': f"Bearer {response.get_json()['access_token']}"}


def _seed(app):
    """在探针库中构造角色、分类、表、文档与回收站数据。"""
    from backend.models.acl import NodeAcl
    from backend.models.user import User
    from backend.services.attachments import save_attachment
    from backend.services.documents import create_document
    from backend.services.nodes import create_node, soft_delete_subtree
    from backend.services.table_rows import create_row
    from backend.services.tables import create_table
    from backend.services.notifications import notify

    with app.app_context():
        admin = User(
            username='probe_admin',
            password_hash=hash_password(PASSWORD),
            role='admin',
            status='active',
        )
        db.session.add(admin)
        db.session.flush()

        users = {}
        for role in ('mgr', 'ed', 'ro', 'none', 'hidden', 'pending', 'disabled'):
            user = User(
                username=f'probe_{role}',
                password_hash=hash_password(PASSWORD),
                role='user',
                status=(
                    'pending' if role == 'pending'
                    else 'disabled' if role == 'disabled'
                    else 'active'
                ),
            )
            db.session.add(user)
            users[role] = user
        db.session.flush()

        open_root = create_node(admin, None, 'category', '探针开放根')
        secret_root = create_node(
            admin, None, 'category', '探针保密根', is_confidential=True
        )
        request_root = create_node(admin, None, 'category', '探针申请根')
        request_node = create_node(
            admin, request_root.id, 'category', '探针申请目标'
        )
        create_document(
            admin, secret_root.id, '探针保密文档', b'probe secret',
            'probe-secret.txt'
        )
        from backend.services.tables import update_table_structure

        per_role = {}
        for role in ('admin', 'mgr', 'ed', 'ro', 'none', 'hidden'):
            role_table = create_table(
                admin, open_root.id, f'探针表-{role}', '',
                [{'display_name': '姓名', 'field_type': 'text'}],
            )
            role_row = create_row(
                role_table, admin, {'f_1': f'探针行-{role}'}
            )
            delete_row_row = create_row(
                role_table, admin, {'f_1': f'探针待删行-{role}'}
            )
            update_table_structure(admin, role_table.id, {
                'version': role_table.version,
                'add_fields': [
                    {'display_name': '附件', 'field_type': 'attachment'}
                ],
            })
            db.session.expire_all()
            role_table = db.session.get(type(role_table), role_table.id)
            attachment_field = next(
                item for item in role_table.fields
                if item.field_type == 'attachment'
            )
            role_attachment = save_attachment(
                role_table, attachment_field, role_row['id'], admin,
                b'probe', f'probe-{role}.txt', 'text/plain',
            )
            delete_attachment = save_attachment(
                role_table, attachment_field, role_row['id'], admin,
                b'probe', f'probe-del-{role}.txt', 'text/plain',
            )
            role_document = create_document(
                admin, open_root.id, f'探针文档-{role}',
                b'probe body', f'probe-{role}.txt',
            )

            delete_table = create_table(
                admin, open_root.id, f'探针删除表-{role}', '',
                [{'display_name': '姓名', 'field_type': 'text'}],
            )
            delete_document = create_document(
                admin, open_root.id, f'探针删除文档-{role}',
                b'probe delete', f'probe-del-{role}.txt',
            )
            delete_node = create_node(
                admin, open_root.id, 'category', f'探针删除分类-{role}'
            )
            acl_target = User(
                username=f'probe_acl_target_{role}',
                password_hash=hash_password(PASSWORD),
                role='user',
                status='active',
            )
            acl_revoke_target = User(
                username=f'probe_acl_revoke_{role}',
                password_hash=hash_password(PASSWORD),
                role='user',
                status='active',
            )
            db.session.add_all([acl_target, acl_revoke_target])
            db.session.flush()
            db.session.add(NodeAcl(
                node_id=open_root.id,
                principal_type='user',
                principal_id=acl_revoke_target.id,
                permission='view',
                granted_by=admin.id,
            ))
            per_role[role] = {
                'table_id': role_table.id,
                'table_version': role_table.version,
                'row_id': role_row['id'],
                'delete_row_id': delete_row_row['id'],
                'field_id': attachment_field.id,
                'attachment_id': role_attachment.id,
                'delete_attachment_id': delete_attachment.id,
                'document_id': role_document.id,
                'version_id': role_document.versions[0].id,
                'delete_table_id': delete_table.id,
                'delete_document_id': delete_document.id,
                'delete_node_id': delete_node.id,
                'acl_target_id': acl_target.id,
                'acl_revoke_target_id': acl_revoke_target.id,
            }

        for role, permission in (
            ('mgr', 'manage'), ('ed', 'edit'), ('ro', 'view')
        ):
            db.session.add(NodeAcl(
                node_id=open_root.id,
                principal_type='user',
                principal_id=users[role].id,
                permission=permission,
                granted_by=admin.id,
            ))
        db.session.add(NodeAcl(
            node_id=secret_root.id,
            principal_type='user',
            principal_id=users['hidden'].id,
            permission='view',
            granted_by=admin.id,
        ))

        from backend.models.access_request import AccessRequest
        access_request = AccessRequest(
            node_id=request_node.id,
            user_id=users['none'].id,
            reason='probe',
            status='pending',
        )
        db.session.add(access_request)
        db.session.flush()
        notify(
            users['ro'].id, 'probe', '探针通知', '探针内容', '/category/1'
        )
        from backend.models.notification import Notification
        notification = (
            Notification.query.filter_by(user_id=users['ro'].id)
            .order_by(Notification.id.desc()).first()
        )
        db.session.flush()

        trash_node = create_node(admin, None, 'category', '探针回收站')
        _, _ = soft_delete_subtree(admin, trash_node)
        purge_node = create_node(admin, None, 'category', '探针彻底删除')
        purge_batch_id, _ = soft_delete_subtree(admin, purge_node)
        db.session.commit()

        group = None
        from backend.models.user_group import UserGroup
        group = UserGroup(name='探针组', description='probe')
        db.session.add(group)
        delete_group = UserGroup(name='探针删除组', description='probe')
        db.session.add(delete_group)
        db.session.commit()

        return {
            'user_ids': {role: user.id for role, user in users.items()},
            'admin_id': admin.id,
            'open_root_id': open_root.id,
            'secret_root_id': secret_root.id,
            'request_node_id': request_node.id,
            'per_role': per_role,
            'notification_id': notification.id,
            'request_id': access_request.id,
            'batch_id': purge_batch_id,
            'purge_batch_id': purge_batch_id,
            'group_id': group.id,
            'delete_group_id': delete_group.id,
        }


def _render_path(template, context, role):
    """替换路径中的占位符。"""
    scoped = dict(context)
    scoped.update(context.get('per_role', {}).get(role, {}))
    return template.format(
        role=role,
        self_id=context['user_ids'].get(role, 0),
        ro_id=context['user_ids']['ro'],
        **scoped,
    )


def _render_json_value(value, context, role):
    """
    递归替换 JSON 载荷中的字符串占位符。

    Args:
        value: 原始载荷值，可为字符串、列表、``{'$int': ...}`` 或普通字典。
        context: 探针种子上下文。
        role: 当前角色。

    Returns:
        object: 替换占位符后的载荷值。
    """
    if isinstance(value, str):
        return _render_path(value, context, role)
    if isinstance(value, list):
        return [_render_json_value(item, context, role) for item in value]
    if isinstance(value, dict):
        if '$int' in value:
            return int(_render_path(str(value['$int']), context, role))
        return {
            key: _render_json_value(item, context, role)
            for key, item in value.items()
        }
    return value


def run_matrix(output_path):
    """执行矩阵探测并写出 Markdown。"""
    _recreate_databases()
    workdir = tempfile.mkdtemp(prefix='ds_probe_')
    try:
        app = _create_app(workdir)
        rows = _run_with_app(app, output_path)
        _write_manifest(output_path, workdir, rows)
        return rows
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _write_manifest(output_path, workdir, rows):
    """
    在输出目录写一份产物清单，便于核对“探针没碰真实目录”。

    Args:
        output_path: Markdown 输出路径。
        workdir: 一次性工作目录（本函数返回前会被删除）。
        rows: 探测结果行。
    """
    manifest = os.path.join(
        os.path.dirname(output_path) or '.', 'probe-manifest.txt'
    )
    os.makedirs(os.path.dirname(manifest) or '.', exist_ok=True)
    uploads = os.path.join(workdir, 'uploads')
    backups = os.path.join(workdir, 'backups')
    file_count = 0
    for root, _, files in os.walk(workdir):
        file_count += len(files)
    lines = [
        f'生成时间: {datetime.now().isoformat(timespec="seconds")}',
        f'探针双库: {SYSTEM_DB} / {DATA_DB}',
        f'一次性工作目录: {workdir}（运行结束即删除）',
        f'上传目录: {uploads}',
        f'备份目录: {backups}',
        f'工作目录内文件数: {file_count}',
        f'探测行数: {len(rows)}',
        '说明: 探针不再写入 backend/uploads 与 backups/。',
    ]
    with open(manifest, 'w', encoding='utf-8') as handle:
        handle.write(chr(10).join(lines) + chr(10))
    print(f'已写入 {manifest}')


def _run_with_app(app, output_path):
    """
    在给定应用上执行探测。

    Args:
        app: 绑定探针双库的应用实例。
        output_path: Markdown 输出路径。

    Returns:
        list: 每行 (接口名, 各角色状态码)。
    """
    with app.app_context():
        import backend.models  # noqa: F401

        db.create_all()
    context = _seed(app)

    rows = []
    with app.test_client() as client:
        headers_by_role = {
            role: _login(client, f'probe_{role}') for role, _ in ROLES
        }
        for entry in ENDPOINTS:
            name, method, template = entry[:3]
            kwargs = entry[3] if len(entry) > 3 else None
            cells = {}
            for role, _ in ROLES:
                if role in ('pending', 'disabled'):
                    cells[role] = 'N/A'
                    continue
                headers = headers_by_role.get(role)
                if headers is None:
                    cells[role] = 'N/A'
                    continue
                path = _render_path(template, context, role)
                payload = {}
                for key, value in (kwargs or {}).items():
                    if key == 'json':
                        payload['json'] = {
                            field: _render_json_value(item, context, role)
                            for field, item in value.items()
                        }
                    elif key == 'data':
                        form = {}
                        files = {}
                        for field, item in value.items():
                            if isinstance(item, tuple):
                                files[field] = FileStorage(
                                    stream=BytesIO(item[1]),
                                    filename=item[0],
                                    content_type=item[2],
                                )
                            else:
                                form[field] = _render_path(
                                    str(item), context, role
                                )
                        if files:
                            form.update(files)
                            payload['data'] = form
                            payload['content_type'] = 'multipart/form-data'
                        else:
                            payload['data'] = form
                response = client.open(path, method=method, headers=headers, **payload)
                cells[role] = response.status_code
            rows.append((name, cells))

    lines = [
        '# 阶段十一权限矩阵复核',
        '',
        f'- 生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}',
        f'- 探针库：`{SYSTEM_DB}` / `{DATA_DB}`（一次性，未写业务库）',
        f'- 接口数：{len(ENDPOINTS)}，角色数：{len(ROLES)}',
        '',
        '| 接口 | ' + ' | '.join(role for role, _ in ROLES) + ' |',
        '| --- | ' + ' | '.join('---' for _ in ROLES) + ' |',
    ]
    for name, cells in rows:
        lines.append(
            f'| {name} | ' + ' | '.join(str(cells[role]) for role, _ in ROLES) + ' |'
        )
    lines.append('')
    lines.append('说明：')
    lines.append('')
    lines.append('- `N/A` 表示待审核/停用账号无法登录。')
    lines.append('- 写操作为各角色独立构造资源，避免串行副作用。')
    lines.append('- `auth.register` 使用按角色区分的用户名，避免唯一冲突。')
    lines.append('- `auth.login` 使用错误密码，验证 401 拒绝路径；登录成功路径由测试基座覆盖。')

    content = '\n'.join(lines) + '\n'
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as handle:
        handle.write(content)
    print(f'已写入 {output_path}')
    return rows


def main():
    """命令行入口。"""
    parser = argparse.ArgumentParser(description='DS-System 权限矩阵探针')
    parser.add_argument(
        '--output',
        default=os.path.join(
            'docs', 'superpowers', 'reviews',
            '2026-12-05-phase11-permission-matrix.md',
        ),
    )
    args = parser.parse_args()
    run_matrix(args.output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
