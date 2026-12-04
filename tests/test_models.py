"""核心模型默认值、约束与关系测试。"""

import pytest
from sqlalchemy.exc import IntegrityError

from backend.models.acl import NodeAcl
from backend.models.audit import AuditLog
from backend.models.node import Node
from backend.models.user import User


def test_user_defaults_to_pending(db_session):
    """新用户默认待审核，且不强制改密。"""
    user = User(username='newbie', password_hash='x')
    db_session.add(user)
    db_session.flush()

    assert user.status == 'pending'
    assert user.must_change_password is False


def test_node_stores_path_and_depth(db_session):
    """节点可以保存物化路径与层级。"""
    node = Node(
        parent_id=None,
        node_type='category',
        name='重点人库',
        path='/1/',
        depth=1,
        sort_order=0,
    )
    db_session.add(node)
    db_session.flush()

    assert node.id is not None
    assert node.path == '/1/'
    assert node.is_confidential is False


def test_node_acl_unique_principal(db_session):
    """同一节点上的同一主体只能有一条 ACL。"""
    node = Node(node_type='category', name='A', path='/1/', depth=1, sort_order=0)
    db_session.add(node)
    db_session.flush()
    db_session.add(NodeAcl(
        node_id=node.id, principal_type='user', principal_id=10, permission='view'
    ))
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(NodeAcl(
                node_id=node.id, principal_type='user', principal_id=10, permission='edit'
            ))
            db_session.flush()
    assert NodeAcl.query.filter_by(node_id=node.id).count() == 1


def test_audit_log_keeps_json_detail(db_session):
    """审计日志的 detail 字段可以保存并读回 JSON。"""
    log = AuditLog(
        action='node.create',
        target_type='node',
        target_id=1,
        target_name='A',
        detail={'batch_id': 'abc', 'count': 2},
    )
    db_session.add(log)
    db_session.flush()
    db_session.expire_all()

    assert log.detail['count'] == 2
