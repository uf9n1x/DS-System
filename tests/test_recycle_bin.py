"""回收站批次列表、恢复与彻底删除测试。"""

from datetime import datetime

import pytest

from backend.errors import ApiError
from backend.models.node import Node
from backend.services.nodes import create_node, soft_delete_subtree
from backend.services.recycle_bin import (
    list_recycle_batches,
    purge_batch,
    restore_batch,
)


def _deleted_tree(db_session, admin):
    """构造一棵已删除的三层分类树。"""
    root = create_node(admin, None, 'category', '待删除根')
    child = create_node(admin, root.id, 'category', '子分类')
    document = create_node(admin, child.id, 'document', '报告.docx')
    batch_id, count = soft_delete_subtree(admin, root)
    db_session.commit()
    return root, child, document, batch_id, count


def test_list_batches_groups_deleted_nodes(db_session, make_user):
    """回收站按 delete_batch_id 聚合并返回条目数。"""
    admin = make_user('admin', role='admin')
    root, _, _, batch_id, count = _deleted_tree(db_session, admin)

    batches, total = list_recycle_batches(admin)

    assert total == 1
    assert batches[0]['batch_id'] == batch_id
    assert batches[0]['node_count'] == count
    assert batches[0]['root_name'] == root.name


def test_restore_batch_brings_back_whole_subtree(db_session, make_user):
    """整批恢复后节点回到原父链。"""
    admin = make_user('admin', role='admin')
    root, child, document, batch_id, _ = _deleted_tree(db_session, admin)

    restored = restore_batch(admin, batch_id)
    db_session.expire_all()

    assert restored == 3
    for node in (root, child, document):
        fresh = db_session.get(Node, node.id)
        assert fresh.deleted_at is None
        assert fresh.delete_batch_id is None


def test_restore_rejects_when_parent_missing(db_session, make_user):
    """父节点已被彻底删除时，恢复返回 409。"""
    admin = make_user('admin', role='admin')
    parent = create_node(admin, None, 'category', '父分类')
    child = create_node(admin, parent.id, 'category', '子分类')
    batch_id, _ = soft_delete_subtree(admin, child)
    parent.deleted_at = datetime.now()
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        restore_batch(admin, batch_id)

    assert exc.value.status_code == 409
    assert '父节点' in exc.value.message


def test_purge_requires_matching_confirm_name(db_session, make_user):
    """彻底删除必须输入正确的根节点名称。"""
    admin = make_user('admin', role='admin')
    root, _, _, batch_id, _ = _deleted_tree(db_session, admin)

    with pytest.raises(ApiError) as exc:
        purge_batch(admin, batch_id, '错误名称')

    assert exc.value.status_code == 400
    assert '名称' in exc.value.message


def test_purge_removes_nodes_and_acl(db_session, make_user):
    """确认名称后物理删除整批节点。"""
    from tests.helpers import grant

    admin = make_user('admin', role='admin')
    root, child, document, batch_id, _ = _deleted_tree(db_session, admin)
    grant(db_session, root, admin.id, 'manage')
    db_session.commit()

    removed = purge_batch(admin, batch_id, root.name)
    db_session.commit()

    assert removed == 3
    assert db_session.get(Node, root.id) is None
    assert db_session.get(Node, child.id) is None
    assert db_session.get(Node, document.id) is None


def test_recycle_bin_api_flow(client, login, make_user):
    """接口层完成列表、恢复、再删除的闭环。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    root = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '待删除',
    }, headers=headers).get_json()['node']
    deleted = client.delete(f"/api/nodes/{root['id']}", headers=headers).get_json()

    listing = client.get('/api/recycle-bin', headers=headers)
    assert listing.status_code == 200
    assert listing.get_json()['total'] == 1
    assert listing.get_json()['batches'][0]['batch_id'] == deleted['batch_id']

    restore = client.post(
        f"/api/recycle-bin/{deleted['batch_id']}/restore",
        headers=headers,
    )
    assert restore.status_code == 200
    assert restore.get_json()['restored_count'] == 1

    deleted_again = client.delete(
        f"/api/nodes/{root['id']}", headers=headers
    ).get_json()
    purge = client.delete(
        f"/api/recycle-bin/{deleted_again['batch_id']}",
        json={'confirm_name': '待删除'},
        headers=headers,
    )
    assert purge.status_code == 200
    assert purge.get_json()['purged_count'] == 1


def test_document_purge_handler_replaces_placeholder(db_session, make_user):
    """文档模块落地后，真实清理器必须接管，占位器不再生效。"""
    from backend.services import recycle_bin

    admin = make_user('admin', role='admin')
    root, child, document, batch_id, _ = _deleted_tree(db_session, admin)

    assert 'document' not in recycle_bin.PLACEHOLDER_NODE_TYPES
    assert (
        recycle_bin.PURGE_HANDLERS['document'].__name__
        == 'purge_document_nodes'
    )
    removed = recycle_bin.purge_batch(admin, batch_id, root.name)
    db_session.expire_all()

    assert removed == 3
    assert db_session.get(Node, document.id) is None


def test_purge_document_removes_images_but_keeps_siblings(
    db_session, make_user,
):
    """永久删除文档时删除 images 目录，但保留同目录其它文件。"""
    import os
    from io import BytesIO

    from backend.services.document_images import image_path, save_document_image
    from backend.services.documents import create_document
    from backend.utils.paths import get_upload_folder

    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '图片回收根')
    document = create_document(
        admin, root.id, '图片回收文档', '# 图'.encode('utf-8'), 'report.md',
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

    batch_id, _ = soft_delete_subtree(admin, root)
    db_session.commit()
    purge_batch(admin, batch_id, root.name)
    db_session.expire_all()

    assert not os.path.exists(images_dir)
    assert not os.path.exists(image_file)
    assert os.path.exists(sibling)


def test_delete_parent_keeps_existing_child_batch(db_session, make_user):
    """子节点先删、父节点后删时，不能覆盖子节点原批次。"""
    admin = make_user('admin', role='admin')
    root = create_node(admin, None, 'category', '根')
    child = create_node(admin, root.id, 'category', '子')
    child_batch, _ = soft_delete_subtree(admin, child)

    parent_batch, parent_count = soft_delete_subtree(admin, root)
    db_session.expire_all()

    assert parent_count == 1
    assert db_session.get(Node, child.id).delete_batch_id == child_batch
    assert db_session.get(Node, root.id).delete_batch_id == parent_batch

    batches, total = list_recycle_batches(admin)
    assert total == 2


def test_recycle_invalid_page_returns_400(client, login, make_user):
    """回收站非法 page 返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/recycle-bin?page=abc', headers=headers)

    assert response.status_code == 400
    assert 'page' in response.get_json()['error']
