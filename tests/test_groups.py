"""用户组 CRUD、成员增删与唯一性测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.user_group import UserGroup, UserGroupMember
from backend.services.groups import (
    add_members,
    create_group,
    delete_group,
    list_groups,
    remove_member,
    update_group,
)


def test_create_group_and_list(db_session):
    """创建组后可在列表中看到成员数。"""
    group = create_group('研判组', '负责研判')
    db_session.commit()

    items = list_groups()

    assert items[0]['name'] == '研判组'
    assert items[0]['member_count'] == 0


def test_group_name_is_unique(db_session):
    """组名全库唯一。"""
    create_group('研判组')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        create_group('研判组')
    assert exc.value.status_code == 409
    assert '已存在' in exc.value.message


def test_add_and_remove_members(db_session, make_user):
    """批量加成员，重复加不报错，移除后成员数下降。"""
    group = create_group('研判组')
    first = make_user('alice')
    second = make_user('bob')
    db_session.flush()

    assert add_members(group, [first.id, second.id, first.id]) == 2
    assert add_members(group, [first.id]) == 0
    db_session.commit()
    assert UserGroupMember.query.filter_by(group_id=group.id).count() == 2

    remove_member(group, first.id)
    db_session.commit()
    assert UserGroupMember.query.filter_by(group_id=group.id).count() == 1


def test_add_members_rejects_unknown_user(db_session):
    """不存在的用户不能加入组。"""
    group = create_group('研判组')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        add_members(group, [999999])
    assert exc.value.status_code == 404
    assert '用户不存在' in exc.value.message


def test_update_and_delete_group(db_session):
    """改名去重，删除组级联清理成员。"""
    first = create_group('甲组')
    second = create_group('乙组')
    db_session.flush()

    with pytest.raises(ApiError):
        update_group(first, name='乙组')

    update_group(first, name='丙组', description='新说明')
    assert first.name == '丙组'

    group_id = second.id
    delete_group(second)
    db_session.commit()
    assert db_session.get(UserGroup, group_id) is None


def test_groups_api_requires_admin(client, login, make_user):
    """普通用户访问组管理返回 403。"""
    user = make_user('bob')
    headers = login(user)

    response = client.get('/api/admin/groups', headers=headers)
    assert response.status_code == 403
    assert '管理员' in response.get_json()['error']


def test_groups_api_crud(client, login, make_user):
    """管理员完成建组、加成员、改成员、删除。"""
    admin = make_user('admin', role='admin')
    member = make_user('alice')
    headers = login(admin)

    created = client.post('/api/admin/groups', json={
        'name': '研判组', 'description': '负责研判',
    }, headers=headers)
    assert created.status_code == 201
    group_id = created.get_json()['group']['id']

    updated = client.put(f'/api/admin/groups/{group_id}', json={
        'name': '研判一组',
        'member_ids': [member.id],
    }, headers=headers)
    assert updated.status_code == 200
    assert updated.get_json()['group']['member_count'] == 1

    removed = client.put(f'/api/admin/groups/{group_id}', json={
        'member_ids': [],
    }, headers=headers)
    assert removed.get_json()['group']['member_count'] == 0

    assert client.delete(
        f'/api/admin/groups/{group_id}', headers=headers
    ).status_code == 200
