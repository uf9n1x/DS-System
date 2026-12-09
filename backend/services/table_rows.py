"""资料表行 CRUD：原生 SQL、分页搜索、乐观锁。"""

from datetime import datetime

from flask import current_app
from sqlalchemy import text

from ..errors import ApiError
from ..extensions import db
from ..models.user import User
from ..utils.identifiers import validate_column_name, validate_physical_name
from .field_types import FieldValueError, cast_value, serialize_value
from .tables import active_fields

SYSTEM_COLUMNS = (
    'id', '_version', '_created_by', '_created_at', '_updated_by', '_updated_at'
)
ROW_DELETE_HOOKS = []
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500
MAX_BULK_DELETE = 500
MAX_ROW_ID = 2 ** 63 - 1


def register_row_delete_hook(handler):
    """
    注册行删除后的清理钩子，用于附件等关联资源。

    Args:
        handler: 接收 (table_meta, row_id) 的可调用对象。
    """
    if handler not in ROW_DELETE_HOOKS:
        ROW_DELETE_HOOKS.append(handler)


def _data_engine():
    """返回 ds_data 库的 engine。"""
    return db.engines['data']


def _field_map(meta):
    """返回物理列名到字段定义的映射。"""
    return {item['name']: item for item in active_fields(meta)}


def _coerce_values(meta, values):
    """
    校验并转换提交值。

    Args:
        meta: 表元数据。
        values: 前端提交的字段字典。

    Returns:
        dict: 物理列名到数据库值的映射。
    """
    fields = _field_map(meta)
    unknown = set(values) - set(fields)
    if unknown:
        raise ApiError(f'未知字段：{", ".join(sorted(unknown))}')

    result = {}
    for name, field in fields.items():
        if field['field_type'] == 'attachment':
            continue
        if name not in values:
            continue
        try:
            result[name] = cast_value(field, values[name])
        except FieldValueError as exc:
            raise ApiError(f'“{field["display_name"]}”：{exc}', 400)
    return result


def _attachment_map(meta, row_ids):
    """
    批量读取多行的附件清单，避免逐行查询。

    Args:
        meta: 表元数据。
        row_ids: 行主键列表。

    Returns:
        dict[tuple[int, int], list[dict]]: (行 ID, 字段 ID) 到附件列表。
    """
    from ..models.attachment import Attachment

    if not row_ids:
        return {}
    rows = Attachment.query.filter(
        Attachment.scope == 'row',
        Attachment.table_meta_id == meta.id,
        Attachment.row_id.in_(list(row_ids)),
    ).order_by(Attachment.id.asc()).all()
    grouped = {}
    for item in rows:
        grouped.setdefault((item.row_id, item.field_id), []).append(item.to_dict())
    return grouped


def _row_to_dict(meta, row, attachments=None):
    """
    把原生查询结果转为接口结构。

    Args:
        meta: 表元数据。
        row: SQLAlchemy RowMapping。
        attachments: 可选的附件映射，缺省时附件字段为空列表。

    Returns:
        dict: 含系统列与业务字段的字典。
    """
    fields = _field_map(meta)
    payload = {
        'id': row['id'],
        '_version': row['_version'],
        '_created_by': row['_created_by'],
        '_created_at': serialize_value(row['_created_at']),
        '_updated_by': row['_updated_by'],
        '_updated_at': serialize_value(row['_updated_at']),
    }
    for name, field in fields.items():
        if field['field_type'] == 'attachment':
            payload[name] = (attachments or {}).get((row['id'], field['id']), [])
            continue
        payload[name] = serialize_field_value(field, row[name])
    # 默认附件槽位（未绑定附件字段）单独放在 _attachments，
    # 避免与业务字段重名，也让前端能统一渲染“其他附件”。
    payload['_attachments'] = (attachments or {}).get((row['id'], None), [])
    return payload


def serialize_field_value(field, value):
    """
    按字段类型序列化单个值，供行序列化、导入去重与导出一致使用。

    Args:
        field: 字段定义字典。
        value: 数据库原生值或已转换值。

    Returns:
        object: 可比较、可 JSON 序列化的值。
    """
    if value is None:
        return None
    if field['field_type'] == 'bool':
        return bool(value)
    if field['field_type'] == 'decimal':
        # 行序列化结果已经是 4 位小数字符串，导入去重时二次调用必须幂等
        if isinstance(value, str):
            return value
        return f'{value:.4f}'
    return serialize_value(value)


def _select_columns(meta):
    """生成安全的查询列清单。"""
    names = list(SYSTEM_COLUMNS)
    names.extend(
        name for name, field in _field_map(meta).items()
        if field['field_type'] != 'attachment'
    )
    for name in names:
        if name not in SYSTEM_COLUMNS:
            validate_column_name(name)
    return ', '.join(f'`{name}`' for name in names)


