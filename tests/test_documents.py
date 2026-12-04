"""文档创建、版本保留、回滚、PDF 只读与内置编辑测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.document import Document, DocumentVersion
from backend.services.documents import (
    MAX_VERSIONS,
    add_version,
    create_document,
    document_payload,
    get_document,
    rename_document,
    rollback_to,
    save_text_content,
)
from tests.helpers import create_node, grant


@pytest.fixture()
def parent(db_session, make_user):
    """返回一个可写分类。"""
    admin = make_user('fixture_admin', role='admin')
    return create_node(db_session, '项目')


def test_create_document_makes_node_and_first_version(
    app, db_session, make_user, parent
):
    """新建文档同时产生 document 节点与版本 1。"""
    admin = make_user('admin', role='admin')

    document = create_document(
        admin, parent.id, '说明', b'hello', '说明.txt', '初始版本'
    )
    db_session.commit()

    assert document.node.node_type == 'document'
    assert document.node.name == '说明'
    assert document.versions[0].version_no == 1
    assert document.versions[0].extract_status == 'ok'
    assert document.current_version_id == document.versions[0].id


def test_create_document_rejects_unsupported_type(app, db_session, make_user, parent):
    """白名单外扩展名拒绝。"""
    admin = make_user('admin', role='admin')
    with pytest.raises(ApiError) as exc:
        create_document(admin, parent.id, '旧文档', b'x', 'a.doc')
    assert exc.value.status_code == 400
    assert '白名单' in exc.value.message


def test_create_document_requires_manage(app, db_session, make_user, parent):
    """无 manage 权限不能上传文档。"""
    user = make_user('bob')
    grant(db_session, parent, user.id, 'edit')
    with pytest.raises(ApiError) as exc:
        create_document(user, parent.id, '说明', b'x', 'a.txt')
    assert exc.value.status_code == 403
    assert '权限' in exc.value.message


def test_add_version_increments_and_switches_current(
    app, db_session, make_user, parent
):
    """上传新版本后版本号递增，current 指向新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    version = add_version(admin, document, b'v2', 'a.txt')
    db_session.commit()

    assert version.version_no == 2
    assert document.current_version_id == version.id
    assert len(document.versions) == 2


def test_add_version_requires_edit(app, db_session, make_user, parent):
    """view 权限用户不能上传新版本。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        add_version(user, document, b'v2', 'a.txt')
    assert exc.value.status_code == 403
    assert '权限' in exc.value.message


def test_pdf_rejects_new_version(app, db_session, make_user, parent):
    """PDF 不允许上传新版本，服务端硬性拒绝。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        add_version(admin, document, b'%PDF-1.4 new', 'a.pdf')

    assert exc.value.status_code == 400
    assert 'PDF' in exc.value.message


def test_pdf_rejects_text_content_edit(app, db_session, make_user, parent):
    """PDF 不允许用内置编辑器替换正文。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        save_text_content(admin, document, '替换正文')
    assert exc.value.status_code == 400
    assert 'txt/md' in exc.value.message


def test_versions_are_pruned_to_ten(app, db_session, make_user, parent):
    """超过 10 个版本时清理最旧版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()
    for index in range(2, MAX_VERSIONS + 4):
        add_version(admin, document, f'v{index}'.encode(), 'a.txt')
        db_session.commit()

    db_session.expire_all()
    fresh = db_session.get(Document, document.id)
    numbers = sorted(item.version_no for item in fresh.versions)

    assert len(numbers) == MAX_VERSIONS
    assert numbers[0] == 4
    assert numbers[-1] == 13


def test_rollback_creates_new_version_with_old_content(
    app, db_session, make_user, parent
):
    """回滚复制旧版本内容，生成新版本号。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'first', 'a.txt')
    db_session.commit()
    second = add_version(admin, document, b'second', 'a.txt')
    db_session.commit()
    first = next(item for item in document.versions if item.version_no == 1)

    rolled = rollback_to(admin, document, first.id)
    db_session.commit()

    assert rolled.version_no == 3
    assert rolled.content_text == 'first'
    assert document.current_version_id == rolled.id


def test_rollback_requires_manage(app, db_session, make_user, parent):
    """回滚需要 manage 权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'first', 'a.txt')
    grant(db_session, parent, user.id, 'edit')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        rollback_to(user, document, document.versions[0].id)
    assert exc.value.status_code == 403
    assert '权限' in exc.value.message


def test_rollback_rejects_pdf(app, db_session, make_user, parent):
    """PDF 不可回滚，避免变相生成新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        rollback_to(admin, document, document.versions[0].id)
    assert exc.value.status_code == 400
    assert 'PDF' in exc.value.message


def test_save_text_content_creates_version(app, db_session, make_user, parent):
    """txt/md 内置编辑保存生成新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    version = save_text_content(admin, document, '  网页编辑后的内容  ')
    db_session.commit()

    assert version.version_no == 2
    assert version.content_text == '网页编辑后的内容'
    assert version.filename == '说明.txt'


def test_rename_document_keeps_same_title(app, db_session, make_user, parent):
    """同名重命名不报冲突，文档允许重名。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    old = rename_document(admin, document, '说明')
    assert old == '说明'


def test_document_payload_includes_versions_and_permission(
    app, db_session, make_user, parent
):
    """详情结构包含版本列表与当前用户权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    payload = document_payload(document, user)

    assert payload['permission'] == 'view'
    assert payload['versions'][0]['version_no'] == 1
    assert payload['is_pdf'] is False


def test_get_document_hides_confidential(app, db_session, make_user, parent):
    """保密文档对无权限用户返回 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    parent.is_confidential = True
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        get_document(document.id, user, 'view')
    assert exc.value.status_code == 404
    assert exc.value.message == '文档不存在'
