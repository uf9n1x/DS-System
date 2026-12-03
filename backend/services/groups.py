"""用户组：CRUD 与成员管理。"""

from ..errors import ApiError
from ..extensions import db
from ..models.user import User
from ..models.user_group import UserGroup, UserGroupMember


def _normalize_name(name):
    """校验并返回组名。"""
    value = (name or '').strip()
    if not value:
        raise ApiError('组名不能为空')
    if len(value) > 50:
        raise ApiError('组名不能超过 50 个字符')
    return value


def list_groups():
    """
    列出全部用户组与成员数。

    Returns:
        list[dict]: 组信息列表。
    """
    groups = UserGroup.query.order_by(UserGroup.id.asc()).all()
    members = UserGroupMember.query.all()
    grouped = {}
    for row in members:
        grouped.setdefault(row.group_id, []).append(row.user_id)

    result = []
    for group in groups:
        member_ids = grouped.get(group.id, [])
        result.append({
            'id': group.id,
            'name': group.name,
            'description': group.description,
            'member_count': len(member_ids),
            'member_ids': member_ids,
        })
    return result


def create_group(name, description=''):
    """
    创建用户组。

    Args:
        name: 组名，全库唯一。
        description: 说明。

    Returns:
        UserGroup: 新建的组。
    """
    name = _normalize_name(name)
    if UserGroup.query.filter_by(name=name).first():
        raise ApiError('组名已存在', 409)
    group = UserGroup(
        name=name,
        description=(description or '').strip() or None,
    )
    db.session.add(group)
    db.session.flush()
    return group


def update_group(group, name=None, description=None):
    """
    更新组名或说明。

    Args:
        group: UserGroup 对象。
        name: 新组名。
        description: 新说明。

    Returns:
        UserGroup: 更新后的组。
    """
    if name is not None:
        name = _normalize_name(name)
        conflict = UserGroup.query.filter(
            UserGroup.name == name, UserGroup.id != group.id
        ).first()
        if conflict:
            raise ApiError('组名已存在', 409)
        group.name = name
    if description is not None:
        group.description = (description or '').strip() or None
    db.session.flush()
    return group


def delete_group(group):
    """
    删除组并级联清理成员关系。

    Args:
        group: UserGroup 对象。
    """
    UserGroupMember.query.filter_by(group_id=group.id).delete(
        synchronize_session=False
    )
    db.session.delete(group)
    db.session.flush()


def add_members(group, user_ids):
    """
    批量加入成员，已存在则跳过。

    Args:
        group: UserGroup 对象。
        user_ids: 用户主键列表。

    Returns:
        int: 实际新增的成员数。
    """
    ids = [int(value) for value in user_ids or []]
    existing_users = {
        user.id for user in User.query.filter(User.id.in_(ids)).all()
    } if ids else set()
    missing = [value for value in ids if value not in existing_users]
    if missing:
        raise ApiError(f'用户不存在：{missing[0]}', 404)

    existing = {
        row.user_id
        for row in UserGroupMember.query.filter_by(group_id=group.id).all()
    }
    added = 0
    for user_id in ids:
        if user_id in existing:
            continue
        db.session.add(UserGroupMember(group_id=group.id, user_id=user_id))
        existing.add(user_id)
        added += 1
    db.session.flush()
    return added


def remove_member(group, user_id):
    """
    从组中移除成员。

    Args:
        group: UserGroup 对象。
        user_id: 用户主键。
    """
    row = UserGroupMember.query.filter_by(
        group_id=group.id, user_id=int(user_id)
    ).first()
    if row is None:
        raise ApiError('成员不存在', 404)
    db.session.delete(row)
    db.session.flush()


def replace_members(group, user_ids):
    """
    用给定列表替换全部成员。

    Args:
        group: UserGroup 对象。
        user_ids: 目标成员列表。

    Returns:
        int: 当前成员数。
    """
    ids = list({int(value) for value in user_ids or []})
    UserGroupMember.query.filter_by(group_id=group.id).delete(
        synchronize_session=False
    )
    add_members(group, ids)
    return len(ids)