def _build_filters(meta, filters):
    """
    构造搜索条件与参数。

    Args:
        meta: 表元数据。
        filters: 字段名到关键词的映射。

    Returns:
        tuple[str, dict]: WHERE 片段与参数。
    """
    fields = _field_map(meta)
    clauses = []
    params = {}
    for index, (name, keyword) in enumerate((filters or {}).items()):
        if name not in fields:
            raise ApiError(f'不支持的筛选字段：{name}')
        if fields[name]['field_type'] not in ('text', 'textarea', 'select'):
            raise ApiError(f'字段“{fields[name]["display_name"]}”不支持文本搜索')
        validate_column_name(name)
        key = f'kw_{index}'
        clauses.append(f'`{name}` LIKE :{key}')
        params[key] = f'%{keyword}%'
    return (' AND '.join(clauses), params)


def _normalize_row_ids(row_ids):
    """
    校验并去重选中导出的行主键。

    Args:
        row_ids: 行主键列表。

    Returns:
        list[int]: 去重后保持首次出现顺序的合法 id。

    Raises:
        ApiError: 全部 id 无效时返回 400。
    """
    normalized = []
    seen = set()
    for item in row_ids:
        if isinstance(item, bool):
            continue
        try:
            value = int(item)
        except (TypeError, ValueError):
            continue
        if value <= 0 or value > MAX_ROW_ID or value in seen:
            continue
        seen.add(value)
        normalized.append(value)
    if not normalized:
        raise ApiError('ids 不包含有效行 ID', 400)
    return normalized


def list_rows(meta, page=1, page_size=DEFAULT_PAGE_SIZE, sort_by=None,
              sort_dir='asc', filters=None, row_ids=None):
    """
    分页查询行。

    Args:
        meta: 表元数据。
        page: 页码，从 1 开始。
        page_size: 每页条数，最大 500。
        sort_by: 排序列名，缺省按 id。
        sort_dir: asc 或 desc。
        filters: 字段关键词筛选。
        row_ids: 选中行主键；非 None 时只查询这些行，并忽略 filters。

    Returns:
        tuple[list[dict], int]: 当前页数据与总数。

    Raises:
        ApiError: row_ids 为空或全部无效时返回 400。
    """
    validate_physical_name(meta.physical_name)
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or DEFAULT_PAGE_SIZE), 1), MAX_PAGE_SIZE)

    sort_by = sort_by or 'id'
    if sort_by not in SYSTEM_COLUMNS:
        validate_column_name(sort_by)
        if sort_by not in _field_map(meta):
            raise ApiError(f'不支持的排序字段：{sort_by}')
    direction = 'DESC' if str(sort_dir).lower() == 'desc' else 'ASC'

    if row_ids is None:
        where_sql, params = _build_filters(meta, filters)
    else:
        normalized_ids = _normalize_row_ids(row_ids)
        placeholders = ', '.join(
            f':row_id_{index}' for index in range(len(normalized_ids))
        )
        where_sql = f'`id` IN ({placeholders})'
        params = {
            f'row_id_{index}': row_id
            for index, row_id in enumerate(normalized_ids)
        }
    where_clause = f'WHERE {where_sql}' if where_sql else ''
    table_name = meta.physical_name

    with _data_engine().connect() as connection:
        total = connection.execute(
            text(f'SELECT COUNT(*) FROM `{table_name}` {where_clause}'),
            params,
        ).scalar_one()
        rows = connection.execute(
            text(
                f'SELECT {_select_columns(meta)} FROM `{table_name}` '
                f'{where_clause} ORDER BY `{sort_by}` {direction}, `id` {direction} '
                'LIMIT :limit OFFSET :offset'
            ),
            {**params, 'limit': page_size, 'offset': (page - 1) * page_size},
        ).mappings().all()
    attachments = _attachment_map(meta, [row['id'] for row in rows])
    return [
        _row_to_dict(meta, row, attachments) for row in rows
    ], int(total)


