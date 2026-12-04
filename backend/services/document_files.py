"""文档文件：白名单、存储路径与版本文件读写。"""

import os
import re
import uuid

from ..errors import ApiError
from ..utils.paths import get_upload_folder

MAX_DOCUMENT_SIZE = 100 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    'docx': 'preview',
    'pdf': 'preview',
    'txt': 'preview',
    'md': 'preview',
    'jpg': 'image',
    'jpeg': 'image',
    'png': 'image',
    'xlsx': 'attachment',
    'csv': 'attachment',
    'pptx': 'attachment',
    'ppt': 'attachment',
    'zip': 'attachment',
    'rar': 'attachment',
    '7z': 'attachment',
    'tar': 'attachment',
    'gz': 'attachment',
}

PREVIEWABLE = {'docx', 'pdf', 'txt', 'md', 'jpg', 'jpeg', 'png'}
PDF_EXTENSION = 'pdf'
_UNSAFE_NAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def extension_of(filename):
    """
    返回小写扩展名。

    Args:
        filename: 原始文件名。

    Returns:
        str: 不含点的扩展名，无扩展名返回空串。
    """
    if not filename or '.' not in filename:
        return ''
    return filename.rsplit('.', 1)[1].strip().lower()


def is_allowed(filename):
    """
    判断扩展名是否在白名单内。

    Args:
        filename: 原始文件名。

    Returns:
        bool: 是否允许上传。
    """
    return extension_of(filename) in ALLOWED_EXTENSIONS


def is_pdf(filename):
    """判断是否为 PDF 文件。"""
    return extension_of(filename) == PDF_EXTENSION


def document_dir(document_id):
    """
    返回并创建文档存储目录。

    Args:
        document_id: 文档主键。

    Returns:
        str: 绝对目录路径。
    """
    path = os.path.join(get_upload_folder(), 'documents', str(document_id))
    os.makedirs(path, exist_ok=True)
    return path


def version_path(version):
    """
    返回版本文件的绝对路径。

    Args:
        version: DocumentVersion 对象。

    Returns:
        str: 绝对路径。
    """
    parts = version.stored_name.replace('\\', '/').split('/')
    return os.path.join(get_upload_folder(), *parts)


def _safe_filename(filename):
    """
    生成保留中文、去掉路径分隔符与危险字符的文件名。

    Args:
        filename: 原始文件名。

    Returns:
        str: 可安全落盘的文件名。
    """
    name = os.path.basename((filename or '').replace('\\', '/')).strip()
    name = _UNSAFE_NAME_RE.sub('_', name)
    return name or 'unnamed'


def save_version_file(document_id, stream, filename):
    """
    保存一个版本文件。

    Args:
        document_id: 文档主键。
        stream: 文件字节或文件对象。
        filename: 原始文件名。

    Returns:
        tuple[str, int]: 相对 stored_name 与字节大小。
    """
    if not is_allowed(filename):
        raise ApiError(
            '文件类型不在白名单内'
            '（docx/pdf/txt/md/jpg/jpeg/png/xlsx/csv/pptx/ppt/zip/rar/7z/tar/gz）',
            400,
        )
    data = stream.read() if hasattr(stream, 'read') else stream
    if not data:
        raise ApiError('不能上传空文件')
    if len(data) > MAX_DOCUMENT_SIZE:
        raise ApiError('单个文件不能超过 100MB', 413)

    original = (filename or '').strip() or 'unnamed'
    safe = _safe_filename(original)
    stored = f'{uuid.uuid4().hex}_{safe}'
    path = os.path.join(document_dir(document_id), stored)
    with open(path, 'wb') as handle:
        handle.write(data)
    relative = f'documents/{document_id}/{stored}'
    return relative, len(data)


def remove_version_file(version):
    """
    删除版本文件。

    Args:
        version: DocumentVersion 对象。

    Returns:
        bool: 是否实际删除了文件。
    """
    path = version_path(version)
    if os.path.exists(path):
        os.remove(path)
        return True
    return False
