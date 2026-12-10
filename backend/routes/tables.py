"""资料表接口：建表、结构、行、导入导出、附件。"""

from urllib.parse import quote

from flask import Blueprint, Response, jsonify, request, send_file
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.attachment import Attachment
from ..models.table_meta import TableField
from ..services.attachments import (
    attachment_file,
    delete_attachment,
    list_row_attachments,
    save_attachment,
)
from ..services.audit import record_audit
from ..services.nodes import get_node, soft_delete_subtree
from ..services.table_export import (
    build_template,
    count_export_rows,
    export_hint_rows,
    export_table,
)
from ..services.table_import import (
    import_into_new_table,
    import_rows,
    infer_columns,
)
from ..services.table_rows import (
    MAX_ROW_ID,
    create_row,
    delete_row,
    delete_rows_bulk,
    list_rows,
    update_row,
)
from ..utils.http import content_disposition
from ..utils.params import parse_positive_int
from ..services.tables import (
    active_fields,
    create_table,
    get_table_meta,
    update_table_structure,
)
from ..utils.auth import get_current_user

bp = Blueprint('tables', __name__, url_prefix='/api/tables')
MAX_EXPORT_IDS = 5000


def _table_payload(meta, user=None):
    """把表元数据序列化为接口结构，并附带当前用户权限。"""
    from ..services.acl import effective_permission

    node = meta.node
    return {
        'id': meta.id,
        'node_id': meta.node_id,
        'display_name': node.name if node else None,
        'physical_name': meta.physical_name,
        'description': meta.description,
        'row_count': meta.row_count,
        'version': meta.version,
        'permission': effective_permission(user, node) if user else None,
        'fields': active_fields(meta),
    }


def _read_upload(field_name='file'):
    """读取并校验上传文件。"""
    upload = request.files.get(field_name)
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    return upload.read(), upload.filename


def _row_filters():
    """从查询参数中提取 f_ 前缀的字段筛选条件。"""
    return {
        key: value
        for key, value in request.args.items()
        if key.startswith('f_') and value
    }


def _parse_export_ids():
    """
    解析选中导出的 ids 查询参数。

    Returns:
        list[int] | None: 参数不存在时返回 None；存在时返回去重后的合法 id。

    Raises:
        ApiError: 参数存在但没有任何合法 id，或去重后超过上限时返回 400；
            使用 `ids[]` 数组形式时也返回 400（不能静默退化成整表导出）。
    """
    # axios 默认把数组序列化成 ids[]=1&ids[]=2；若只认精确的 ids 键，
    # 参数会被静默忽略并导出整表，用户会误以为"导出选中"失效。
    # 这里显式拒绝，让调用方立刻发现序列化方式错误。
    if any(key.startswith('ids[') for key in request.args.keys()):
        raise ApiError(
            'ids 必须使用逗号分隔形式，例如 ids=1,2,3', 400
        )
    if 'ids' not in request.args:
        return None

    row_ids = []
    seen = set()
    for token in (request.args.get('ids') or '').split(','):
        try:
            value = int(token.strip())
        except (TypeError, ValueError):
            continue
        if value <= 0 or value > MAX_ROW_ID or value in seen:
            continue
        seen.add(value)
        row_ids.append(value)

    if not row_ids:
        raise ApiError('ids 不包含有效行 ID', 400)
    if len(row_ids) > MAX_EXPORT_IDS:
        raise ApiError(f'选中导出行数不能超过 {MAX_EXPORT_IDS} 行', 400)
    return row_ids


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_table_endpoint():
    """字段设计器建表。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    if data.get('parent_id') is None:
        raise ApiError('请选择分类后再建表', 400)
    meta = create_table(
        user,
        data.get('parent_id'),
        data.get('display_name'),
        data.get('description', ''),
        data.get('fields') or [],
    )
    record_audit(
        'table.create',
        target_type='table',
        target_id=meta.id,
        target_name=data.get('display_name'),
        detail={'physical_name': meta.physical_name},
        user=user,
    )
    db.session.commit()
    return jsonify({'table': _table_payload(meta, user)}), 201


@bp.route('/import', methods=['POST'], strict_slashes=False)
@jwt_required()
def import_table_endpoint():
    """导入建表；mode=preview 时只返回类型推断结果。"""
    user = get_current_user()
    file_bytes, filename = _read_upload()
    if request.args.get('mode', 'commit') == 'preview':
        return jsonify({'columns': infer_columns(
            file_bytes, filename, request.form.get('sheet') or None
        )}), 200

    parent_id = request.form.get('parent_id', type=int)
    display_name = (request.form.get('display_name') or '').strip()
    if not display_name:
        raise ApiError('缺少表显示名')
    meta, imported = import_into_new_table(
        user, parent_id, display_name, file_bytes, filename
    )
    record_audit(
        'table.import_create',
        target_type='table',
        target_id=meta.id,
        target_name=display_name,
        detail={'imported': imported},
        user=user,
    )
    return jsonify({
        'table': _table_payload(meta, user),
        'imported': imported,
    }), 201


@bp.route('/<int:table_id>', methods=['GET'], strict_slashes=False)
@jwt_required()
def table_detail(table_id):
    """返回表元数据与字段定义。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    return jsonify({'table': _table_payload(meta, user)}), 200


