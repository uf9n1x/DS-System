"""写入演示数据，便于首次查看前端效果。"""

import io
import os
import sys

from backend.app import create_app
from backend.extensions import db
from backend.models.node import Node
from backend.models.user import User
from backend.utils.auth import hash_password

DEMO_PASSWORD = 'Demo#2026'
DEMO_USERS = (
    ('zhangsan', '张三', 'analyst'),
    ('lisi', '李四', 'analyst'),
    ('wangwu', '王五', 'viewer'),
)


def _login(client, username, password):
    """登录并返回鉴权头。"""
    response = client.post(
        '/api/auth/login',
        json={'username': username, 'password': password},
    )
    if response.status_code != 200:
        raise RuntimeError(f'{username} 登录失败：{response.get_json()}')
    token = response.get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}


def _ensure_users():
    """创建演示用户，已存在则跳过。"""
    created = []
    for username, display, _role in DEMO_USERS:
        if User.query.filter_by(username=username).first():
            continue
        user = User(
            username=username,
            password_hash=hash_password(DEMO_PASSWORD),
            role='user',
            status='active',
        )
        db.session.add(user)
        created.append(display)
    db.session.commit()
    return created


def _ensure_category(client, headers, parent_id, name, confidential=False):
    """确保分类存在，返回节点 ID。"""
    existing = Node.query.filter_by(
        parent_id=parent_id, name=name, node_type='category'
    ).first()
    if existing:
        return existing.id
    response = client.post('/api/nodes', json={
        'parent_id': parent_id,
        'node_type': 'category',
        'name': name,
        'is_confidential': confidential,
    }, headers=headers)
    if response.status_code != 201:
        raise RuntimeError(f'创建分类 {name} 失败：{response.get_json()}')
    return response.get_json()['node']['id']


def _ensure_table(client, headers, parent_id, name, description, fields):
    """确保资料表存在，返回表 ID。"""
    node = Node.query.filter_by(
        parent_id=parent_id, name=name, node_type='table'
    ).first()
    if node:
        from backend.models.table_meta import TableMeta

        meta = TableMeta.query.filter_by(node_id=node.id).first()
        if meta:
            return meta.id
    response = client.post('/api/tables', json={
        'parent_id': parent_id,
        'display_name': name,
        'description': description,
        'fields': fields,
    }, headers=headers)
    if response.status_code != 201:
        raise RuntimeError(f'创建资料表 {name} 失败：{response.get_json()}')
    return response.get_json()['table']['id']


def _add_rows(client, headers, table_id, rows):
    """逐行写入演示数据，已存在则跳过。"""
    listed = client.get(
        f'/api/tables/{table_id}/rows?page_size=200', headers=headers
    )
    existing = {
        tuple(sorted(item['values'].items()))
        for item in listed.get_json().get('rows', [])
    }
    added = 0
    for values in rows:
        if tuple(sorted(values.items())) in existing:
            continue
        response = client.post(
            f'/api/tables/{table_id}/rows',
            json={'values': values},
            headers=headers,
        )
        if response.status_code != 201:
            raise RuntimeError(f'写入行失败：{response.get_json()}')
        added += 1
    return added


def _ensure_document(client, headers, parent_id, title, filename, content, description=''):
    """确保文档存在，返回文档 ID。"""
    node = Node.query.filter_by(
        parent_id=parent_id, name=title, node_type='document'
    ).first()
    if node:
        from backend.models.document import Document

        document = Document.query.filter_by(node_id=node.id).first()
        if document:
            return document.id
    response = client.post(
        '/api/documents',
        data={
            'parent_id': str(parent_id),
            'title': title,
            'description': description,
            'file': (io.BytesIO(content.encode('utf-8')), filename),
        },
        headers=headers,
        content_type='multipart/form-data',
    )
    if response.status_code != 201:
        raise RuntimeError(f'创建文档 {title} 失败：{response.get_json()}')
    return response.get_json()['document']['id']


