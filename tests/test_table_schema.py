"""物理表建表、加列、删表测试。"""

import pytest
from sqlalchemy import text

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_schema import (
    add_physical_column,
    create_physical_table,
    drop_physical_table,
    physical_type_for,
)
from backend.utils.identifiers import (
    generate_physical_name,
    validate_column_name,
    validate_physical_name,
)


def _fields():
    """返回一组覆盖主要类型的字段定义。"""
    return [
        {'name': 'f_1', 'display_name': '姓名', 'field_type': 'text'},
        {'name': 'f_2', 'display_name': '备注', 'field_type': 'textarea'},
        {'name': 'f_3', 'display_name': '年龄', 'field_type': 'int'},
        {'name': 'f_4', 'display_name': '分数', 'field_type': 'decimal'},
        {'name': 'f_5', 'display_name': '生日', 'field_type': 'date'},
        {'name': 'f_6', 'display_name': '登记时间', 'field_type': 'datetime'},
        {'name': 'f_7', 'display_name': '是否有效', 'field_type': 'bool'},
        {'name': 'f_8', 'display_name': '类别', 'field_type': 'select'},
        {'name': 'f_9', 'display_name': '附件', 'field_type': 'attachment'},
    ]


def test_generate_physical_name_format():
    """物理表名固定为 t_ + 8 位小写十六进制。"""
    name = generate_physical_name()
    assert validate_physical_name(name) == name
    assert len(name) == 10


def test_reject_invalid_identifiers():
    """非法表名与列名必须拒绝，防止 SQL 注入。"""
    with pytest.raises(ApiError):
        validate_physical_name('t_zzzzzzzz')
    with pytest.raises(ApiError):
        validate_physical_name('users; DROP TABLE users')
    with pytest.raises(ApiError):
        validate_column_name('f_1; DROP TABLE x')
    assert validate_column_name('f_12') == 'f_12'


def test_physical_type_mapping():
    """字段类型到 MySQL 类型的映射与规格一致。"""
    assert physical_type_for('text') == 'VARCHAR(255)'
    assert physical_type_for('int') == 'BIGINT'
    with pytest.raises(ApiError):
        physical_type_for('attachment')


def test_create_physical_table_with_system_columns(app, db_session):
    """建表后包含系统列，且附件字段不建物理列。"""
    engine = db.engines['data']
    name = generate_physical_name()
    create_physical_table(engine, name, _fields())

    with engine.connect() as connection:
        columns = {
            row[0]
            for row in connection.execute(text(f'SHOW COLUMNS FROM `{name}`'))
        }
    assert {'id', '_version', '_created_by', '_created_at',
            '_updated_by', '_updated_at'} <= columns
    assert 'f_1' in columns
    assert 'f_9' not in columns
    drop_physical_table(engine, name)


def test_add_column_keeps_existing_data(app, db_session):
    """加列后旧数据保留，新列为 NULL。"""
    engine = db.engines['data']
    name = generate_physical_name()
    create_physical_table(engine, name, _fields()[:1])
    with engine.begin() as connection:
        connection.execute(text(
            f'INSERT INTO `{name}` (`f_1`, `_version`) VALUES (:v, 0)'
        ), {'v': '张三'})

    add_physical_column(engine, name, {
        'name': 'f_10', 'display_name': '新列', 'field_type': 'int',
    })
    with engine.connect() as connection:
        row = connection.execute(text(
            f'SELECT `f_1`, `f_10` FROM `{name}`'
        )).one()
    assert row[0] == '张三'
    assert row[1] is None
    drop_physical_table(engine, name)


def test_drop_physical_table_is_idempotent(app, db_session):
    """删除不存在的物理表不报错。"""
    engine = db.engines['data']
    name = generate_physical_name()
    drop_physical_table(engine, name)
    drop_physical_table(engine, name)
    assert name not in __import__('sqlalchemy').inspect(engine).get_table_names()


def test_create_physical_table_writes_chinese_comments(app, db_session):
    """建表时写入表级与字段级中文备注。"""
    engine = db.engines['data']
    name = generate_physical_name()
    create_physical_table(engine, name, _fields())

    with engine.connect() as connection:
        table_comment = connection.execute(text(
            "SELECT table_comment FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = :name"
        ), {'name': name}).scalar_one()
        comments = dict(connection.execute(text(
            "SELECT column_name, column_comment FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :name"
        ), {'name': name}).all())

    assert table_comment == '资料表数据'
    assert comments['f_1'] == '姓名'
    assert comments['f_3'] == '年龄'
    assert comments['_version'] == '乐观锁版本号'
    drop_physical_table(engine, name)


def test_update_column_comment_follows_display_name(app, db_session):
    """改字段显示名后，物理列 COMMENT 同步更新。"""
    from backend.services.table_schema import update_column_comment

    engine = db.engines['data']
    name = generate_physical_name()
    create_physical_table(engine, name, _fields()[:1])

    update_column_comment(engine, name, {
        'name': 'f_1', 'display_name': '姓名（新）', 'field_type': 'text',
    })

    with engine.connect() as connection:
        comment = connection.execute(text(
            "SELECT column_comment FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :name "
            "AND column_name = 'f_1'"
        ), {'name': name}).scalar_one()

    assert comment == '姓名（新）'
    drop_physical_table(engine, name)
