"""物理表 DDL：建表、加列、删表。"""

from sqlalchemy import text

from ..errors import ApiError
from ..utils.identifiers import validate_column_name, validate_physical_name
from .field_types import get_field_type

SYSTEM_COLUMNS_SQL = """
  `id` BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '行主键',
  `_version` INT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
  `_created_by` BIGINT NULL COMMENT '创建人用户 ID',
  `_created_at` DATETIME NULL COMMENT '创建时间',
  `_updated_by` BIGINT NULL COMMENT '最后修改人用户 ID',
  `_updated_at` DATETIME NULL COMMENT '最后修改时间'
"""


def physical_type_for(field_type):
    """
    返回字段类型对应的 MySQL 列类型。

    Args:
        field_type: 字段类型标识。

    Returns:
        str: MySQL 类型。
    """
    definition = get_field_type(field_type)
    if definition.ddl() is None:
        raise ApiError('附件字段不创建物理列')
    return definition.ddl()


def _column_sql(field):
    """生成单个业务列的 DDL 片段。"""
    name = validate_column_name(field['name'])
    column_type = physical_type_for(field['field_type'])
    display_name = (field.get('display_name') or name).replace("'", "''")
    return f"`{name}` {column_type} NULL COMMENT '{display_name}'"


def create_physical_table(engine, physical_name, fields):
    """
    创建资料表物理表。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        fields: 字段定义列表。
    """
    validate_physical_name(physical_name)
    columns = [
        _column_sql(field)
        for field in fields
        if field['field_type'] != 'attachment'
    ]
    body = ',\n'.join(columns + [SYSTEM_COLUMNS_SQL])
    sql = (
        f"CREATE TABLE IF NOT EXISTS `{physical_name}` (\n"
        f"{body}\n"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci"
        " COMMENT='资料表数据'"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def add_physical_column(engine, physical_name, field):
    """
    给物理表追加一列。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        field: 字段定义。
    """
    validate_physical_name(physical_name)
    if field['field_type'] == 'attachment':
        return
    sql = (
        f"ALTER TABLE `{physical_name}` "
        f"ADD COLUMN {_column_sql(field)}"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def update_column_comment(engine, physical_name, field):
    """
    同步物理列的 COMMENT 与字段显示名。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        field: 字段定义，需含 name、field_type、display_name。
    """
    validate_physical_name(physical_name)
    if field['field_type'] == 'attachment':
        return
    column_type = physical_type_for(field['field_type'])
    display_name = (field.get('display_name') or field['name']).replace("'", "''")
    sql = (
        f"ALTER TABLE `{physical_name}` "
        f"MODIFY COLUMN `{field['name']}` {column_type} NULL "
        f"COMMENT '{display_name}'"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def drop_physical_table(engine, physical_name):
    """
    删除物理表，表不存在时不报错。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
    """
    validate_physical_name(physical_name)
    with engine.begin() as connection:
        connection.execute(text(f"DROP TABLE IF EXISTS `{physical_name}`"))


def physical_table_exists(engine, physical_name):
    """
    判断物理表是否存在。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。

    Returns:
        bool: 是否存在。
    """
    validate_physical_name(physical_name)
    from sqlalchemy import inspect

    return physical_name in inspect(engine).get_table_names()
