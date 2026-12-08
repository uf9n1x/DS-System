"""E2E 残留清理脚本测试。"""

import os
from io import BytesIO

from backend.models.node import Node
from backend.models.user import User
from backend.models.user_group import UserGroup, UserGroupMember
from backend.scripts.e2e_cleanup import cleanup
from backend.services.document_images import image_path, save_document_image
from backend.services.documents import create_document
from backend.utils.paths import get_upload_folder


def test_cleanup_removes_e2e_users_and_groups(db_session, make_user):
    """清理脚本物理删除 e2e 用户与测试组，保留真实账号。"""
    e2e_user = make_user('e2euser_cleanup')
    real_user = make_user('real_user')
    group = UserGroup(name='E2E组-cleanup')
    real_group = UserGroup(name='真实组')
    db_session.add_all([group, real_group])
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=real_user.id))
    db_session.flush()

    result = cleanup(apply=True)
    db_session.expire_all()

    assert result['users'] == 1
    assert result['groups'] == 1
    assert db_session.get(User, e2e_user.id) is None
    assert db_session.get(User, real_user.id) is not None
    assert db_session.get(UserGroup, group.id) is None
    assert db_session.get(UserGroup, real_group.id) is not None
    assert UserGroupMember.query.filter_by(group_id=group.id).count() == 0


def test_cleanup_removes_e2e_nodes_and_acl(db_session, make_user):
    """清理脚本删除 E2E 命名的节点，真实节点保留。"""
    from backend.models.acl import NodeAcl
    from tests.helpers import create_node

    admin = make_user('admin', role='admin')
    e2e_node = create_node(db_session, 'E2E资料库-cleanup')
    real_node = create_node(db_session, '真实资料库')
    e2e_node_id = e2e_node.id
    real_node_id = real_node.id
    db_session.add(NodeAcl(
        node_id=e2e_node.id,
        principal_type='user',
        principal_id=admin.id,
        permission='view',
        granted_by=admin.id,
    ))
    db_session.flush()

    result = cleanup(apply=True)
    db_session.expire_all()

    assert result['nodes'] == 1
    assert db_session.get(Node, e2e_node_id) is None
    assert db_session.get(Node, real_node_id) is not None
    assert NodeAcl.query.filter_by(node_id=e2e_node_id).count() == 0


def test_cleanup_covers_all_e2e_user_prefixes(app, db_session):
    """三种 E2E 用户前缀都必须被清理（P11-008：漏掉 e2edisabled/e2eview）。"""
    from backend.models.user import User
    from backend.scripts.e2e_cleanup import cleanup
    from backend.utils.auth import hash_password

    for name in ('e2euser1', 'e2edisabled1', 'e2eview1', 'zhangsan'):
        db_session.add(User(
            username=name,
            password_hash=hash_password('x'),
            role='user',
            status='active',
        ))
    db_session.commit()

    preview = cleanup(apply=False)
    assert preview['users'] == 3

    applied = cleanup(apply=True)
    db_session.expire_all()
    assert applied['users'] == 3
    remaining = {user.username for user in User.query.all()}
    assert remaining == {'zhangsan'}


def test_cleanup_default_prefixes_constant():
    """默认前缀集合必须覆盖三种用例实际创建的用户名。"""
    from backend.scripts.e2e_cleanup import DEFAULT_USER_PREFIXES

    for prefix in ('e2euser', 'e2edisabled', 'e2eview'):
        assert prefix in DEFAULT_USER_PREFIXES


def test_cleanup_removes_document_images_but_keeps_siblings(
    app, db_session, make_user,
):
    """清理 E2E 文档时删除 images 目录，但保留同目录下的其它文件。"""
    from tests.helpers import create_node

    admin = make_user('admin', role='admin')
    parent = create_node(db_session, 'E2E图片分类-cleanup')
    document = create_document(
        admin, parent.id, 'E2E图片文档-cleanup',
        '# 图'.encode('utf-8'), 'image-cleanup.md',
    )
    saved = save_document_image(
        admin, document, BytesIO(b'\x89PNG\r\n\x1a\n'), 'dot.png',
    )
    image_file = image_path(document.id, saved['name'])
    images_dir = os.path.dirname(image_file)
    sibling = os.path.join(
        get_upload_folder(), 'documents', str(document.id), 'keep.txt',
    )
    with open(sibling, 'wb') as handle:
        handle.write(b'keep')

    assert os.path.exists(image_file)
    assert os.path.exists(sibling)

    cleanup(apply=True)
    db_session.expire_all()

    assert not os.path.exists(images_dir)
    assert not os.path.exists(image_file)
    assert os.path.exists(sibling)