@bp.route('/<int:table_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def update_table_endpoint(table_id):
    """修改表显示名、说明与结构。"""
    user = get_current_user()
    meta = update_table_structure(
        user, table_id, request.get_json(silent=True) or {}
    )
    record_audit(
        'table.update',
        target_type='table',
        target_id=meta.id,
        target_name=_table_payload(meta, user)['display_name'],
        detail={'version': meta.version},
        user=user,
    )
    db.session.commit()
    return jsonify({'table': _table_payload(meta, user)}), 200


@bp.route('/<int:table_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def delete_table_endpoint(table_id):
    """软删除资料表节点。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'manage')
    node = get_node(meta.node_id)
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'table.delete',
        target_type='table',
        target_id=meta.id,
        target_name=node.name,
        detail={'batch_id': batch_id},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:table_id>/rows', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_rows_endpoint(table_id):
    """分页、排序、搜索行数据。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    page = parse_positive_int(request.args.get('page'), 'page')
    page_size = parse_positive_int(
        request.args.get('page_size'), 'page_size', 50, 500, strict_max=True
    )
    items, total = list_rows(
        meta,
        page=page,
        page_size=page_size,
        sort_by=request.args.get('sort_by'),
        sort_dir=request.args.get('sort_dir', 'asc'),
        filters=_row_filters(),
    )
    return jsonify({
        'rows': items,
        'total': total,
        'page': page,
        'page_size': page_size,
        'fields': active_fields(meta),
    }), 200


@bp.route('/<int:table_id>/rows', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_row_endpoint(table_id):
    """新增一行。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    row = create_row(meta, user, data.get('values') or {})
    record_audit(
        'table.row.create',
        target_type='table_row',
        target_id=row['id'],
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'row': row}), 201


@bp.route('/<int:table_id>/rows/<int:row_id>', methods=['PUT'], strict_slashes=False)
@jwt_required()
def update_row_endpoint(table_id, row_id):
    """更新一行，默认启用乐观锁。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    if 'version' not in data:
        raise ApiError('缺少 version，无法校验并发')
    row = update_row(
        meta, user, row_id,
        data.get('values') or {},
        data['version'],
        force=bool(data.get('force', False)),
    )
    record_audit(
        'table.row.update',
        target_type='table_row',
        target_id=row_id,
        target_name=meta.physical_name,
        detail={'force': bool(data.get('force', False))},
        user=user,
    )
    db.session.commit()
    return jsonify({'row': row}), 200


@bp.route('/<int:table_id>/rows/<int:row_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def delete_row_endpoint(table_id, row_id):
    """物理删除一行及其附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    delete_row(meta, user, row_id)
    record_audit(
        'table.row.delete',
        target_type='table_row',
        target_id=row_id,
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '已删除'}), 200


@bp.route(
    '/<int:table_id>/rows/batch-delete',
    methods=['POST'],
    strict_slashes=False,
)
@jwt_required()
def batch_delete_rows_endpoint(table_id):
    """批量物理删除行及其附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise ApiError('请求体必须是 JSON 对象', 400)
    result = delete_rows_bulk(meta, user, data.get('ids'))
    record_audit(
        'table.row.batch_delete',
        target_type='table',
        target_id=meta.id,
        target_name=meta.physical_name,
        detail={
            'requested': len(data.get('ids')),
            'requested_unique': result['deleted_rows'] + len(result['missing']),
            'deleted_rows': result['deleted_rows'],
            'deleted_attachments': result['deleted_attachments'],
            'missing': result['missing'],
        },
        user=user,
    )
    db.session.commit()
    return jsonify(result), 200


@bp.route('/<int:table_id>/rows/import', methods=['POST'], strict_slashes=False)
@jwt_required()
def import_rows_endpoint(table_id):
    """向已有表导入，全有或全无。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    file_bytes, filename = _read_upload()
    allow_duplicates = request.form.get('allow_duplicates', 'false') == 'true'
    try:
        result = import_rows(
            meta, user, file_bytes, filename,
            allow_duplicates=allow_duplicates,
            sheet=request.form.get('sheet') or None,
        )
    except ApiError as error:
        if error.detail and error.detail.get('report'):
            error.detail['report'] = _encode_report(error.detail['report'])
        raise
    record_audit(
        'table.import',
        target_type='table',
        target_id=meta.id,
        target_name=meta.physical_name,
        detail=result,
        user=user,
    )
    return jsonify(result), 200


def _encode_report(content):
    """把错误报告字节转为可 JSON 传输的 base64。"""
    import base64

    return base64.b64encode(content).decode('ascii')


@bp.route('/<int:table_id>/template', methods=['GET'], strict_slashes=False)
@jwt_required()
def download_template_endpoint(table_id):
    """下载当前表的导入模板（表头与字段显示名一致）。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    fmt = request.args.get('format', 'xlsx')
    sample = request.args.get('sample') == '1'
    content, filename, mime = build_template(meta, fmt=fmt, sample=sample)

    fields = active_fields(meta)
    notes = []
    if any(field['field_type'] == 'attachment' for field in fields):
        notes.append('附件列无法通过导入上传，请在页面单独上传')
    if any(field['field_type'] in ('date', 'datetime') for field in fields):
        notes.append('日期请填 YYYY-MM-DD，日期时间填 YYYY-MM-DD HH:MM:SS')
    headers = {'Content-Disposition': content_disposition(filename)}
    if notes:
        headers['X-Template-Note'] = quote('；'.join(notes), safe='')
        headers['X-Template-Note-Encoded'] = '1'

    return Response(content, mimetype=mime, headers=headers)


@bp.route('/<int:table_id>/export', methods=['GET'], strict_slashes=False)
@jwt_required()
def export_endpoint(table_id):
    """导出 xlsx / csv，可选含附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    fmt = request.args.get('format', 'xlsx')
    include_attachments = request.args.get('include_attachments') == 'true'
    row_ids = _parse_export_ids()
    filters = None if row_ids is not None else _row_filters()
    total = count_export_rows(meta, filters, row_ids)
    content, filename, mime = export_table(
        meta, user,
        fmt=fmt,
        filters=filters,
        sort_by=request.args.get('sort_by'),
        sort_dir=request.args.get('sort_dir', 'asc'),
        include_attachments=include_attachments,
        row_ids=row_ids,
    )
    detail = {
        'format': fmt,
        'filters': {} if row_ids is not None else filters,
        'include_attachments': include_attachments,
    }
    if row_ids is not None:
        detail['row_ids'] = row_ids
    record_audit(
        'table.export',
        target_type='table',
        target_id=meta.id,
        target_name=meta.physical_name,
        detail=detail,
        user=user,
    )
    db.session.commit()
    headers = {
        'Content-Disposition': content_disposition(filename),
        # 前端据此显示"正在导出 N 行"，避免大表导出时页面像卡死（B6）
        'X-Export-Rows': str(total),
    }
    hint_threshold = export_hint_rows()
    if hint_threshold and total > hint_threshold:
        headers['X-Export-Hint'] = quote(
            f'共 {total} 行，数据量较大，导出期间请勿关闭页面',
            safe='',
        )
        headers['X-Export-Hint-Encoded'] = '1'
    return Response(content, mimetype=mime, headers=headers)


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments',
    methods=['GET'],
    strict_slashes=False,
)
@jwt_required()
def list_attachments_endpoint(table_id, row_id):
    """列出某行的附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    grouped = list_row_attachments(meta, row_id)
    # JSON 对象的键只能是字符串；默认槽位（field_id=None）统一命名为 default
    payload = {
        ('default' if field_id is None else str(field_id)): items
        for field_id, items in grouped.items()
    }
    return jsonify({'attachments': payload}), 200


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments',
    methods=['POST'],
    strict_slashes=False,
)
@jwt_required()
def upload_attachment_endpoint(table_id, row_id):
    """给某行上传附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    field_id = request.form.get('field_id', type=int)
    field = None
    if field_id is not None:
        field = db.session.get(TableField, field_id)
        if field is None or field.table_meta_id != meta.id:
            raise ApiError('附件字段不存在', 404)
        if field.field_type != 'attachment':
            raise ApiError('目标字段不是附件字段', 400)
    upload = request.files.get('file')
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    attachment = save_attachment(
        meta, field, row_id, user, upload, upload.filename, upload.mimetype
    )
    record_audit(
        'table.attachment.upload',
        target_type='attachment',
        target_id=attachment.id,
        target_name=attachment.filename,
        user=user,
    )
    db.session.commit()
    return jsonify({'attachment': attachment.to_dict()}), 201


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments/<int:attachment_id>',
    methods=['DELETE'],
    strict_slashes=False,
)
@jwt_required()
def delete_attachment_endpoint(table_id, row_id, attachment_id):
    """删除一个附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    delete_attachment(meta, attachment_id, user, row_id=row_id)
    record_audit(
        'table.attachment.delete',
        target_type='attachment',
        target_id=attachment_id,
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '附件已删除'}), 200


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments/<int:attachment_id>/download',
    methods=['GET'],
    strict_slashes=False,
)
@jwt_required()
def download_attachment_endpoint(table_id, row_id, attachment_id):
    """下载一个附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    path = attachment_file(meta, attachment_id, user, row_id=row_id)
    attachment = db.session.get(Attachment, attachment_id)
    record_audit(
        'table.attachment.download',
        target_type='attachment',
        target_id=attachment_id,
        target_name=attachment.filename,
        user=user,
    )
    db.session.commit()
    response = send_file(
        path,
        mimetype=attachment.mime or 'application/octet-stream',
        as_attachment=True,
        download_name=attachment.filename,
    )
    response.headers['Content-Disposition'] = content_disposition(
        attachment.filename
    )
    return response
