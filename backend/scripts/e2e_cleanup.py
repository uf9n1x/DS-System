"""E2E 数据清理：按前缀物理删除测试用户、用户组与节点。"""

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.scripts._guard import UnsafeDatabaseError, assert_throwaway_pair
from backend.models.access_request import AccessRequest
from backend.models.acl import NodeAcl
from backend.models.attachment import Attachment
from backend.models.document import Document, DocumentVersion
from backend.models.node import Node
from backend.models.notification import Notification
from backend.models.table_meta import TableField, TableMeta
from backend.models.user import User
from backend.models.user_group import UserGroup, UserGroupMember
from backend.services.document_files import remove_version_file
from backend.services.table_schema import drop_physical_table
from backend.utils.db import build_mysql_uri
from backend.utils.paths import get_upload_folder

E2E_SYSTEM_DB = os.getenv('E2E_SYSTEM_DB', 'ds_system_e2e')
E2E_DATA_DB = os.getenv('E2E_DATA_DB', 'ds_data_e2e')
# E2E 必须使用独立上传目录：按 E2E% 节点删除文档时，不能触碰业务 uploads
E2E_UPLOAD_FOLDER = os.getenv(
    'E2E_UPLOAD_FOLDER',
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)
        ))),
        'backend',
        'uploads_e2e',
    ),
)
# E2E 用例会造多种前缀的用户：e2euser*（smoke）、e2edisabled*（状态筛选）、
# e2eview*（只读视角）。只匹配 e2euser 会漏删（阶段十一 P11-008）。
# 阶段十四新增：授权面板（e2eacl*）与只读 Markdown 预览（e2eprober*）用例用户
DEFAULT_USER_PREFIXES = (
    'e2euser', 'e2edisabled', 'e2eview', 'e2eacl', 'e2eprober',
)
DEFAULT_GROUP_PREFIX = 'E2E组-'


def _database_config(name):
    """基于业务库连接信息派生 E2E 库配置。"""
    return dict(DB_CONFIG, database=name)


def _create_app():
    """创建绑定 E2E 双库的应用实例。

    Raises:
        UnsafeDatabaseError: 目标库不是一次性库时，在创建应用前就拒绝。
    """
    assert_throwaway_pair(E2E_SYSTEM_DB, E2E_DATA_DB, 'E2E 清理')
    return create_app({
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(_database_config(E2E_SYSTEM_DB)),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(_database_config(E2E_DATA_DB)),
        },
        'UPLOAD_FOLDER': E2E_UPLOAD_FOLDER,
        'DISABLE_SCHEDULER': True,
    })


def _assert_e2e_upload_folder():
    """
    校验当前上传目录不是业务 backend/uploads，避免清理误删真实图片。

    为什么需要：E2E 与业务共用上传目录时，按 E2E% 节点删除文档会连带
    删除同 ID 业务文档的 images 目录。该断言在任何删除动作前执行。

    Raises:
        UnsafeDatabaseError: 上传目录解析为业务 uploads 时。
    """
    upload_folder = os.path.realpath(get_upload_folder())
    business_folder = os.path.realpath(
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     'uploads')
    )
    # 既拒绝完全相等，也拒绝业务 uploads 的子目录：
    # 后者同样会写进业务上传树，清理时仍可能误删真实文件。
    try:
        inside_business = (
            upload_folder == business_folder
            or os.path.commonpath([upload_folder, business_folder]) == business_folder
        )
    except ValueError:
        # 不同盘符时 commonpath 会抛错，此时必然不在业务目录内
        inside_business = False
    if inside_business:
        raise UnsafeDatabaseError(
            'E2E 清理拒绝使用业务上传目录 backend/uploads；'
            '请设置 E2E_UPLOAD_FOLDER 指向独立目录。'
        )


