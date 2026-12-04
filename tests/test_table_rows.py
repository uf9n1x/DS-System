"""行增删改查、搜索、排序与乐观锁测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_rows import (
    create_row,
    delete_row,
    get_row,
    list_rows,
    register_row_delete_hook,
    update_row,
)
from backend.services.tables import create_table
from tests.helpers import create_node


@pytest.fixture()
def table(app, db_session, make_user):
    """构造一张含文本、整数、小数、日期、布尔、下拉的表。"""
    admin = make_user('fixture_admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '分数', 'field_type': 'decimal'},
        {'display_name': '生日', 'field_type': 'date'},
        {'display_name': '在职', 'field_type': 'bool'},
        {'display_name': '类别', 'field_type': 'select', 'options': ['甲', '乙']},
    ])
    db_session.commit()
    return meta


def _values(**overrides):
    """构造一行合法数据。"""
    values = {
        'f_1': '张三',
        'f_2': '30',
        'f_3': '95.5',
        'f_4': '2020-01-02',
        'f_5': '是',
        'f_6': '甲',
    }
    values.update(overrides)
    return values


def test_create_row_returns_id_and_version(db_session, make_user, table):
    """新增行返回主键、版本号与规范化后的值。"""
    admin = make_user('admin', role='admin')

    row = create_row(table, admin, _values())
    db_session.commit()

    assert row['id'] > 0
    assert row['_version'] == 0
    assert row['f_2'] == 30
    assert row['f_3'] == '95.5000'
    assert row['f_4'] == '2020-01-02'
    assert row['f_5'] is True


def test_create_row_validates_required_and_select(db_session, make_user, table):
    """必填为空或下拉越界时拒绝写入。"""
    admin = make_user('admin', role='admin')

    with pytest.raises(ApiError) as exc:
        create_row(table, admin, _values(f_1='  '))
    assert '必填' in exc.value.message

    with pytest.raises(ApiError) as exc:
        create_row(table, admin, _values(f_6='丙'))
    assert '选项' in exc.value.message


def test_create_row_updates_row_count(db_session, make_user, table):
    """新增与删除行同步维护 row_count。"""
    from backend.models.table_meta import TableMeta

    admin = make_user('admin', role='admin')
    create_row(table, admin, _values())
    create_row(table, admin, _values(f_1='李四'))
    db_session.commit()
    db_session.expire_all()
    table = db_session.get(TableMeta, table.id)
    assert table.row_count == 2

    first = list_rows(table)[0][0]
    delete_row(table, admin, first['id'])
    db_session.commit()
    db_session.expire_all()
    table = db_session.get(TableMeta, table.id)
    assert table.row_count == 1


def test_update_row_bumps_version(db_session, make_user, table):
    """更新成功后版本号加一。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()

    updated = update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    assert updated['f_1'] == '张三丰'
    assert updated['_version'] == 1


def test_update_row_detects_conflict(db_session, make_user, table):
    """版本不一致返回 409 并带冲突详情。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        update_row(table, admin, row['id'], {'f_1': '覆盖'}, row['_version'])

    assert exc.value.status_code == 409
    assert exc.value.detail['conflict']['username'] == 'admin'
    assert exc.value.detail['conflict']['version'] == 1


def test_update_row_force_overwrites(db_session, make_user, table):
    """force=True 时忽略版本并继续加一。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    forced = update_row(
        table, admin, row['id'], {'f_1': '覆盖'}, row['_version'], force=True
    )
    db_session.commit()

    assert forced['f_1'] == '覆盖'
    assert forced['_version'] == 2


def test_list_rows_pagination_and_total(db_session, make_user, table):
    """分页返回当前页数据与总数。"""
    admin = make_user('admin', role='admin')
    for index in range(7):
        create_row(table, admin, _values(f_1=f'人员{index}'))
    db_session.commit()

    items, total = list_rows(table, page=2, page_size=3)

    assert total == 7
    assert len(items) == 3


def test_list_rows_search_text_and_select(db_session, make_user, table):
    """关键词在文本与下拉字段内做 LIKE 匹配。"""
    admin = make_user('admin', role='admin')
    create_row(table, admin, _values(f_1='张三'))
    create_row(table, admin, _values(f_1='李四', f_6='乙'))
    db_session.commit()

    items, total = list_rows(table, filters={'f_1': '张'})
    assert total == 1
    assert items[0]['f_1'] == '张三'

    items, total = list_rows(table, filters={'f_6': '乙'})
    assert total == 1
    assert items[0]['f_1'] == '李四'


def test_list_rows_rejects_unknown_sort_field(db_session, make_user, table):
    """排序字段必须来自白名单。"""
    with pytest.raises(ApiError) as exc:
        list_rows(table, sort_by='id; DROP TABLE x')
    assert '不合法' in exc.value.message


def test_delete_row_removes_physical_row(db_session, make_user, table):
    """删除行后物理记录不存在。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()

    delete_row(table, admin, row['id'])
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        get_row(table, row['id'])
    assert exc.value.status_code == 404
    assert exc.value.message == '记录不存在'


def test_delete_row_runs_registered_hooks(db_session, make_user, table):
    """删除行时触发附件清理钩子。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    seen = []

    def hook(meta, row_id):
        """记录被清理的行。"""
        seen.append((meta.id, row_id))

    register_row_delete_hook(hook)
    delete_row(table, admin, row['id'])
    db_session.commit()

    assert seen == [(table.id, row['id'])]


def test_recount_rows_repairs_denormalized_count(db_session, make_user, table):
    """recount_rows 修正不一致的 row_count。"""
    from backend.services.table_rows import recount_rows

    admin = make_user('admin', role='admin')
    create_row(table, admin, _values())
    db_session.commit()
    table.row_count = 99
    db_session.flush()

    assert recount_rows(table) == 1
    assert table.row_count == 1


def test_int_zero_and_one_stay_integer_in_rows(db_session, make_user, table):
    """整数列 0 与 1 必须保持整数，不能被猜成布尔。"""
    admin = make_user('admin', role='admin')
    for value in (0, 1, 2):
        create_row(table, admin, _values(f_2=str(value)))
    db_session.commit()

    rows, _ = list_rows(table, page_size=10)
    values = [row['f_2'] for row in rows]

    assert values == [0, 1, 2]
    assert all(type(value) is int for value in values)


def test_bool_field_still_serializes_boolean(db_session, make_user, table):
    """删除 int→bool 猜测后，bool 字段仍必须返回布尔。"""
    admin = make_user('admin', role='admin')
    create_row(table, admin, _values(f_5=True))
    db_session.commit()

    rows, _ = list_rows(table, page_size=10)

    assert rows[0]['f_5'] is True


def test_rows_invalid_page_returns_400(client, login, make_user, table):
    """非法 page 返回 400 中文错误，而不是 500。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get(
        f'/api/tables/{table.id}/rows?page=abc', headers=headers
    )

    assert response.status_code == 400
    assert 'page' in response.get_json()['error']
