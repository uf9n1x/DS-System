"""文档白名单、存储路径与版本文件测试。"""

import os

import pytest

from backend.errors import ApiError
from backend.models.document import Document, DocumentVersion
from backend.services.document_files import (
    ALLOWED_EXTENSIONS,
    document_dir,
    extension_of,
    is_allowed,
    remove_version_file,
    save_version_file,
    version_path,
)


def test_whitelist_matches_spec():
    """白名单与规格 6.1 完全一致。"""
    assert set(ALLOWED_EXTENSIONS) == {
        'docx', 'pdf', 'txt', 'md', 'jpg', 'jpeg', 'png',
        'xlsx', 'csv', 'pptx', 'ppt', 'zip', 'rar', '7z', 'tar', 'gz',
    }
    assert is_allowed('报告.docx')
    assert is_allowed('说明.PDF')
    assert is_allowed('汇报.pptx')
    assert is_allowed('归档.zip')
    assert is_allowed('素材.7z')
    assert not is_allowed('旧格式.doc')
    assert not is_allowed('可执行.exe')
    assert not is_allowed('无扩展名')


def test_extension_of_normalizes_case():
    """扩展名统一小写，无扩展名返回空串。"""
    assert extension_of('A.DOCX') == 'docx'
    assert extension_of('README') == ''


def test_document_dir_is_created(app):
    """文档目录按 document_id 创建。"""
    path = document_dir(42)
    assert path.replace('\\', '/').endswith('documents/42')
    assert os.path.isdir(path)


def test_save_version_file_returns_relative_name(app):
    """保存版本文件返回相对路径与大小。"""
    stored, size = save_version_file(7, b'hello', '说明.txt')
    assert size == 5
    assert stored.startswith('documents/7/')
    assert stored.endswith('_说明.txt')
    assert os.path.exists(version_path(DocumentVersion(stored_name=stored)))


def test_save_rejects_unsupported_extension(app):
    """不在白名单的文件必须拒绝。"""
    with pytest.raises(ApiError) as exc:
        save_version_file(7, b'x', 'old.doc')
    assert exc.value.status_code == 400
    assert '白名单' in exc.value.message


def test_remove_version_file_is_idempotent(app, db_session):
    """删除不存在的版本文件不报错。"""
    from tests.helpers import create_node

    node = create_node(db_session, '说明', 'document')
    document = Document(node_id=node.id, description=None, current_version_id=None)
    db_session.add(document)
    db_session.flush()
    version = DocumentVersion(
        document_id=document.id,
        version_no=1,
        filename='a.txt',
        stored_name='documents/999/missing.txt',
        size=1,
        mime='text/plain',
        extract_status='ok',
    )
    db_session.add(version)
    db_session.flush()

    assert remove_version_file(version) is False
    assert version_path(version).endswith('missing.txt')
