"""资料表：建表、元数据读取与结构演进。"""

from datetime import datetime

from sqlalchemy import text

from ..errors import ApiError
from ..extensions import db
from ..models.node import NODE_TABLE, Node
from ..models.table_meta import TableField, TableMeta
from ..utils.identifiers import generate_physical_name
from .acl import (
    assert_node_visible,
    effective_permission,
    permission_at_least,
)
from .field_types import FIELD_TYPES
from .nodes import create_node, get_node, rename_node
from .table_schema import (
    add_physical_column,
    create_physical_table,
    update_column_comment,
)

LOSSY_TRANSITIONS = {
    ('text', 'int'), ('text', 'decimal'), ('text', 'date'), ('text', 'datetime'),
    ('text', 'bool'), ('textarea', 'text'), ('textarea', 'int'),
    ('textarea', 'decimal'), ('textarea', 'date'), ('textarea', 'datetime'),
    ('textarea', 'bool'), ('decimal', 'int'), ('datetime', 'date'),
    ('select', 'int'), ('select', 'decimal'),
    ('int', 'bool'), ('bool', 'int'), ('bool', 'decimal'),
}

SAFE_TRANSITIONS = {
    ('text', 'textarea'), ('int', 'decimal'), ('date', 'datetime'),
    ('int', 'text'), ('decimal', 'text'), ('bool', 'text'),
}


def _data_engine():
    """返回 ds_data 库的 engine。"""
    return db.engines['data']


def _normalize_field_payload(payload, index):
    """校验并补全单个字段设计器输入。"""
    display_name = (payload.get('display_name') or '').strip()
    if not display_name:
        raise ApiError(f'第 {index + 1} 个字段缺少显示名')
    if len(display_name) > 100:
        raise ApiError(f'字段显示名过长：{display_name}')
    field_type = payload.get('field_type')
    if field_type not in FIELD_TYPES:
        raise ApiError(f'字段类型不合法：{field_type}')
    options = payload.get('options') or []
    if field_type == 'select':
        options = [str(item).strip() for item in options if str(item).strip()]
        if not options:
            raise ApiError(f'下拉字段“{display_name}”至少需要一个选项')
        if len(options) > 64:
            raise ApiError(f'下拉字段“{display_name}”选项过多')
    else:
        options = []
    return {
        'display_name': display_name,
        'field_type': field_type,
        'is_required': bool(payload.get('is_required', False)),
        'default_value': payload.get('default_value'),
        'options': options,
    }


def create_table(user, parent_id, display_name, description, fields):
    """
    在指定分类下创建资料表。

    Args:
        user: 操作人。
        parent_id: 父分类节点 ID。
        display_name: 表显示名，全库唯一。
        description: 表说明。
        fields: 字段设计器输入列表。

    Returns:
        TableMeta: 已建好的表元数据。
    """
    normalized = [
        _normalize_field_payload(item, index)
        for index, item in enumerate(fields or [])
    ]
    if not normalized:
        raise ApiError('至少需要一个字段')
    if all(item['field_type'] == 'attachment' for item in normalized):
        raise ApiError('至少需要一个非附件字段')

    if parent_id is None:
        raise ApiError('资料表必须建在分类下', 400)
    parent = get_node(parent_id)
    if not permission_at_least(effective_permission(user, parent), 'manage'):
        raise ApiError('没有在该分类下建表的权限', 403)

    physical_name = generate_physical_name()
    node = create_node(user, parent_id, NODE_TABLE, display_name)
    meta = TableMeta(
        node_id=node.id,
        physical_name=physical_name,
        description=(description or '').strip() or None,
        row_count=0,
        version=0,
    )
    db.session.add(meta)
    db.session.flush()

    field_dicts = []
    for index, item in enumerate(normalized, start=1):
        field = TableField(
            name=f'f_{index}',
            display_name=item['display_name'],
            field_type=item['field_type'],
            is_required=item['is_required'],
            default_value=item['default_value'],
            options=item['options'],
            sort_order=index,
        )
        meta.fields.append(field)
        field_dicts.append({
            'name': field.name,
            'display_name': field.display_name,
            'field_type': field.field_type,
            'is_required': field.is_required,
            'options': field.options,
        })

    try:
        create_physical_table(_data_engine(), physical_name, field_dicts)
    except Exception:
        db.session.rollback()
        raise
    db.session.flush()
    return meta


def get_table_meta(table_id, user, required='view'):
    """
    读取表元数据并校验权限。

    Args:
        table_id: table_meta 主键。
        user: 当前用户。
        required: 要求的最低权限。

    Returns:
        TableMeta: 表元数据。
    """
    meta = db.session.get(TableMeta, table_id)
    if meta is None:
        raise ApiError('资料表不存在', 404)
    node = db.session.get(Node, meta.node_id)
    assert_node_visible(
        user, node, required, missing_message='资料表不存在'
    )
    return meta


