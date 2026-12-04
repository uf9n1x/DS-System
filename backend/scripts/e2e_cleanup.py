"""E2E 数据清理：按前缀物理删除测试用户、用户组与节点。"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG, UPLOAD_FOLDER
from backend.extensions import db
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

E2E_SYSTEM_DB = os.getenv('E2E_SYSTEM_DB', 'ds_system_e2e')
E2E_DATA_DB = os.getenv('E2E_DATA_DB', 'ds_data_e2e')
DEFAULT_USER_PREFIX = 'e2euser'
DEFAULT_GROUP_PREFIX = 'E2E组-'


def _database_config(name):
    """基于业务库连接信息派生 E2E 库配置。"""
    return dict(DB_CONFIG, database=name)


def _create_app():
    """创建绑定 E2E 双库的应用实例。"""
    return create_app({
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(_database_config(E2E_SYSTEM_DB)),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(_database_config(E2E_DATA_DB)),
        },
    })


def _purge_nodes(nodes):
    """物理删除节点及其表、文档、附件、ACL 与访问申请。"""
    if not nodes:
        return 0
    node_ids = [node.id for node in nodes]
    meta_rows = TableMeta.query.filter(TableMeta.node_id.in_(node_ids)).all()
    for meta in meta_rows:
        attachments = Attachment.query.filter_by(table_meta_id=meta.id).all()
        for attachment in attachments:
            path = os.path.join(UPLOAD_FOLDER, attachment.stored_name)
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
        db.session.delete(document)

    AccessRequest.query.filter(AccessRequest.node_id.in_(node_ids)).delete(
        synchronize_session=False
    )
    NodeAcl.query.filter(NodeAcl.node_id.in_(node_ids)).delete(
        synchronize_session=False
    )
    Node.query.filter(Node.id.in_(node_ids)).delete(synchronize_session=False)
    return len(node_ids)


def cleanup(prefix=DEFAULT_USER_PREFIX, group_prefix=DEFAULT_GROUP_PREFIX):
    """按前缀清理 E2E 用户、用户组与全部 E2E 节点。"""
    users = User.query.filter(User.username.like(f'{prefix}%')).all()
    user_ids = [user.id for user in users]
    groups = UserGroup.query.filter(UserGroup.name.like(f'{group_prefix}%')).all()
    group_ids = [group.id for group in groups]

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

    nodes = Node.query.filter(Node.name.like('E2E%')).all()
    purged = _purge_nodes(nodes)

    for user in users:
        db.session.delete(user)
    for group in groups:
        db.session.delete(group)
    db.session.commit()
    return {
        'users': len(users),
        'groups': len(groups),
        'nodes': purged,
    }


def main():
    """执行清理并输出统计。"""
    parser = argparse.ArgumentParser(description='清理 DS-System E2E 测试数据')
    parser.add_argument('--prefix', default=DEFAULT_USER_PREFIX)
    parser.add_argument('--group-prefix', default=DEFAULT_GROUP_PREFIX)
    args = parser.parse_args()

    application = _create_app()
    with application.app_context():
        result = cleanup(args.prefix, args.group_prefix)
        print(
            f"已清理用户 {result['users']}、用户组 {result['groups']}、"
            f"节点 {result['nodes']}"
        )
    return 0


if __name__ == '__main__':
    sys.exit(main())
