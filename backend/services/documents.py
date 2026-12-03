"""文档领域服务：创建、版本、回滚、内置编辑。"""

from ..errors import ApiError
from ..extensions import db
from ..models.document import Document, DocumentVersion
from ..models.node import NODE_DOCUMENT, Node
from .acl import effective_permission, is_hidden_by_confidential, permission_at_least
from .document_files import (
    PREVIEWABLE,
    extension_of,
    is_pdf,
    remove_version_file,
    save_version_file,
    version_path,
)
from .extractors import extract_text
from .nodes import create_node, rename_node

MAX_VERSIONS = 10


def _node_of(document):
    """返回文档对应节点。"""
    return db.session.get(Node, document.node_id)


def _require(document, user, required):
    """校验用户对文档节点的权限。"""
    node = _node_of(document)
    if node is None or node.deleted_at is not None:
        raise ApiError('文档不存在', 404)
    permission = effective_permission(user, node)
    if permission is None:
        if is_hidden_by_confidential(node):
            raise ApiError('文档不存在', 404)
        raise ApiError('没有访问该文档的权限', 403)
    if not permission_at_least(permission, required):
        raise ApiError('没有执行该操作的权限', 403)
    return node, permission


def _next_version_no(document):
    """返回下一个版本号。"""
    current = max((item.version_no for item in document.versions), default=0)
    return current + 1


def _store_version(document, user, data, filename, mime, status, text):
    """
    落盘并写入一条版本记录。

    Args:
        document: Document 对象。
        user: 操作人。
        data: 文件字节。
        filename: 展示文件名。
        mime: MIME 类型。
        status: 抽取状态。
        text: 抽取正文。

    Returns:
        DocumentVersion: 新版本。
    """
    stored, size = save_version_file(document.id, data, filename)
    version = DocumentVersion(
        version_no=_next_version_no(document),
        filename=filename,
        stored_name=stored,
        size=size,
        mime=mime,
        content_text=text or None,
        extract_status=status,
        uploaded_by=user.id,
    )
    document.versions.append(version)
    db.session.flush()
    document.current_version_id = version.id
    return version


def _prune_versions(document):
    """只保留最近 MAX_VERSIONS 个版本。"""
    ordered = sorted(
        document.versions, key=lambda item: item.version_no, reverse=True
    )
    for old in ordered[MAX_VERSIONS:]:
        remove_version_file(old)
        document.versions.remove(old)
    db.session.flush()


def create_document(user, parent_id, title, stream, filename, description=''):
    """
    新建文档条目并写入首个版本。

    Args:
        user: 操作人。
        parent_id: 父分类节点 ID。
        title: 文档标题。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        description: 文档说明。

    Returns:
        Document: 新建的文档。
    """
    data = stream.read() if hasattr(stream, 'read') else stream
    extension = extension_of(filename)
    if not extension:
        raise ApiError('文件必须带扩展名')

    node = create_node(user, parent_id, NODE_DOCUMENT, title)
    document = Document(
        node_id=node.id,
        description=(description or '').strip() or None,
    )
    db.session.add(document)
    db.session.flush()

    result = extract_text(data, filename)
    _store_version(document, user, data, filename, None, result.status, result.text)
    db.session.flush()
    return document


def get_document(document_id, user, required='view'):
    """
    读取文档并校验权限。

    Args:
        document_id: 文档主键。
        user: 当前用户。
        required: 要求的最低权限。

    Returns:
        Document: 文档对象。
    """
    document = db.session.get(Document, document_id)
    if document is None:
        raise ApiError('文档不存在', 404)
    _require(document, user, required)
    return document


def _current_extension(document):
    """返回当前版本的扩展名。"""
    if not document.current_version_id:
        return ''
    version = db.session.get(DocumentVersion, document.current_version_id)
    return extension_of(version.filename) if version else ''


def add_version(user, document, stream, filename, mime=None):
    """
    上传新版本。

    Args:
        user: 操作人。
        document: Document 对象。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        mime: MIME 类型。

    Returns:
        DocumentVersion: 新版本。
    """
    node, _ = _require(document, user, 'edit')
    if is_pdf(filename) or _current_extension(document) == 'pdf':
        raise ApiError('PDF 文档不可上传新版本', 400)

    data = stream.read() if hasattr(stream, 'read') else stream
    result = extract_text(data, filename)
    version = _store_version(
        document, user, data, filename, mime, result.status, result.text
    )
    _prune_versions(document)
    node.updated_by = user.id
    db.session.flush()
    return version


def rollback_to(user, document, version_id):
    """
    回滚到指定版本，回滚本身生成新版本。

    Args:
        user: 操作人。
        document: Document 对象。
        version_id: 目标版本主键。

    Returns:
        DocumentVersion: 新生成的版本。
    """
    _require(document, user, 'manage')
    target = db.session.get(DocumentVersion, version_id)
    if target is None or target.document_id != document.id:
        raise ApiError('版本不存在', 404)
    if is_pdf(target.filename):
        raise ApiError('PDF 文档不可回滚生成新版本', 400)
    with open(version_path(target), 'rb') as handle:
        data = handle.read()

    version = _store_version(
        document, user, data, target.filename, target.mime,
        target.extract_status, target.content_text,
    )
    _prune_versions(document)
    db.session.flush()
    return version


def save_text_content(user, document, content):
    """
    txt/md 内置编辑器保存，生成新版本。

    Args:
        user: 操作人。
        document: Document 对象。
        content: 新正文。

    Returns:
        DocumentVersion: 新版本。
    """
    _require(document, user, 'edit')
    extension = _current_extension(document)
    if extension not in ('txt', 'md'):
        raise ApiError('只有 txt/md 支持网页内编辑', 400)
    if content is None or not str(content).strip():
        raise ApiError('内容不能为空')

    text = str(content).strip()
    node = _node_of(document)
    filename = f'{node.name}.{extension}'
    version = _store_version(
        document, user, text.encode('utf-8'), filename,
        'text/markdown' if extension == 'md' else 'text/plain',
        'ok', text,
    )
    _prune_versions(document)
    db.session.flush()
    return version


def rename_document(user, document, title):
    """
    重命名文档标题。

    Args:
        user: 操作人。
        document: Document 对象。
        title: 新标题。

    Returns:
        str: 旧标题。
    """
    node, _ = _require(document, user, 'edit')
    return rename_node(user, node, title)


def document_payload(document, user):
    """
    序列化文档详情。

    Args:
        document: Document 对象。
        user: 当前用户。

    Returns:
        dict: 含节点、权限、版本与 PDF 标记。
    """
    node = _node_of(document)
    permission = effective_permission(user, node)
    current = (
        db.session.get(DocumentVersion, document.current_version_id)
        if document.current_version_id else None
    )
    return {
        'id': document.id,
        'node_id': document.node_id,
        'title': node.name,
        'description': document.description,
        'filename': current.filename if current else None,
        'extract_status': current.extract_status if current else None,
        'permission': permission,
        'is_pdf': bool(current and is_pdf(current.filename)),
        'can_preview': bool(
            current and extension_of(current.filename) in PREVIEWABLE
        ),
        'can_edit_text': bool(
            current and extension_of(current.filename) in ('txt', 'md')
            and permission_at_least(permission, 'edit')
        ),
        'current_version': current.to_dict(include_content=True) if current else None,
        'versions': [
            item.to_dict()
            for item in sorted(
                document.versions, key=lambda entry: entry.version_no, reverse=True
            )
        ],
        'created_at': document.created_at.isoformat() if document.created_at else None,
        'updated_at': document.updated_at.isoformat() if document.updated_at else None,
    }