def active_fields(table_meta):
    """
    返回未删除字段的定义列表。

    Args:
        table_meta: TableMeta 对象。

    Returns:
        list[dict]: 按排序号排列的字段定义。
    """
    return [
        field.to_dict()
        for field in sorted(table_meta.fields, key=lambda item: item.sort_order)
        if not field.is_deleted
    ]


def next_field_name(table_meta):
    """
    计算下一个字段物理列名，含已软删字段的序号。

    Args:
        table_meta: TableMeta 对象。

    Returns:
        str: 形如 f_4 的新列名。
    """
    numbers = [
        int(field.name.split('_')[1])
        for field in table_meta.fields
        if field.name.startswith('f_')
    ]
    return f'f_{(max(numbers) if numbers else 0) + 1}'


def _apply_type_change(field, new_type):
    """校验类型转换是否无损并执行 ALTER。"""
    if field.field_type == new_type:
        return
    if (field.field_type, new_type) in LOSSY_TRANSITIONS:
        raise ApiError(
            f'“{field.display_name}”从 {field.field_type} 改为 {new_type} 是有损转换，'
            '请新建字段后迁移',
            400,
        )
    if (field.field_type, new_type) not in SAFE_TRANSITIONS:
        raise ApiError(
            f'不支持从 {field.field_type} 转换为 {new_type}',
            400,
        )
    column_type = FIELD_TYPES[new_type].ddl()
    display_name = (field.display_name or field.name).replace("'", "''")
    with _data_engine().begin() as connection:
        connection.execute(text(
            f"ALTER TABLE `{field.table_meta.physical_name}` "
            f"MODIFY COLUMN `{field.name}` {column_type} NULL "
            f"COMMENT '{display_name}'"
        ))
    field.field_type = new_type


def update_table_structure(user, table_id, payload):
    """
    修改表结构：加字段、改字段、软删字段、改显示名。

    Args:
        user: 操作人。
        table_id: table_meta 主键。
        payload: 含 version 与变更列表的字典。

    Returns:
        TableMeta: 更新后的表元数据。
    """
    meta = get_table_meta(table_id, user, 'manage')
    if int(payload.get('version', -1)) != meta.version:
        raise ApiError('表结构已被他人修改，请重新加载', 409)

    if 'display_name' in payload:
        new_name = (payload['display_name'] or '').strip()
        if not new_name:
            raise ApiError('表显示名不能为空')
        node = db.session.get(Node, meta.node_id)
        rename_node(user, node, new_name)
    if 'description' in payload:
        meta.description = (payload['description'] or '').strip() or None

    for field_id in payload.get('delete_field_ids') or []:
        field = db.session.get(TableField, int(field_id))
        if field is None or field.table_meta_id != meta.id or field.is_deleted:
            raise ApiError('待删除字段不存在', 404)
        if field.field_type == 'attachment':
            # 删除附件字段时把附件迁到默认槽位，避免文件失去归属变成孤儿
            from ..models.attachment import Attachment

            Attachment.query.filter_by(
                table_meta_id=meta.id, field_id=field.id
            ).update({'field_id': None}, synchronize_session=False)
        field.is_deleted = True
        field.deleted_at = datetime.now()

    for item in payload.get('change_fields') or []:
        field = db.session.get(TableField, int(item['id']))
        if field is None or field.table_meta_id != meta.id or field.is_deleted:
            raise ApiError('待修改字段不存在', 404)
        if 'display_name' in item:
            new_display = (item['display_name'] or '').strip()
            if not new_display:
                raise ApiError('字段显示名不能为空')
            if new_display != field.display_name:
                field.display_name = new_display
                update_column_comment(_data_engine(), meta.physical_name, {
                    'name': field.name,
                    'display_name': field.display_name,
                    'field_type': field.field_type,
                })
        if 'is_required' in item:
            field.is_required = bool(item['is_required'])
        if 'options' in item and field.field_type == 'select':
            field.options = [
                str(value).strip()
                for value in item['options']
                if str(value).strip()
            ]
        if 'field_type' in item:
            _apply_type_change(field, item['field_type'])

    for item in payload.get('add_fields') or []:
        normalized = _normalize_field_payload(item, len(meta.fields))
        name = next_field_name(meta)
        field = TableField(
            name=name,
            display_name=normalized['display_name'],
            field_type=normalized['field_type'],
            is_required=normalized['is_required'],
            default_value=normalized['default_value'],
            options=normalized['options'],
            sort_order=len(meta.fields) + 1,
        )
        meta.fields.append(field)
        db.session.flush()
        add_physical_column(_data_engine(), meta.physical_name, {
            'name': field.name,
            'display_name': field.display_name,
            'field_type': field.field_type,
        })

    meta.version += 1
    db.session.flush()
    return meta