def get_row(meta, row_id):
    """
    读取单行。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        dict: 行数据。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().connect() as connection:
        row = connection.execute(
            text(
                f'SELECT {_select_columns(meta)} FROM `{meta.physical_name}` '
                'WHERE `id` = :row_id'
            ),
            {'row_id': int(row_id)},
        ).mappings().first()
    if row is None:
        raise ApiError('记录不存在', 404)
    attachments = _attachment_map(meta, [row['id']])
    return _row_to_dict(meta, row, attachments)


def create_row(meta, user, values):
    """
    新增一行。

    Args:
        meta: 表元数据。
        user: 操作人。
        values: 业务字段值。

    Returns:
        dict: 新增后的行数据。
    """
    validate_physical_name(meta.physical_name)
    payload = _coerce_values(meta, values)
    fields = _field_map(meta)
    for name, field in fields.items():
        if field['is_required'] and field['field_type'] != 'attachment':
            if payload.get(name) in (None, ''):
                raise ApiError(f'“{field["display_name"]}”为必填', 400)

    now = datetime.now()
    columns = list(payload.keys()) + [
        '_version', '_created_by', '_created_at', '_updated_by', '_updated_at',
    ]
    params = dict(payload)
    params.update({
        '_version': 0,
        '_created_by': user.id,
        '_created_at': now,
        '_updated_by': user.id,
        '_updated_at': now,
    })
    placeholders = ', '.join(f':{name}' for name in columns)
    column_sql = ', '.join(f'`{name}`' for name in columns)

    with _data_engine().begin() as connection:
        result = connection.execute(
            text(
                f'INSERT INTO `{meta.physical_name}` ({column_sql}) '
                f'VALUES ({placeholders})'
            ),
            params,
        )
        row_id = result.lastrowid
    meta.row_count = (meta.row_count or 0) + 1
    db.session.flush()
    return get_row(meta, row_id)


def update_row(meta, user, row_id, values, version, force=False):
    """
    更新一行，默认使用乐观锁。

    Args:
        meta: 表元数据。
        user: 操作人。
        row_id: 行主键。
        values: 待更新字段。
        version: 客户端持有的版本号。
        force: 是否强制覆盖冲突。

    Returns:
        dict: 更新后的行数据。
    """
    validate_physical_name(meta.physical_name)
    payload = _coerce_values(meta, values)
    if not payload:
        raise ApiError('没有可更新的字段')

    assignments = ', '.join(f'`{name}` = :{name}' for name in payload)
    params = dict(payload)
    params.update({
        'row_id': int(row_id),
        'version': int(version),
        'updated_by': user.id,
        'updated_at': datetime.now(),
    })
    where_version = '' if force else 'AND `_version` = :version'

    with _data_engine().begin() as connection:
        result = connection.execute(
            text(
                f'UPDATE `{meta.physical_name}` SET {assignments}, '
                '`_version` = `_version` + 1, '
                '`_updated_by` = :updated_by, `_updated_at` = :updated_at '
                f'WHERE `id` = :row_id {where_version}'
            ),
            params,
        )
        affected = result.rowcount

    if affected == 0:
        current = get_row(meta, row_id)
        if force:
            raise ApiError('记录不存在', 404)
        user_id = current['_updated_by']
        actor = db.session.get(User, user_id) if user_id else None
        raise ApiError(
            f'该记录已被 {actor.username if actor else "他人"} 于 '
            f'{current["_updated_at"] or "未知时间"} 修改',
            409,
            detail={
                'conflict': {
                    'username': actor.username if actor else None,
                    'updated_at': current['_updated_at'],
                    'version': current['_version'],
                },
            },
        )
    return get_row(meta, row_id)


def delete_row(meta, user, row_id):
    """
    物理删除一行，并触发关联资源清理。

    Args:
        meta: 表元数据。
        user: 操作人。
        row_id: 行主键。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().begin() as connection:
        result = connection.execute(
            text(f'DELETE FROM `{meta.physical_name}` WHERE `id` = :row_id'),
            {'row_id': int(row_id)},
        )
        affected = result.rowcount
    if affected == 0:
        raise ApiError('记录不存在', 404)

    for handler in list(ROW_DELETE_HOOKS):
        handler(meta, int(row_id))
    meta.row_count = max((meta.row_count or 0) - 1, 0)
    db.session.flush()


def _normalize_bulk_delete_ids(ids):
    """
    校验并去重批量删除的行主键。

    Args:
        ids: 前端提交的 ids，必须为非空列表。

    Returns:
        list[int]: 去重后保持首次出现顺序的 id 列表。

    Raises:
        ApiError: ids 非列表、为空、含非法值或去重后超过上限时返回 400。
    """
    if not isinstance(ids, list):
        raise ApiError('ids 必须是数组', 400)
    if not ids:
        raise ApiError('请选择要删除的行', 400)
    if len(ids) > MAX_BULK_DELETE:
        raise ApiError(f'单次最多删除 {MAX_BULK_DELETE} 行', 400)

    seen = set()
    result = []
    for item in ids:
        # bool 是 int 的子类，必须显式排除
        if (
            isinstance(item, bool)
            or not isinstance(item, int)
            or item <= 0
            or item > MAX_ROW_ID
        ):
            raise ApiError('ids 只能包含正整数', 400)
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    if len(result) > MAX_BULK_DELETE:
        raise ApiError(f'单次最多删除 {MAX_BULK_DELETE} 行', 400)
    return result