def main():
    """写入演示数据并打印摘要。"""
    app = create_app()
    with app.app_context():
        created_users = _ensure_users()
        client = app.test_client()
        admin = User.query.filter_by(role='admin').first()
        if admin is None:
            print('未找到管理员账号，请先执行 init_db')
            return 1
        admin_password = os.getenv('ADMIN_PASSWORD')
        if not admin_password:
            print('请先设置 ADMIN_PASSWORD 环境变量为当前管理员密码')
            return 1
        headers = _login(client, admin.username, admin_password)

        root = _ensure_category(client, headers, None, '示例知识库')
        policy = _ensure_category(client, headers, root, '制度与规范')
        project = _ensure_category(client, headers, root, '项目资料')
        sensitive = _ensure_category(
            client, headers, root, '受保护资料', confidential=True
        )

        staff_id = _ensure_table(
            client, headers, policy, '人员信息表', '团队联系人示例数据',
            [
                {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
                {'display_name': '部门', 'field_type': 'text'},
                {'display_name': '职务', 'field_type': 'text'},
                {'display_name': '入职日期', 'field_type': 'date'},
                {'display_name': '在职', 'field_type': 'bool'},
            ],
        )
        rows_added = _add_rows(client, headers, staff_id, [
            {'f_1': '张三', 'f_2': '研判部', 'f_3': '高级分析师',
             'f_4': '2021-03-15', 'f_5': '是'},
            {'f_1': '李四', 'f_2': '研判部', 'f_3': '分析师',
             'f_4': '2023-07-01', 'f_5': '是'},
            {'f_1': '王五', 'f_2': '综合部', 'f_3': '资料管理员',
             'f_4': '2020-11-20', 'f_5': '是'},
            {'f_1': '赵六', 'f_2': '技术部', 'f_3': '开发工程师',
             'f_4': '2024-02-19', 'f_5': '否'},
        ])

        project_id = _ensure_table(
            client, headers, project, '项目台账', '在建项目进度与负责人',
            [
                {'display_name': '项目名称', 'field_type': 'text', 'is_required': True},
                {'display_name': '负责人', 'field_type': 'text'},
                {'display_name': '状态', 'field_type': 'select',
                 'options': ['规划中', '进行中', '已验收', '已暂停']},
                {'display_name': '预算万元', 'field_type': 'decimal'},
                {'display_name': '启动日期', 'field_type': 'date'},
            ],
        )
        _add_rows(client, headers, project_id, [
            {'f_1': '知识库二期', 'f_2': '张三', 'f_3': '进行中',
             'f_4': '48.5', 'f_5': '2026-09-01'},
            {'f_1': '内网检索优化', 'f_2': '李四', 'f_3': '规划中',
             'f_4': '12', 'f_5': '2026-12-15'},
            {'f_1': '历史资料归档', 'f_2': '王五', 'f_3': '已验收',
             'f_4': '6.8', 'f_5': '2026-05-10'},
        ])

        _ensure_document(
            client, headers, policy, '知识库使用说明', '知识库使用说明.md',
            '# 知识库使用说明\n\n'
            '1. 分类由管理员统一维护。\n'
            '2. 资料表用于结构化数据，文档用于制度与报告。\n'
            '3. 回收站保留 30 天，删除后可在回收站恢复。\n',
            '新成员上手必读',
        )
        _ensure_document(
            client, headers, project, '项目周报示例', '项目周报示例.md',
            '# 项目周报（示例）\n\n'
            '## 本周进展\n'
            '- 完成资料表字段设计\n'
            '- 完成文档版本与回滚联调\n\n'
            '## 下周计划\n'
            '- 接入全文搜索\n'
            '- 补齐权限申请流程\n',
            '周报格式参考',
        )
        _ensure_document(
            client, headers, sensitive, '受保护资料说明', '受保护资料说明.md',
            '# 受保护资料说明\n\n'
            '本分类为保密分类，仅获得授权的成员可见。\n',
            '用于演示受保护分类',
        )

        print(f'演示用户新增：{", ".join(created_users) or "无"}')
        print(f'资料表行新增：{rows_added}')
        print(f'演示密码：{DEMO_PASSWORD}')
        print('演示数据写入完成')
        return 0


if __name__ == '__main__':
    sys.exit(main())
