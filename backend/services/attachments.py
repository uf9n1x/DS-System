"""附件：落盘、清单、删除与随行清理。"""

import os
import uuid

from werkzeug.utils import secure_filename

from ..errors import ApiError
from ..extensions import db
from ..models.attachment import Attachment
from ..models.node import Node
from ..utils.paths import get_upload_folder
from .acl import assert_node_visible, permission_at_least

MAX_ATTACHMENT_SIZE = 100 * 1024 * 1024


def attachment_dir(meta, row_id, field_id=None):
    """
    返回并创建附件目录。

    Args:
        meta: 表元数据。
        row_id: 行主键。
        field_id: 字段主键；None 表示默认附件槽位。

    Returns:
        str: 绝对目录路径。
    """
    path = os.path.join(
        get_upload_folder(), 'attachments',
        str(meta.id), str(row_id),
        'default' if field_id is None else str(field_id),
    )
    os.makedirs(path, exist_ok=True)
    return path


def _require_edit(meta, user):
    """校验用户对表节点具备 edit 权限（附件属于行内容）。"""
    node = db.session.get(Node, meta.node_id)
    permission = assert_node_visible(
        user, node, 'view', missing_message='资料表不存在'
    )
    if not permission_at_least(permission, 'edit'):
        raise ApiError('没有编辑该资料表附件的权限', 403)


def _require_view(meta, user):
    """校验用户对表节点具备 view 权限。"""
    node = db.session.get(Node, meta.node_id)
    permission = assert_node_visible(
        user, node, 'view', missing_message='资料表不存在'
    )
    if not permission_at_least(permission, 'view'):
        raise ApiError('没有查看该资料表附件的权限', 403)


def save_attachment(meta, field, row_id, user, stream, filename, mime=None):
    """
    保存一个附件。

    Args:
        meta: 表元数据。
        field: TableField 对象，必须为 attachment 类型；None 表示默认附件槽位。
        row_id: 行主键。
        user: 操作人。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        mime: MIME 类型。

    Returns:
        Attachment: 附件记录。
    """
    _require_edit(meta, user)
    if field is not None and (
        field.field_type != 'attachment' or field.table_meta_id != meta.id
    ):
        raise ApiError('目标字段不是该表的附件字段')

    data = stream.read() if hasattr(stream, 'read') else stream
    if len(data) > MAX_ATTACHMENT_SIZE:
        raise ApiError('单个附件不能超过 100MB', 413)
    if not data:
        raise ApiError('不能上传空文件')

    original = (filename or '').strip() or 'unnamed'
    safe_name = secure_filename(original) or 'unnamed'
    stored = f'{uuid.uuid4().hex}_{safe_name}'
    field_id = field.id if field is not None else None
    directory = attachment_dir(meta, row_id, field_id)
    path = os.path.join(directory, stored)
    with open(path, 'wb') as handle:
        handle.write(data)

    attachment = Attachment(
        scope='row',
        table_meta_id=meta.id,
        row_id=int(row_id),
        field_id=field_id,
        filename=original,
        stored_name=os.path.join(
            'attachments', str(meta.id), str(row_id),
            'default' if field is None else str(field.id), stored
        ),
        size=len(data),
        mime=mime,
        uploaded_by=user.id,
    )
    db.session.add(attachment)
    db.session.flush()
    return attachment


def _remove_file(attachment):
    """删除附件对应的物理文件。"""
    path = os.path.join(get_upload_folder(), attachment.stored_name)
    if os.path.exists(path):
        os.remove(path)


def delete_attachment(meta, attachment_id, user, row_id=None):
    """
    删除一个附件。

    Args:
        meta: 表元数据。
        attachment_id: 附件主键。
        user: 操作人。
        row_id: 期望所属行主键；给出时必须与附件一致。

    Raises:
        ApiError: 附件不存在或不属于该表/该行时返回 404。
    """
    _require_edit(meta, user)
    attachment = db.session.get(Attachment, attachment_id)
    if attachment is None or attachment.table_meta_id != meta.id:
        raise ApiError('附件不存在', 404)
    if row_id is not None and attachment.row_id != int(row_id):
        raise ApiError('附件不存在', 404)
    _remove_file(attachment)
    db.session.delete(attachment)
    db.session.flush()


def attachment_file(meta, attachment_id, user, row_id=None):
    """
    读取附件并返回真实路径。

    Args:
        meta: 表元数据。
        attachment_id: 附件主键。
        user: 当前用户。
        row_id: 期望所属行主键；给出时必须与附件的 row_id 一致
            （阶段十二 Task4 / P11-017：防止跨行越权下载）。

    Returns:
        str: 附件在磁盘上的绝对路径。

    Raises:
        ApiError: 附件不存在、不属于该表/该行或文件已丢失。
    """
    _require_view(meta, user)
    attachment = db.session.get(Attachment, attachment_id)
    if attachment is None or attachment.table_meta_id != meta.id:
        raise ApiError('附件不存在', 404)
    if row_id is not None and attachment.row_id != int(row_id):
        raise ApiError('附件不存在', 404)
    path = os.path.join(get_upload_folder(), attachment.stored_name)
    if not os.path.exists(path):
        raise ApiError('附件文件已丢失', 404)
    return path


def list_row_attachments(meta, row_id):
    """
    列出某一行的全部附件，按字段分组。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        dict[int, list[dict]]: 字段 ID 到附件列表。
    """
    rows = Attachment.query.filter_by(
        scope='row', table_meta_id=meta.id, row_id=int(row_id)
    ).order_by(Attachment.id.asc()).all()
    grouped = {}
    for item in rows:
        grouped.setdefault(item.field_id, []).append(item.to_dict())
    return grouped


def purge_row_attachments(meta, row_id):
    """
    删除某行的全部附件文件与记录。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        int: 清理的附件数。
    """
    rows = Attachment.query.filter_by(
        scope='row', table_meta_id=meta.id, row_id=int(row_id)
    ).all()
    for item in rows:
        _remove_file(item)
        db.session.delete(item)
    db.session.flush()
    return len(rows)


def purge_attachments_for_table(meta):
    """
    删除一张资料表的全部附件文件与记录。

    Args:
        meta: 表元数据。

    Returns:
        int: 清理的附件数。
    """
    rows = Attachment.query.filter_by(table_meta_id=meta.id).all()
    for item in rows:
        _remove_file(item)
        db.session.delete(item)
    db.session.flush()
    return len(rows)


def _purge_row_handler(meta, row_id):
    """行删除钩子：清理该行附件。"""
    return purge_row_attachments(meta, row_id)


def register_hooks():
    """把行删除清理钩子注册到行服务。"""
    from .table_rows import ROW_DELETE_HOOKS, register_row_delete_hook

    if _purge_row_handler not in ROW_DELETE_HOOKS:
        register_row_delete_hook(_purge_row_handler)