def delete_rows_bulk(meta, user, ids):
    """
    在单个 ds_data 事务内批量物理删除行，并触发附件清理钩子。

    Args:
        meta: 表元数据。
        user: 操作人（权限已在路由层校验）。
        ids: 待删除的行主键列表。

    Returns:
        dict: deleted_rows、deleted_attachments 与按请求顺序排列的 missing。
    """
    validate_physical_name(meta.physical_name)
    row_ids = _normalize_bulk_delete_ids(ids)
    table_name = meta.physical_name

    select_params = {
        f'select_{index}': row_id for index, row_id in enumerate(row_ids)
    }
    select_placeholders = ', '.join(
        f':select_{index}' for index in range(len(row_ids))
    )
    with _data_engine().begin() as connection:
        existing = connection.execute(
            text(
                f'SELECT `id` FROM `{table_name}` '
                f'WHERE `id` IN ({select_placeholders}) FOR UPDATE'
            ),
            select_params,
        ).scalars().all()
        existing_ids = {int(item) for item in existing}
        deleted_ids = [item for item in row_ids if item in existing_ids]
        missing = [item for item in row_ids if item not in existing_ids]

        if deleted_ids:
            delete_params = {
                f'delete_{index}': row_id
                for index, row_id in enumerate(deleted_ids)
            }
            delete_placeholders = ', '.join(
                f':delete_{index}' for index in range(len(deleted_ids))
            )
            result = connection.execute(
                text(
                    f'DELETE FROM `{table_name}` '
                    f'WHERE `id` IN ({delete_placeholders})'
                ),
                delete_params,
            )
            if result.rowcount != len(deleted_ids):
                raise ApiError('部分记录已被其他操作删除，请刷新后重试', 409)

    deleted_attachments = 0
    for row_id in deleted_ids:
        for handler in list(ROW_DELETE_HOOKS):
            try:
                with db.session.begin_nested():
                    cleaned = handler(meta, row_id)
                deleted_attachments += cleaned or 0
            except Exception:
                current_app.logger.warning(
                    '批量删除附件清理失败 table_id=%s row_id=%s handler=%s',
                    meta.id,
                    row_id,
                    getattr(handler, '__name__', repr(handler)),
                    exc_info=True,
                )

    meta.row_count = max((meta.row_count or 0) - len(deleted_ids), 0)
    db.session.flush()
    return {
        'deleted_rows': len(deleted_ids),
        'deleted_attachments': deleted_attachments,
        'missing': missing,
    }


def recount_rows(meta):
    """
    重新统计物理表行数并写回元数据。

    Args:
        meta: 表元数据。

    Returns:
        int: 实际行数。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().connect() as connection:
        total = connection.execute(
            text(f'SELECT COUNT(*) FROM `{meta.physical_name}`')
        ).scalar_one()
    meta.row_count = int(total)
    db.session.flush()
    return meta.row_count


def create_rows_bulk(meta, user, rows):
    """
    在单个数据库事务内批量新增行，供导入使用。

    Args:
        meta: 表元数据。
        user: 操作人。
        rows: 已校验的业务字段列表。

    Returns:
        int: 成功写入的行数。
    """
    validate_physical_name(meta.physical_name)
    fields = _field_map(meta)
    now = datetime.now()
    statements = []
    for values in rows:
        payload = _coerce_values(meta, values)
        for name, field in fields.items():
            if field['is_required'] and field['field_type'] != 'attachment':
                if payload.get(name) in (None, ''):
                    raise ApiError(f'“{field["display_name"]}”为必填', 400)
        params = dict(payload)
        params.update({
            '_version': 0,
            '_created_by': user.id,
            '_created_at': now,
            '_updated_by': user.id,
            '_updated_at': now,
        })
        columns = list(payload.keys()) + [
            '_version', '_created_by', '_created_at', '_updated_by', '_updated_at',
        ]
        statements.append((
            'INSERT INTO `{table}` ({columns}) VALUES ({values})'.format(
                table=meta.physical_name,
                columns=', '.join(f'`{name}`' for name in columns),
                values=', '.join(f':{name}' for name in columns),
            ),
            params,
        ))

    with _data_engine().begin() as connection:
        for sql, params in statements:
            connection.execute(text(sql), params)
    meta.row_count = (meta.row_count or 0) + len(rows)
    db.session.flush()
    return len(rows)