def _purge_nodes(nodes):
    """物理删除节点及其表、文档、附件、ACL 与访问申请。"""
    if not nodes:
        return 0
    _assert_e2e_upload_folder()
    node_ids = [node.id for node in nodes]
    meta_rows = TableMeta.query.filter(TableMeta.node_id.in_(node_ids)).all()
    for meta in meta_rows:
        attachments = Attachment.query.filter_by(table_meta_id=meta.id).all()
        for attachment in attachments:
            path = os.path.join(get_upload_folder(), attachment.stored_name)
            if os.path.exists(path):
                os.remove(path)
            db.session.delete(attachment)
        drop_physical_table(db.engines['data'], meta.physical_name)
        TableField.query.filter_by(table_meta_id=meta.id).delete(
            synchronize_session=False
        )
        db.session.delete(meta)

    documents = Document.query.filter(Document.node_id.in_(node_ids)).all()
    for document in documents:
        versions = DocumentVersion.query.filter_by(document_id=document.id).all()
        for version in versions:
            remove_version_file(version)
            db.session.delete(version)
        # Markdown 插图独立存放在 documents/<id>/images/，版本文件删除不会覆盖；
        # 只清 images 子目录，保留 documents/<id> 下的其它文件。
        shutil.rmtree(
            os.path.join(
                get_upload_folder(), 'documents', str(document.id), 'images',
            ),
            ignore_errors=True,
        )
        db.session.delete(document)

    AccessRequest.query.filter(AccessRequest.node_id.in_(node_ids)).delete(
        synchronize_session=False
    )
    NodeAcl.query.filter(NodeAcl.node_id.in_(node_ids)).delete(
        synchronize_session=False
    )
    Node.query.filter(Node.id.in_(node_ids)).delete(synchronize_session=False)
    return len(node_ids)


def cleanup(prefixes=DEFAULT_USER_PREFIXES, group_prefix=DEFAULT_GROUP_PREFIX,
            apply=False):
    """按前缀清理 E2E 用户、用户组与全部 E2E 节点。

    默认 dry-run：只统计不删除，避免误执行；调用方需显式传 `apply=True`
    （命令行 `--apply`）才会真正删除。

    Args:
        prefixes: 用户名前缀集合（str 或可迭代）。
        group_prefix: 用户组名前缀。
        apply: 是否真正删除。

    Returns:
        dict: 用户/组/节点计数与是否已执行。
    """
    if isinstance(prefixes, str):
        prefixes = (prefixes,)
    users = User.query.filter(
        db.or_(*[User.username.like(f'{item}%') for item in prefixes])
    ).all()
    user_ids = [user.id for user in users]
    groups = UserGroup.query.filter(UserGroup.name.like(f'{group_prefix}%')).all()
    group_ids = [group.id for group in groups]
    nodes = Node.query.filter(Node.name.like('E2E%')).all()

    summary = {
        'users': len(users),
        'groups': len(groups),
        'nodes': len(nodes),
        'applied': bool(apply),
    }
    if not apply:
        return summary

    if user_ids:
        Notification.query.filter(Notification.user_id.in_(user_ids)).delete(
            synchronize_session=False
        )
        UserGroupMember.query.filter(
            UserGroupMember.user_id.in_(user_ids)
        ).delete(synchronize_session=False)
        AccessRequest.query.filter(
            AccessRequest.user_id.in_(user_ids)
        ).delete(synchronize_session=False)
        NodeAcl.query.filter(
            NodeAcl.principal_type == 'user',
            NodeAcl.principal_id.in_(user_ids),
        ).delete(synchronize_session=False)

    if group_ids:
        UserGroupMember.query.filter(
            UserGroupMember.group_id.in_(group_ids)
        ).delete(synchronize_session=False)
        NodeAcl.query.filter(
            NodeAcl.principal_type == 'group',
            NodeAcl.principal_id.in_(group_ids),
        ).delete(synchronize_session=False)

    summary['nodes'] = _purge_nodes(nodes)

    for user in users:
        db.session.delete(user)
    for group in groups:
        db.session.delete(group)
    db.session.commit()
    return summary


def main():
    """执行清理并输出统计。

    Returns:
        int: 退出码；库名不是一次性库时返回 2。
    """
    parser = argparse.ArgumentParser(description='清理 DS-System E2E 测试数据')
    parser.add_argument(
        '--prefix', default=None,
        help='覆盖默认前缀集合（多个用逗号分隔）',
    )
    parser.add_argument('--group-prefix', default=DEFAULT_GROUP_PREFIX)
    parser.add_argument(
        '--apply', action='store_true',
        help='真正执行删除；缺省只预览统计（dry-run）',
    )
    args = parser.parse_args()

    try:
        application = _create_app()
    except UnsafeDatabaseError as error:
        print(f'E2E 清理失败：{error}', file=sys.stderr)
        return 2
    with application.app_context():
        prefixes = (
            tuple(item.strip() for item in args.prefix.split(',') if item.strip())
            if args.prefix else DEFAULT_USER_PREFIXES
        )
        result = cleanup(prefixes, args.group_prefix, apply=args.apply)
        mode = '已删除' if result['applied'] else '预览（未删除，加 --apply 执行）'
        print(
            f"{mode}：用户 {result['users']}、用户组 {result['groups']}、"
            f"节点 {result['nodes']}"
        )
    return 0


if __name__ == '__main__':
    sys.exit(main())
