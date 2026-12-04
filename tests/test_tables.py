"""建表、字段命名、结构演进测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.node import Node
from backend.models.table_meta import TableField, TableMeta
from backend.services.tables import (
    active_fields,
    create_table,
    get_table_meta,
    next_field_name,
    update_table_structure,
)
from tests.helpers import create_node, grant


def _fields():
    """返回字段设计器的典型输入。"""
    return [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '备注', 'field_type': 'textarea'},
        {'display_name': '年龄', 'field_type': 'int'},
    ]


def test_create_table_creates_node_meta_and_physical_table(
    app, db_session, make_user
):
    """建表同时产生 table 节点、元数据、字段与物理表。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '基础信息', _fields())

    assert meta.physical_name.startswith('t_')
    node = db_session.get(Node, meta.node_id)
    assert node.node_type == 'table'
    assert node.name == '人员表'
    assert [field.name for field in meta.fields] == ['f_1', 'f_2', 'f_3']

    engine = db.engines['data']
    from sqlalchemy import inspect

    assert meta.physical_name in inspect(engine).get_table_names()


def test_create_table_requires_manage_on_parent(db_session, make_user):
    """父分类没有 manage 权限时拒绝建表。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    grant(db_session, parent, user.id, 'edit')

    with pytest.raises(ApiError) as exc:
        create_table(user, parent.id, '人员表', '', _fields())

    assert exc.value.status_code == 403
    assert '权限' in exc.value.message


def test_create_table_rejects_empty_and_attachment_only(db_session, make_user):
    """至少需要一个非附件字段。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')

    with pytest.raises(ApiError) as empty_exc:
        create_table(admin, parent.id, '空表', '', [])
    assert '至少需要一个字段' in empty_exc.value.message
    with pytest.raises(ApiError) as attachment_exc:
        create_table(admin, parent.id, '附件表', '', [
            {'display_name': '附件', 'field_type': 'attachment'},
        ])
    assert '非附件字段' in attachment_exc.value.message


def test_create_table_rolls_back_on_physical_failure(
    app, db_session, make_user, monkeypatch
):
    """物理表创建失败时元数据不得残留。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')

    def boom(*args, **kwargs):
        """模拟物理建表失败。"""
        raise RuntimeError('ddl failed')

    monkeypatch.setattr('backend.services.tables.create_physical_table', boom)
    with pytest.raises(RuntimeError):
        create_table(admin, parent.id, '人员表', '', _fields())

    db_session.expire_all()
    assert TableMeta.query.count() == 0
    assert Node.query.filter_by(node_type='table').count() == 0


def test_next_field_name_never_reuses_deleted_number(app, db_session, make_user):
    """新增字段的物理列名不复用已删除序号。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    assert next_field_name(meta) == 'f_4'
    meta.fields[0].is_deleted = True
    db_session.flush()
    db_session.expire(meta, ['fields'])
    assert next_field_name(meta) == 'f_4'


def test_add_field_extends_physical_table(app, db_session, make_user):
    """加字段后元数据与物理列同时增加。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())
    original_version = meta.version

    updated = update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '部门', 'field_type': 'select',
                        'options': ['甲部', '乙部']}],
    })
    db_session.expire_all()

    fields = active_fields(db_session.get(TableMeta, meta.id))
    assert fields[-1]['name'] == 'f_4'
    assert fields[-1]['field_type'] == 'select'
    assert updated.version == original_version + 1


def test_structure_update_rejects_stale_version(db_session, make_user):
    """结构版本不一致返回 409。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    with pytest.raises(ApiError) as exc:
        update_table_structure(admin, meta.id, {
            'version': meta.version + 5,
            'add_fields': [{'display_name': '部门', 'field_type': 'text'}],
        })

    assert exc.value.status_code == 409
    assert '重新加载' in exc.value.message


def test_soft_delete_field_hides_but_keeps_column(app, db_session, make_user):
    """软删字段只隐藏界面，物理列保留。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())
    field = meta.fields[0]

    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'delete_field_ids': [field.id],
    })
    db_session.expire_all()

    names = [item['name'] for item in active_fields(db_session.get(TableMeta, meta.id))]
    assert 'f_1' not in names
    engine = db.engines['data']
    from sqlalchemy import text

    with engine.connect() as connection:
        columns = {
            row[0] for row in connection.execute(
                text(f'SHOW COLUMNS FROM `{meta.physical_name}`')
            )
        }
    assert 'f_1' in columns


def test_lossy_type_change_is_rejected(db_session, make_user):
    """小数改整数属于有损转换，必须拒绝。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '分数', 'field_type': 'decimal'},
    ])

    with pytest.raises(ApiError) as exc:
        update_table_structure(admin, meta.id, {
            'version': meta.version,
            'change_fields': [{
                'id': meta.fields[0].id,
                'field_type': 'int',
            }],
        })

    assert exc.value.status_code == 400
    assert '有损' in exc.value.message


def test_safe_type_change_is_applied(app, db_session, make_user):
    """整数改小数属于无损转换，可以执行。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '数量', 'field_type': 'int'},
    ])

    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'change_fields': [{
            'id': meta.fields[0].id,
            'field_type': 'decimal',
        }],
    })
    db_session.expire_all()

    field = db_session.get(TableField, meta.fields[0].id)
    assert field.field_type == 'decimal'


def test_get_table_meta_enforces_permission(db_session, make_user):
    """无权限用户读取表元数据返回 403，保密表返回 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    with pytest.raises(ApiError) as exc:
        get_table_meta(meta.id, user, 'view')
    assert exc.value.status_code == 403
    assert '权限' in exc.value.message

    node = db_session.get(Node, meta.node_id)
    node.is_confidential = True
    db_session.flush()
    with pytest.raises(ApiError) as exc:
        get_table_meta(meta.id, user, 'view')
    assert exc.value.status_code == 404
