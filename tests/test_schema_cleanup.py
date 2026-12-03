"""测试库建表后不能出现一期旧表。"""

from sqlalchemy import inspect

from backend.extensions import db


LEGACY_TABLES = {'files', 'table_access', 'table_metadata'}


def test_create_all_does_not_create_legacy_tables(app):
    """模型导出清理后，create_all 不应再建旧表。"""
    with app.app_context():
        existing = set(inspect(db.engine).get_table_names())
    assert not (existing & LEGACY_TABLES)


def test_cleanup_script_only_targets_known_tables():
    """清理脚本的目标表必须写死，不能接受任意表名。"""
    from backend.scripts.cleanup_legacy import LEGACY_TABLES as targets

    assert targets == {'files', 'table_access', 'table_metadata'}
