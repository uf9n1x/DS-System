"""文档内嵌图片：落盘、签名 URL 与校验。

为什么单独存储：`document_versions.content_text` 是 MySQL TEXT（64KB），
放不下 base64 图片；且 `<img>` 不会带 Authorization 头，无法直接走 JWT。
因此图片独立落盘，用短时效 HMAC 签名 URL 提供只读访问。
"""

import hashlib
import hmac
import os
import re
import time
import uuid
from urllib.parse import urlencode

from flask import current_app, has_app_context

from ..config import SECRET_KEY
from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..utils.paths import get_upload_folder
from .acl import assert_node_visible, permission_at_least

MAX_DOCUMENT_IMAGE_SIZE = 5 * 1024 * 1024
IMAGE_EXTENSIONS = {
    'png': 'image/png',
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'gif': 'image/gif',
    'webp': 'image/webp',
}
_NAME_RE = re.compile(r'^[A-Za-z0-9_-]{8,64}\.(png|jpe?g|gif|webp)$')
_SIG_RE = re.compile(r'[0-9a-fA-F]{64}')


def _secret():
    """
    取签名密钥：优先应用配置，便于测试覆盖；无上下文时回落到模块配置。

    Returns:
        str: HMAC 密钥。
    """
    if has_app_context():
        return current_app.config.get('SECRET_KEY') or SECRET_KEY
    return SECRET_KEY


def _image_dir(document_id):
    """
    返回并创建文档图片目录。

    Args:
        document_id: 文档主键。

    Returns:
        str: 绝对目录路径。
    """
    path = os.path.join(
        get_upload_folder(), 'documents', str(document_id), 'images',
    )
    os.makedirs(path, exist_ok=True)
    return path


def image_path(document_id, name):
    """
    返回图片绝对路径，并校验文件名符合白名单以防路径穿越。

    Args:
        document_id: 文档主键。
        name: 图片文件名。

    Returns:
        str: 图片绝对路径。

    Raises:
        ApiError: 文件名不符合白名单时返回 400。
    """
    if not _NAME_RE.match(name or ''):
        raise ApiError('图片名不合法', 400)
    return os.path.join(_image_dir(document_id), name)


def save_document_image(user, document, stream, filename):
    """
    保存一张文档图片，要求对文档节点具备 edit 权限。

    Args:
        user: 操作人。
        document: Document 对象。
        stream: 文件对象或字节。
        filename: 原始文件名，仅用于取扩展名。

    Returns:
        dict: {'name', 'size', 'mime'}。

    Raises:
        ApiError: 无 edit 权限、扩展名不合法、内容为空或超过 5MB。
    """
    node = db.session.get(Node, document.node_id)
    permission = assert_node_visible(
        user, node, 'view', missing_message='文档不存在',
    )
    if not permission_at_least(permission, 'edit'):
        raise ApiError('没有编辑该文档的权限', 403)

    extension = (filename or '').rsplit('.', 1)[-1].lower()
    if '.' not in (filename or '') or extension not in IMAGE_EXTENSIONS:
        raise ApiError('只允许 png/jpg/jpeg/gif/webp 图片', 400)
    data = stream.read() if hasattr(stream, 'read') else stream
    if not data:
        raise ApiError('图片内容为空', 400)
    if len(data) > MAX_DOCUMENT_IMAGE_SIZE:
        raise ApiError('单张图片不能超过 5MB', 413)

    name = f'{uuid.uuid4().hex}.{extension}'
    with open(image_path(document.id, name), 'wb') as handle:
        handle.write(data)
    return {
        'name': name,
        'size': len(data),
        'mime': IMAGE_EXTENSIONS[extension],
    }


def _signature(document_id, name, exp):
    """
    计算绑定文档、文件名与过期时间的 HMAC-SHA256 十六进制签名。

    Args:
        document_id: 文档主键。
        name: 图片文件名。
        exp: 过期 Unix 时间戳。

    Returns:
        str: 十六进制签名。
    """
    message = f'{document_id}:{name}:{exp}'.encode('utf-8')
    return hmac.new(
        _secret().encode('utf-8'), message, hashlib.sha256,
    ).hexdigest()


def sign_image_url(document_id, name, ttl=86400):
    """
    生成短时效签名 URL。

    Args:
        document_id: 文档 ID。
        name: 图片文件名。
        ttl: 有效期秒数，负数用于测试过期。

    Returns:
        str: 可直接放进 <img src> 的相对 URL。
    """
    exp = int(time.time()) + int(ttl)
    query = urlencode({'exp': exp, 'sig': _signature(document_id, name, exp)})
    return f'/api/documents/{document_id}/images/{name}?{query}'


def verify_image_signature(document_id, name, exp, sig):
    """
    校验签名与有效期，失败统一返回 False（由调用方转 403）。

    Args:
        document_id: 文档 ID。
        name: 图片文件名。
        exp: 过期时间戳，可为字符串或整数。
        sig: 客户端提供的签名。

    Returns:
        bool: 签名有效且未过期时为 True。
    """
    if not sig or not exp:
        return False
    try:
        exp_value = int(exp)
    except (TypeError, ValueError):
        return False
    if exp_value < int(time.time()):
        return False
    expected = _signature(document_id, name, exp_value)
    sig_text = str(sig)
    if not _SIG_RE.fullmatch(sig_text):
        return False
    return hmac.compare_digest(expected, sig_text)


def list_document_images(document):
    """
    列出文档已上传的合法图片文件名，按名称排序。

    Args:
        document: Document 对象。

    Returns:
        list[str]: 图片文件名列表。
    """
    folder = _image_dir(document.id)
    return sorted(
        name for name in os.listdir(folder)
        if _NAME_RE.match(name)
    )
