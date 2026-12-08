"""文档图片：落盘、签名 URL 与越权访问。"""

from io import BytesIO

import pytest

from backend.errors import ApiError
from backend.services.document_images import (
    MAX_DOCUMENT_IMAGE_SIZE,
    image_path,
    list_document_images,
    save_document_image,
    sign_image_url,
    verify_image_signature,
)
from backend.services.documents import create_document
from tests.helpers import create_node


@pytest.fixture()
def document(app, db_session, make_user):
    """建一个可编辑的 md 文档。"""
    admin = make_user('img_admin', role='admin')
    parent = create_node(db_session, '图片分类')
    return create_document(
        admin, parent.id, '图文', '# 标题'.encode('utf-8'), 'doc.md',
    ), admin


def test_save_document_image_writes_file_and_returns_meta(app, document):
    """图片落盘到 documents/<id>/images/，返回 name/size/mime。"""
    doc, user = document
    result = save_document_image(
        user, doc, BytesIO(b'\x89PNG\r\n\x1a\n'), 'photo.png',
    )

    assert result['size'] == 8
    assert result['mime'] == 'image/png'
    assert image_path(doc.id, result['name']).endswith(result['name'])


def test_save_document_image_rejects_non_image(app, document):
    """非图片扩展名拒绝。"""
    doc, user = document
    with pytest.raises(ApiError):
        save_document_image(user, doc, BytesIO(b'x'), 'evil.exe')


def test_save_document_image_rejects_oversize(app, document, monkeypatch):
    """超过 5MB 拒绝。"""
    doc, user = document
    monkeypatch.setattr(
        'backend.services.document_images.MAX_DOCUMENT_IMAGE_SIZE', 4,
    )
    with pytest.raises(ApiError):
        save_document_image(user, doc, BytesIO(b'12345'), 'big.png')
    assert MAX_DOCUMENT_IMAGE_SIZE == 5 * 1024 * 1024


def test_sign_and_verify_roundtrip(app, document):
    """签名可验证；篡改任一字段失败。"""
    doc, _ = document
    url = sign_image_url(doc.id, 'abc12345.png')
    assert '/api/documents/' in url and 'sig=' in url

    from urllib.parse import parse_qs, urlparse
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    exp = int(query['exp'][0])
    sig = query['sig'][0]

    assert verify_image_signature(doc.id, 'abc12345.png', exp, sig) is True
    assert verify_image_signature(doc.id + 1, 'abc12345.png', exp, sig) is False
    assert verify_image_signature(doc.id, 'other.png', exp, sig) is False


def test_verify_rejects_expired(app, document):
    """过期签名失败。"""
    doc, _ = document
    url = sign_image_url(doc.id, 'abc12345.png', ttl=-1)
    from urllib.parse import parse_qs, urlparse
    query = parse_qs(urlparse(url).query)
    assert verify_image_signature(
        doc.id, 'abc12345.png', int(query['exp'][0]), query['sig'][0],
    ) is False


def test_verify_rejects_non_ascii_signature(app, document):
    """非 ASCII 签名直接判失败，不能抛 TypeError。"""
    import time

    doc, _ = document
    assert verify_image_signature(
        doc.id, 'abc12345.png', int(time.time()) + 60, '篡改',
    ) is False


def test_list_document_images_returns_names(app, document):
    """列出已上传图片名。"""
    doc, user = document
    save_document_image(user, doc, BytesIO(b'png'), 'a.png')
    save_document_image(user, doc, BytesIO(b'png'), 'b.jpg')
    names = list_document_images(doc)
    assert len(names) == 2
