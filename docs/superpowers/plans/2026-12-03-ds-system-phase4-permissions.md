# DS-System 知识库 第四阶段实施计划：用户组、访问申请与通知

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 补齐权限协作闭环：用户组管理、访问申请与审批、授权变更通知、站内通知中心，以及“我可见的受限节点”与继承关系解释数据。

**Architecture:** 用户组只做授权主体，不承载角色；访问申请走 `access_requests` 状态机；通知由服务层统一写入 `notifications`，审批与授权动作在同一事务内产生通知。受限节点列表单独查询，避免与主树混淆。

**Tech Stack:** Python 3.11、Flask 3.0、SQLAlchemy 2.1、pytest 8.3.4。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** 第一至第三阶段计划

## Global Constraints

- 权限判断只走 `backend/services/acl.py`，路由内不重复实现继承逻辑。
- 用户组不支持嵌套；组名全库唯一；组不承载管理角色。
- 授权只能授出自己拥有的权限；`edit` 用户不能授权；`manage` 可授 `view/edit/manage`。
- 访问申请：非保密无权限节点可申请；保密节点对无权限用户按不存在处理（404），不提供申请入口。
- 申请理由必填；批准自动授予 `view`；审批人是该节点 `manage` 权限者或 `admin`。
- 通知只在站内：申请待审、审批结果、被授予新权限三类。
- 所有审批与授权动作必须写审计。
- 所有新增 Python 函数必须有中文 docstring。
- 每个任务结束运行对应 pytest；通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。

---

## 文件结构（第四阶段）

```text
backend/
├── models/
│   ├── access_request.py       # access_requests
│   └── notification.py         # notifications
├── services/
│   ├── groups.py               # 用户组 CRUD 与成员
│   ├── access_requests.py      # 申请与审批状态机
│   ├── notifications.py        # 通知写入与读取
│   └── acl_view.py             # 授权面板与继承解释
├── routes/
│   ├── admin_groups.py         # /api/admin/groups
│   ├── access_requests.py      # 申请与审批接口
│   └── notifications.py        # /api/notifications
└── scripts/
    └── migrate_phase4.py       # 建第四阶段表

tests/
├── test_groups.py
├── test_access_requests.py
├── test_notifications.py
├── test_acl_view.py
└── test_phase4_api.py
```

---

### Task 1: 用户组服务与管理接口

**Files:**
- Create: `backend/services/groups.py`
- Create: `backend/routes/admin_groups.py`
- Create: `tests/test_groups.py`
- Modify: `backend/app.py`（注册 `admin_groups` 蓝图）

**Interfaces:**
- Produces: `list_groups() -> list[dict]`
- Produces: `create_group(name, description='') -> UserGroup`
- Produces: `update_group(group, name=None, description=None) -> UserGroup`
- Produces: `delete_group(group) -> None`
- Produces: `add_members(group, user_ids) -> int`、`remove_member(group, user_id) -> None`
- Produces: `GET/POST /api/admin/groups`、`PUT/DELETE /api/admin/groups/<id>`、`PUT /api/admin/groups/<id>/members`

- [ ] **Step 1: 写失败的组服务测试**

`tests/test_groups.py`：

```python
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

    assert client.get('/api/admin/groups', headers=headers).status_code == 403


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
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_groups.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.groups'`。

- [ ] **Step 3: 实现组服务**

`backend/services/groups.py`：

```python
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
    result = []
    for group in groups:
        member_ids = [
            row.user_id
            for row in UserGroupMember.query.filter_by(group_id=group.id).all()
        ]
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
    ids = [int(value) for value in user_ids or []]
    UserGroupMember.query.filter_by(group_id=group.id).delete(
        synchronize_session=False
    )
    add_members(group, ids)
    return len(set(ids))
```

- [ ] **Step 4: 实现组管理接口**

`backend/routes/admin_groups.py`：

```python
"""管理员用户组接口。"""

from flask import Blueprint, jsonify, request

from ..errors import ApiError
from ..extensions import db
from ..models.user_group import UserGroup
from ..services.audit import record_audit
from ..services.groups import (
    create_group,
    delete_group,
    list_groups,
    replace_members,
    update_group,
)
from ..utils.auth import get_current_user

bp = Blueprint('admin_groups', __name__, url_prefix='/api/admin/groups')


def _require_admin():
    """返回当前管理员，非管理员抛 403。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以管理用户组', 403)
    return user


def _group_payload(group):
    """序列化单个组。"""
    item = next(
        (row for row in list_groups() if row['id'] == group.id), None
    )
    return item or {'id': group.id, 'name': group.name, 'member_count': 0}


@bp.route('', methods=['GET'], strict_slashes=False)
def get_groups():
    """列出全部用户组。"""
    _require_admin()
    return jsonify({'groups': list_groups()}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
def post_group():
    """创建用户组。"""
    admin = _require_admin()
    data = request.get_json(silent=True) or {}
    group = create_group(data.get('name'), data.get('description', ''))
    record_audit(
        'group.create',
        target_type='group',
        target_id=group.id,
        target_name=group.name,
        user=admin,
    )
    db.session.commit()
    return jsonify({'group': _group_payload(group)}), 201


@bp.route('/<int:group_id>', methods=['PUT'], strict_slashes=False)
def put_group(group_id):
    """更新组名、说明或成员。"""
    admin = _require_admin()
    group = db.session.get(UserGroup, group_id)
    if group is None:
        raise ApiError('用户组不存在', 404)
    data = request.get_json(silent=True) or {}
    update_group(group, data.get('name'), data.get('description'))
    if 'member_ids' in data:
        replace_members(group, data.get('member_ids') or [])
    record_audit(
        'group.update',
        target_type='group',
        target_id=group.id,
        target_name=group.name,
        detail={'fields': sorted(data.keys())},
        user=admin,
    )
    db.session.commit()
    return jsonify({'group': _group_payload(group)}), 200


@bp.route('/<int:group_id>', methods=['DELETE'], strict_slashes=False)
def remove_group(group_id):
    """删除用户组。"""
    admin = _require_admin()
    group = db.session.get(UserGroup, group_id)
    if group is None:
        raise ApiError('用户组不存在', 404)
    name = group.name
    delete_group(group)
    record_audit(
        'group.delete',
        target_type='group',
        target_id=group_id,
        target_name=name,
        user=admin,
    )
    db.session.commit()
    return jsonify({'message': '用户组已删除'}), 200
```

在 `backend/app.py` 注册：

```python
from .routes.admin_groups import bp as admin_groups_bp

app.register_blueprint(admin_groups_bp)
```

- [ ] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_groups.py -v
```

预期：7 passed。

- [ ] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 2: 访问申请与审批

**Files:**
- Create: `backend/models/access_request.py`
- Create: `backend/services/access_requests.py`
- Create: `backend/routes/access_requests.py`
- Create: `tests/test_access_requests.py`
- Modify: `backend/models/__init__.py`
- Modify: `backend/app.py`（注册 `access_requests` 蓝图）

**Interfaces:**
- Produces: `AccessRequest`
- Produces: `submit_request(user, node_id, reason) -> AccessRequest`
- Produces: `list_pending(user, page=1, page_size=20) -> tuple[list[AccessRequest], int]`
- Produces: `review_request(user, request_id, approve, comment='') -> AccessRequest`
- Produces: `list_my_requests(user) -> list[AccessRequest]`
- Produces: `POST /api/nodes/<id>/access-requests`、`GET /api/admin/access-requests`、`POST /api/admin/access-requests/<id>/review`

- [ ] **Step 1: 写失败的申请测试**

`tests/test_access_requests.py`：

```python
"""访问申请提交、审批、自动授权与保密节点拒绝测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.acl import NodeAcl
from backend.services.access_requests import (
    list_my_requests,
    list_pending,
    review_request,
    submit_request,
)
from backend.services.acl import effective_permission
from tests.helpers import create_node, grant


def test_submit_request_creates_pending(db_session, make_user):
    """提交申请落库为 pending，并记录理由。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')

    request = submit_request(user, node.id, '需要查看项目资料')
    db_session.commit()

    assert request.status == 'pending'
    assert request.reason == '需要查看项目资料'
    assert request.user_id == user.id


def test_submit_requires_reason(db_session, make_user):
    """理由为空拒绝提交。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '   ')
    assert exc.value.status_code == 400


def test_submit_rejects_when_already_has_permission(db_session, make_user):
    """已有 view 权限时不需要申请。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    grant(db_session, node, user.id, 'view')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '想看看')
    assert exc.value.status_code == 409


def test_submit_hides_confidential_node(db_session, make_user):
    """保密节点对无权限用户按不存在处理。"""
    user = make_user('bob')
    node = create_node(db_session, '密档', is_confidential=True)

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '想看')
    assert exc.value.status_code == 404


def test_submit_deduplicates_pending(db_session, make_user):
    """同一用户对同一节点只能有一条待审申请。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    submit_request(user, node.id, '第一次')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        submit_request(user, node.id, '第二次')
    assert exc.value.status_code == 409


def test_pending_list_scoped_to_manager(db_session, make_user):
    """待审列表只给节点 manage 或管理员。"""
    admin = make_user('admin', role='admin')
    manager = make_user('manager')
    outsider = make_user('outsider')
    node = create_node(db_session, '项目')
    grant(db_session, node, manager.id, 'manage')
    applicant = make_user('applicant')
    submit_request(applicant, node.id, '申请')
    db_session.commit()

    items, total = list_pending(manager)
    assert total == 1
    assert items[0].node_id == node.id

    _, admin_total = list_pending(admin)
    assert admin_total == 1

    with pytest.raises(ApiError) as exc:
        list_pending(outsider)
    assert exc.value.status_code == 403


def test_approve_grants_view_and_marks_reviewed(db_session, make_user):
    """批准后自动授予 view，状态变 approved。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    reviewed = review_request(admin, request.id, True, '同意')
    db_session.commit()

    assert reviewed.status == 'approved'
    assert reviewed.reviewed_by == admin.id
    assert effective_permission(user, node) == 'view'
    acl = NodeAcl.query.filter_by(
        node_id=node.id, principal_type='user', principal_id=user.id
    ).one()
    assert acl.permission == 'view'


def test_reject_does_not_grant(db_session, make_user):
    """驳回不产生授权。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    reviewed = review_request(admin, request.id, False, '理由不足')

    assert reviewed.status == 'rejected'
    assert effective_permission(user, node) is None


def test_review_twice_is_rejected(db_session, make_user):
    """已审申请不能重复审批。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()
    review_request(admin, request.id, True)
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        review_request(admin, request.id, False)
    assert exc.value.status_code == 409


def test_manager_can_review_own_subtree(db_session, make_user):
    """子树 manage 者可以审批该子树申请。"""
    admin = make_user('admin', role='admin')
    manager = make_user('manager')
    parent = create_node(db_session, '项目')
    child = create_node(db_session, '子项目', parent=parent)
    grant(db_session, parent, manager.id, 'manage')
    applicant = make_user('applicant')
    request = submit_request(applicant, child.id, '申请')
    db_session.commit()

    reviewed = review_request(manager, request.id, True)

    assert reviewed.status == 'approved'


def test_my_requests_returns_own_only(db_session, make_user):
    """我的申请只返回本人提交的记录。"""
    first = make_user('alice')
    second = make_user('bob')
    node = create_node(db_session, '项目')
    submit_request(first, node.id, 'A')
    submit_request(second, node.id, 'B')
    db_session.commit()

    items = list_my_requests(first)

    assert len(items) == 1
    assert items[0].user_id == first.id
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_access_requests.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.models.access_request'`。

- [ ] **Step 3: 实现模型**

`backend/models/access_request.py`：

```python
"""访问申请表模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
)

from ..extensions import db


class AccessRequest(db.Model):
    """用户对某个节点的访问申请。"""

    __tablename__ = 'access_requests'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='申请主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='申请访问的节点 ID',
    )
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='申请人用户 ID',
    )
    reason = Column(Text, nullable=False, comment='申请理由')
    status = Column(
        Enum('pending', 'approved', 'rejected', name='request_status'),
        nullable=False,
        default='pending',
        comment='审批状态：pending 待审 / approved 通过 / rejected 驳回',
    )
    reviewed_by = Column(BigInteger, nullable=True, comment='审批人用户 ID')
    reviewed_at = Column(DateTime, nullable=True, comment='审批时间')
    review_comment = Column(String(255), nullable=True, comment='审批意见')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='提交时间')

    __table_args__ = (
        Index('ix_access_requests_status', 'status', 'created_at'),
        {'comment': '访问申请表'},
    )

    def to_dict(self):
        """返回申请接口结构。"""
        return {
            'id': self.id,
            'node_id': self.node_id,
            'user_id': self.user_id,
            'reason': self.reason,
            'status': self.status,
            'reviewed_by': self.reviewed_by,
            'reviewed_at': (
                self.reviewed_at.isoformat() if self.reviewed_at else None
            ),
            'review_comment': self.review_comment,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
```

`backend/models/__init__.py` 追加：

```python
from .access_request import AccessRequest

__all__ += ['AccessRequest']
```

- [ ] **Step 4: 实现申请服务**

`backend/services/access_requests.py`：

```python
"""访问申请：提交、待审列表与审批。"""

from datetime import datetime

from ..errors import ApiError
from ..extensions import db
from ..models.access_request import AccessRequest
from ..models.acl import NodeAcl
from ..models.node import Node
from .acl import (
    effective_permission,
    effective_permission_map,
    is_hidden_by_confidential,
    permission_at_least,
)


def submit_request(user, node_id, reason):
    """
    提交访问申请。

    Args:
        user: 申请人。
        node_id: 目标节点。
        reason: 申请理由，必填。

    Returns:
        AccessRequest: 新申请。
    """
    reason = (reason or '').strip()
    if not reason:
        raise ApiError('申请理由不能为空')
    if len(reason) > 1000:
        raise ApiError('申请理由不能超过 1000 个字符')

    node = db.session.get(Node, int(node_id))
    if node is None or node.deleted_at is not None:
        raise ApiError('节点不存在', 404)
    permission = effective_permission(user, node)
    if permission is None and is_hidden_by_confidential(node):
        raise ApiError('节点不存在', 404)
    if permission is not None:
        raise ApiError('已拥有该节点的访问权限，无需申请', 409)

    pending = AccessRequest.query.filter_by(
        node_id=node.id, user_id=user.id, status='pending'
    ).first()
    if pending:
        raise ApiError('已有待审申请，请等待审批', 409)

    request = AccessRequest(
        node_id=node.id,
        user_id=user.id,
        reason=reason,
        status='pending',
    )
    db.session.add(request)
    db.session.flush()
    return request


def _manageable_nodes(user):
    """返回用户具备 manage 权限的节点 ID 集合。"""
    if user.role == 'admin':
        return None
    nodes = Node.query.filter(Node.deleted_at.is_(None)).all()
    permissions = effective_permission_map(user, nodes)
    return {
        node.id for node in nodes
        if permission_at_least(permissions.get(node.id), 'manage')
    }


def list_pending(user, page=1, page_size=20):
    """
    列出待审申请，按用户权限裁剪。

    Args:
        user: 当前用户。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[AccessRequest], int]: 申请与总数。
    """
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)
    query = AccessRequest.query.filter_by(status='pending')
    manageable = _manageable_nodes(user)
    if manageable is not None:
        if not manageable:
            raise ApiError('没有可审批的节点权限', 403)
        query = query.filter(AccessRequest.node_id.in_(list(manageable)))
    total = query.count()
    items = (
        query.order_by(AccessRequest.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def list_my_requests(user):
    """
    列出当前用户提交的申请。

    Args:
        user: 当前用户。

    Returns:
        list[AccessRequest]: 按时间倒序的申请。
    """
    return (
        AccessRequest.query.filter_by(user_id=user.id)
        .order_by(AccessRequest.created_at.desc())
        .all()
    )


def review_request(user, request_id, approve, comment=''):
    """
    审批申请；批准时自动授予 view。

    Args:
        user: 审批人。
        request_id: 申请主键。
        approve: True 批准，False 驳回。
        comment: 审批意见。

    Returns:
        AccessRequest: 已审申请。
    """
    request = db.session.get(AccessRequest, int(request_id))
    if request is None:
        raise ApiError('申请不存在', 404)
    if request.status != 'pending':
        raise ApiError('该申请已处理', 409)

    node = db.session.get(Node, request.node_id)
    if node is None or node.deleted_at is not None:
        raise ApiError('节点已不存在', 404)
    if user.role != 'admin':
        permission = effective_permission(user, node)
        if not permission_at_least(permission, 'manage'):
            raise ApiError('没有审批该申请的权限', 403)

    request.status = 'approved' if approve else 'rejected'
    request.reviewed_by = user.id
    request.reviewed_at = datetime.now()
    request.review_comment = (comment or '').strip()[:255] or None

    if approve:
        acl = NodeAcl.query.filter_by(
            node_id=node.id,
            principal_type='user',
            principal_id=request.user_id,
        ).first()
        if acl is None:
            db.session.add(NodeAcl(
                node_id=node.id,
                principal_type='user',
                principal_id=request.user_id,
                permission='view',
                granted_by=user.id,
            ))
        elif not permission_at_least(acl.permission, 'view'):
            acl.permission = 'view'
            acl.granted_by = user.id
    db.session.flush()
    return request
```

- [ ] **Step 5: 实现申请接口**

`backend/routes/access_requests.py`：

```python
"""访问申请与审批接口。"""

from flask import Blueprint, jsonify, request

from ..errors import ApiError
from ..extensions import db
from ..models.node import Node
from ..services.access_requests import (
    list_my_requests,
    list_pending,
    review_request,
    submit_request,
)
from ..services.audit import record_audit
from ..utils.auth import get_current_user

bp = Blueprint('access_requests', __name__, url_prefix='/api')


@bp.route(
    '/nodes/<int:node_id>/access-requests',
    methods=['POST'],
    strict_slashes=False,
)
def create_request(node_id):
    """提交访问申请。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    item = submit_request(user, node_id, data.get('reason'))
    record_audit(
        'access_request.submit',
        target_type='node',
        target_id=node_id,
        target_name=None,
        detail={'request_id': item.id},
        user=user,
    )
    db.session.commit()
    return jsonify({'request': item.to_dict()}), 201


@bp.route('/access-requests/mine', methods=['GET'], strict_slashes=False)
def my_requests():
    """查看我提交的申请。"""
    user = get_current_user()
    return jsonify({
        'requests': [item.to_dict() for item in list_my_requests(user)]
    }), 200


@bp.route('/admin/access-requests', methods=['GET'], strict_slashes=False)
def pending_requests():
    """待审申请列表。"""
    user = get_current_user()
    items, total = list_pending(
        user,
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    payload = []
    for item in items:
        node = db.session.get(Node, item.node_id)
        data = item.to_dict()
        data['node_name'] = node.name if node else None
        data['node_type'] = node.node_type if node else None
        payload.append(data)
    return jsonify({'requests': payload, 'total': total}), 200


@bp.route(
    '/admin/access-requests/<int:request_id>/review',
    methods=['POST'],
    strict_slashes=False,
)
def review(request_id):
    """批准或驳回申请。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    if 'approve' not in data:
        raise ApiError('缺少 approve 参数')
    item = review_request(
        user, request_id, bool(data['approve']), data.get('comment', '')
    )
    record_audit(
        'access_request.review',
        target_type='node',
        target_id=item.node_id,
        target_name=None,
        detail={
            'request_id': item.id,
            'status': item.status,
            'comment': item.review_comment,
        },
        user=user,
    )
    db.session.commit()
    return jsonify({'request': item.to_dict()}), 200
```

在 `backend/app.py` 注册：

```python
from .routes.access_requests import bp as access_requests_bp

app.register_blueprint(access_requests_bp)
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_access_requests.py -v
```

预期：11 passed。

- [ ] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---
### Task 3: 站内通知

**Files:**
- Create: `backend/models/notification.py`
- Create: `backend/services/notifications.py`
- Create: `backend/routes/notifications.py`
- Create: `tests/test_notifications.py`
- Modify: `backend/models/__init__.py`
- Modify: `backend/app.py`（注册 `notifications` 蓝图）
- Modify: `backend/services/access_requests.py`（审批后发通知）
- Modify: `backend/routes/nodes.py`（授权后发通知）

**Interfaces:**
- Produces: `Notification`
- Produces: `notify(user_id, type, title, content, link=None) -> Notification`
- Produces: `notify_many(user_ids, type, title, content, link=None) -> int`
- Produces: `list_notifications(user, unread_only=False, page=1, page_size=20) -> tuple[list, int, int]`
- Produces: `mark_read(user, notification_id) -> Notification`、`mark_all_read(user) -> int`
- Produces: `GET /api/notifications`、`POST /api/notifications/<id>/read`、`POST /api/notifications/read-all`

- [ ] **Step 1: 写失败的通知测试**

`tests/test_notifications.py`：

```python
"""通知写入、未读数、已读标记与触发场景测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.notification import Notification
from backend.services.access_requests import review_request, submit_request
from backend.services.notifications import (
    list_notifications,
    mark_all_read,
    mark_read,
    notify,
    notify_many,
)
from tests.helpers import create_node, grant


def test_notify_creates_unread(db_session, make_user):
    """通知默认未读，带标题与内容。"""
    user = make_user('bob')

    item = notify(user.id, 'permission', '获得新权限', '你可以查看“项目”', '/nodes/1')
    db_session.commit()

    assert item.is_read is False
    assert item.type == 'permission'
    assert item.link == '/nodes/1'


def test_notify_many_deduplicates(db_session, make_user):
    """批量通知对重复用户只写一条。"""
    first = make_user('alice')
    second = make_user('bob')

    count = notify_many([first.id, second.id, first.id], 'permission', 'T', 'C')

    assert count == 2


def test_list_notifications_returns_unread_count(db_session, make_user):
    """列表同时返回未读数，并支持只看未读。"""
    user = make_user('bob')
    notify(user.id, 'permission', 'A', 'a')
    second = notify(user.id, 'permission', 'B', 'b')
    db_session.flush()
    mark_read(user, second.id)
    db_session.commit()

    items, total, unread = list_notifications(user)
    assert total == 2
    assert unread == 1

    only_unread, only_total, _ = list_notifications(user, unread_only=True)
    assert only_total == 1
    assert only_unread[0].title == 'A'


def test_mark_read_rejects_other_users_notification(db_session, make_user):
    """不能标记他人的通知。"""
    owner = make_user('alice')
    other = make_user('bob')
    item = notify(owner.id, 'permission', 'A', 'a')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        mark_read(other, item.id)
    assert exc.value.status_code == 404


def test_mark_all_read(db_session, make_user):
    """一键已读返回更新条数。"""
    user = make_user('bob')
    notify(user.id, 'permission', 'A', 'a')
    notify(user.id, 'permission', 'B', 'b')
    db_session.commit()

    assert mark_all_read(user) == 2
    _, _, unread = list_notifications(user)
    assert unread == 0


def test_approval_notifies_applicant(db_session, make_user):
    """审批结果通知申请人。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    node = create_node(db_session, '项目')
    request = submit_request(user, node.id, '申请')
    db_session.commit()

    review_request(admin, request.id, True, '同意')
    db_session.commit()

    items = Notification.query.filter_by(user_id=user.id).all()
    assert any('批准' in item.title for item in items)


def test_grant_notifies_principal(client, login, make_user, db_session):
    """新增授权时通知被授权用户。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '项目',
    }, headers=headers).get_json()['node']

    client.post(f"/api/nodes/{node['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=headers)

    db_session.expire_all()
    items = Notification.query.filter_by(user_id=user.id).all()
    assert any('权限' in item.title for item in items)


def test_notifications_api(client, login, make_user, db_session):
    """接口返回列表、未读数并可标记已读。"""
    user = make_user('bob')
    item = notify(user.id, 'permission', 'A', 'a')
    db_session.flush()
    headers = login(user)

    listed = client.get('/api/notifications', headers=headers)
    assert listed.status_code == 200
    assert listed.get_json()['unread'] >= 1

    marked = client.post(f"/api/notifications/{item.id}/read", headers=headers)
    assert marked.status_code == 200
    assert marked.get_json()['notification']['is_read'] is True
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_notifications.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.models.notification'`。

- [ ] **Step 3: 实现模型与通知服务**

`backend/models/notification.py`：

```python
"""站内通知模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)

from ..extensions import db


class Notification(db.Model):
    """发给单个用户的一条站内通知。"""

    __tablename__ = 'notifications'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='通知主键')
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='接收人用户 ID',
    )
    type = Column(String(32), nullable=False, comment='通知类型标识')
    title = Column(String(200), nullable=False, comment='通知标题')
    content = Column(Text, nullable=True, comment='通知正文')
    link = Column(String(255), nullable=True, comment='前端跳转链接')
    is_read = Column(Boolean, nullable=False, default=False, comment='是否已读')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')

    __table_args__ = (
        Index('ix_notifications_user_read', 'user_id', 'is_read', 'created_at'),
        {'comment': '站内通知表'},
    )

    def to_dict(self):
        """返回通知接口结构。"""
        return {
            'id': self.id,
            'type': self.type,
            'title': self.title,
            'content': self.content,
            'link': self.link,
            'is_read': self.is_read,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
```

`backend/services/notifications.py`：

```python
"""站内通知写入与读取。"""

from ..errors import ApiError
from ..extensions import db
from ..models.notification import Notification


def notify(user_id, type, title, content, link=None):
    """
    给单个用户写通知。

    Args:
        user_id: 接收人主键。
        type: 通知类型标识。
        title: 标题。
        content: 正文。
        link: 前端跳转链接。

    Returns:
        Notification: 新通知。
    """
    item = Notification(
        user_id=int(user_id),
        type=type,
        title=title[:200],
        content=content,
        link=link,
    )
    db.session.add(item)
    db.session.flush()
    return item


def notify_many(user_ids, type, title, content, link=None):
    """
    给多个用户写通知，自动去重。

    Args:
        user_ids: 接收人主键列表。
        type: 通知类型。
        title: 标题。
        content: 正文。
        link: 跳转链接。

    Returns:
        int: 实际写入条数。
    """
    seen = []
    for user_id in user_ids or []:
        value = int(user_id)
        if value not in seen:
            seen.append(value)
    for user_id in seen:
        notify(user_id, type, title, content, link)
    return len(seen)


def list_notifications(user, unread_only=False, page=1, page_size=20):
    """
    分页列出当前用户通知。

    Args:
        user: 当前用户。
        unread_only: 只看未读。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[Notification], int, int]: 通知、总数、未读数。
    """
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)
    query = Notification.query.filter_by(user_id=user.id)
    if unread_only:
        query = query.filter_by(is_read=False)
    total = query.count()
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    unread = Notification.query.filter_by(
        user_id=user.id, is_read=False
    ).count()
    return items, total, unread


def mark_read(user, notification_id):
    """
    标记单条通知已读。

    Args:
        user: 当前用户。
        notification_id: 通知主键。

    Returns:
        Notification: 已读通知。
    """
    item = db.session.get(Notification, int(notification_id))
    if item is None or item.user_id != user.id:
        raise ApiError('通知不存在', 404)
    item.is_read = True
    db.session.flush()
    return item


def mark_all_read(user):
    """
    标记当前用户全部通知已读。

    Args:
        user: 当前用户。

    Returns:
        int: 更新条数。
    """
    updated = Notification.query.filter_by(
        user_id=user.id, is_read=False
    ).update({'is_read': True}, synchronize_session=False)
    db.session.flush()
    return updated
```

- [ ] **Step 4: 接入审批与授权通知**

在 `backend/services/access_requests.py` 的 `review_request` 末尾追加：

```python
    from .notifications import notify

    if approve:
        notify(
            request.user_id,
            'access_approved',
            '访问申请已批准',
            f'你对“{node.name}”的访问申请已批准，已授予查看权限。',
            f'/nodes/{node.id}',
        )
    else:
        notify(
            request.user_id,
            'access_rejected',
            '访问申请被驳回',
            request.review_comment or f'你对“{node.name}”的访问申请被驳回。',
            f'/nodes/{node.id}',
        )
```

在 `backend/routes/nodes.py` 的 `grant_acl` 成功分支追加：

```python
    if principal_type == 'user':
        from ..services.notifications import notify

        notify(
            int(principal_id),
            'permission_granted',
            '获得新权限',
            f'你获得了“{g.current_node.name}”的 {permission} 权限。',
            f'/nodes/{node_id}',
        )
```

- [ ] **Step 5: 实现通知接口**

`backend/routes/notifications.py`：

```python
"""站内通知接口。"""

from flask import Blueprint, jsonify, request

from ..extensions import db
from ..services.notifications import (
    list_notifications,
    mark_all_read,
    mark_read,
)
from ..utils.auth import get_current_user

bp = Blueprint('notifications', __name__, url_prefix='/api/notifications')


@bp.route('', methods=['GET'], strict_slashes=False)
def get_notifications():
    """列出当前用户通知与未读数。"""
    user = get_current_user()
    items, total, unread = list_notifications(
        user,
        unread_only=request.args.get('unread') == 'true',
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    return jsonify({
        'notifications': [item.to_dict() for item in items],
        'total': total,
        'unread': unread,
    }), 200


@bp.route('/<int:notification_id>/read', methods=['POST'], strict_slashes=False)
def read_notification(notification_id):
    """标记单条通知已读。"""
    user = get_current_user()
    item = mark_read(user, notification_id)
    db.session.commit()
    return jsonify({'notification': item.to_dict()}), 200


@bp.route('/read-all', methods=['POST'], strict_slashes=False)
def read_all():
    """全部标记已读。"""
    user = get_current_user()
    updated = mark_all_read(user)
    db.session.commit()
    return jsonify({'updated': updated}), 200
```

在 `backend/app.py` 注册：

```python
from .routes.notifications import bp as notifications_bp

app.register_blueprint(notifications_bp)
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_notifications.py -v
```

预期：8 passed。

- [ ] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 4: 授权面板数据与继承解释

**Files:**
- Create: `backend/services/acl_view.py`
- Create: `tests/test_acl_view.py`
- Modify: `backend/routes/nodes.py`（新增 `GET /api/nodes/<id>/acl/explain` 与 `GET /api/nodes/restricted`）

**Interfaces:**
- Produces: `explain_permission(user, node) -> dict`
- Produces: `acl_panel(user, node) -> dict`
- Produces: `restricted_nodes(user) -> list[dict]`
- Produces: `GET /api/nodes/<id>/acl/explain`、`GET /api/nodes/restricted`

- [ ] **Step 1: 写失败的授权面板测试**

`tests/test_acl_view.py`：

```python
"""授权面板、继承链解释与受限节点列表测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.user_group import UserGroup, UserGroupMember
from backend.services.acl_view import (
    acl_panel,
    explain_permission,
    restricted_nodes,
)
from tests.helpers import create_node, grant


def test_explain_permission_shows_inheritance_chain(db_session, make_user):
    """解释结果包含每一级祖先的授权来源。"""
    user = make_user('bob')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')
    db_session.flush()

    result = explain_permission(user, child)

    assert result['effective'] == 'view'
    assert result['source_node_id'] == root.id
    assert [item['node_id'] for item in result['chain']] == [root.id, child.id]
    assert result['chain'][0]['permission'] == 'view'
    assert result['chain'][1]['permission'] is None


def test_explain_permission_includes_group_source(db_session, make_user):
    """组授权在解释中标注来源组。"""
    user = make_user('bob')
    group = UserGroup(name='研判组')
    db_session.add(group)
    db_session.flush()
    db_session.add(UserGroupMember(group_id=group.id, user_id=user.id))
    node = create_node(db_session, '项目')
    grant(db_session, node, group.id, 'edit', principal_type='group')
    db_session.flush()

    result = explain_permission(user, node)

    source = result['chain'][-1]
    assert result['effective'] == 'edit'
    assert source['source'] == 'group'
    assert source['group_name'] == '研判组'


def test_explain_permission_for_admin(db_session, make_user):
    """管理员解释为隐式 manage。"""
    admin = make_user('admin', role='admin')
    node = create_node(db_session, '项目')

    result = explain_permission(admin, node)

    assert result['effective'] == 'manage'
    assert result['implicit'] is True


def test_acl_panel_lists_direct_and_inherited(db_session, make_user):
    """授权面板区分直接授权与继承授权。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    root = create_node(db_session, '根')
    child = create_node(db_session, '子', parent=root)
    grant(db_session, root, user.id, 'view')
    grant(db_session, child, user.id, 'edit')
    db_session.flush()

    panel = acl_panel(admin, child)

    assert panel['node_id'] == child.id
    assert panel['direct'][0]['principal_name'] == 'bob'
    assert panel['direct'][0]['permission'] == 'edit'
    assert panel['inherited'][0]['node_id'] == root.id
    assert panel['inherited'][0]['permission'] == 'view'


def test_acl_panel_requires_manage(db_session, make_user):
    """非 manage 用户不能查看授权面板。"""
    user = make_user('bob')
    node = create_node(db_session, '项目')
    grant(db_session, node, user.id, 'edit')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        acl_panel(user, node)
    assert exc.value.status_code == 403


def test_restricted_nodes_only_returns_no_permission(db_session, make_user):
    """受限节点列表只含非保密且无权限的节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(db_session, '可见')
    restricted = create_node(db_session, '受限')
    create_node(db_session, '保密', is_confidential=True)
    grant(db_session, visible, user.id, 'view')
    db_session.flush()

    items = restricted_nodes(user)

    assert [item['id'] for item in items] == [restricted.id]
    assert items[0]['restricted'] is True


def test_restricted_endpoint(client, login, make_user):
    """接口返回受限节点列表。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '受限分类',
    }, headers=admin_headers).get_json()['node']

    headers = login(user)
    response = client.get('/api/nodes/restricted', headers=headers)

    assert response.status_code == 200
    assert response.get_json()['nodes'][0]['id'] == node['id']


def test_explain_endpoint(client, login, make_user):
    """授权解释接口返回链式信息。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    node = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': '项目',
    }, headers=admin_headers).get_json()['node']
    client.post(f"/api/nodes/{node['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=admin_headers)

    headers = login(user)
    response = client.get(
        f"/api/nodes/{node['id']}/acl/explain", headers=headers
    )

    assert response.status_code == 200
    assert response.get_json()['explanation']['effective'] == 'view'
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_acl_view.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.acl_view'`。

- [ ] **Step 3: 实现授权面板服务**

`backend/services/acl_view.py`：

```python
"""授权面板与继承解释。"""

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import Node
from ..models.user import User
from ..models.user_group import UserGroup, UserGroupMember
from .acl import (
    PERMISSION_LEVELS,
    ancestor_ids_from_path,
    effective_permission,
    effective_permission_map,
    group_ids_for,
    is_hidden_by_confidential,
    max_permission,
    permission_at_least,
)


def _node_chain(node):
    """返回从根到当前节点的节点列表。"""
    ids = ancestor_ids_from_path(node.path)
    nodes = Node.query.filter(Node.id.in_(ids)).all() if ids else []
    mapping = {item.id: item for item in nodes}
    return [mapping[item] for item in ids if item in mapping]


def explain_permission(user, node):
    """
    解释某个用户对节点的有效权限来源。

    Args:
        user: 用户对象。
        node: 目标节点。

    Returns:
        dict: 有效权限、来源节点与逐级链路。
    """
    if user.role == 'admin':
        return {
            'effective': 'manage',
            'implicit': True,
            'source_node_id': None,
            'chain': [],
        }

    group_ids = group_ids_for(user.id)
    group_names = {
        group.id: group.name
        for group in UserGroup.query.filter(UserGroup.id.in_(group_ids)).all()
    } if group_ids else {}
    chain = []
    effective = None
    source_node_id = None
    for item in _node_chain(node):
        rows = NodeAcl.query.filter_by(node_id=item.id).filter(
            NodeAcl.principal_id.in_(
                [user.id] + list(group_ids)
            )
        ).all()
        rows = [
            row for row in rows
            if (row.principal_type == 'user' and row.principal_id == user.id)
            or (row.principal_type == 'group' and row.principal_id in group_ids)
        ]
        strongest = max_permission(*(row.permission for row in rows))
        entry = {
            'node_id': item.id,
            'node_name': item.name,
            'permission': strongest,
            'source': None,
            'group_name': None,
        }
        if rows:
            chosen = max(rows, key=lambda row: PERMISSION_LEVELS[row.permission])
            entry['source'] = chosen.principal_type
            if chosen.principal_type == 'group':
                entry['group_name'] = group_names.get(chosen.principal_id)
        chain.append(entry)
        if strongest is not None:
            combined = max_permission(effective, strongest)
            if combined != effective:
                effective = combined
                source_node_id = item.id

    return {
        'effective': effective,
        'implicit': False,
        'source_node_id': source_node_id,
        'chain': chain,
    }


def _principal_name(principal_type, principal_id):
    """返回授权主体的显示名。"""
    if principal_type == 'user':
        user = db.session.get(User, principal_id)
        return user.username if user else None
    group = db.session.get(UserGroup, principal_id)
    return group.name if group else None


def acl_panel(user, node):
    """
    返回授权面板数据：直接授权、继承授权与可授范围。

    Args:
        user: 当前用户。
        node: 目标节点。

    Returns:
        dict: 面板结构。
    """
    permission = effective_permission(user, node)
    if permission is None and is_hidden_by_confidential(node):
        raise ApiError('节点不存在', 404)
    if not permission_at_least(permission, 'manage'):
        raise ApiError('没有查看授权面板的权限', 403)

    direct_rows = NodeAcl.query.filter_by(node_id=node.id).order_by(
        NodeAcl.id.asc()
    ).all()
    direct = [{
        'id': row.id,
        'principal_type': row.principal_type,
        'principal_id': row.principal_id,
        'principal_name': _principal_name(row.principal_type, row.principal_id),
        'permission': row.permission,
        'granted_by': row.granted_by,
    } for row in direct_rows]

    inherited = []
    for item in _node_chain(node)[:-1]:
        rows = NodeAcl.query.filter_by(node_id=item.id).all()
        strongest = max_permission(*(row.permission for row in rows))
        if strongest is None:
            continue
        inherited.append({
            'node_id': item.id,
            'node_name': item.name,
            'permission': strongest,
            'entries': [{
                'principal_type': row.principal_type,
                'principal_id': row.principal_id,
                'principal_name': _principal_name(
                    row.principal_type, row.principal_id
                ),
                'permission': row.permission,
            } for row in rows],
        })

    grantable = [
        level for level in ('view', 'edit', 'manage')
        if permission_at_least(permission, level)
    ]
    return {
        'node_id': node.id,
        'node_name': node.name,
        'permission': permission,
        'direct': direct,
        'inherited': inherited,
        'grantable': grantable,
    }


def restricted_nodes(user):
    """
    列出当前用户无权限、非保密的节点。

    Args:
        user: 当前用户。

    Returns:
        list[dict]: 受限节点列表。
    """
    nodes = Node.query.filter(Node.deleted_at.is_(None)).order_by(
        Node.depth.asc(), Node.sort_order.asc()
    ).all()
    permissions = effective_permission_map(user, nodes)
    return [
        {
            'id': node.id,
            'parent_id': node.parent_id,
            'node_type': node.node_type,
            'name': node.name,
            'restricted': True,
        }
        for node in nodes
        if permissions.get(node.id) is None
        and not is_hidden_by_confidential(node)
    ]
```

- [ ] **Step 4: 增加接口**

在 `backend/routes/nodes.py` 追加：

```python
from ..services.acl_view import acl_panel, explain_permission, restricted_nodes
from ..services.acl import effective_permission


@bp.route('/restricted', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_restricted():
    """返回当前用户无权限但可见名称的节点。"""
    user = get_current_user()
    return jsonify({'nodes': restricted_nodes(user)}), 200


@bp.route('/<int:node_id>/acl/explain', methods=['GET'], strict_slashes=False)
@jwt_required()
def explain_node_permission(node_id):
    """解释当前用户对节点的有效权限来源。"""
    user = get_current_user()
    node = get_node(node_id)
    if effective_permission(user, node) is None and node.is_confidential:
        raise ApiError('节点不存在', 404)
    return jsonify({'explanation': explain_permission(user, node)}), 200


@bp.route('/<int:node_id>/acl/panel', methods=['GET'], strict_slashes=False)
@jwt_required()
def acl_panel_endpoint(node_id):
    """返回授权面板数据。"""
    user = get_current_user()
    node = get_node(node_id)
    return jsonify({'panel': acl_panel(user, node)}), 200
```

注意：`/restricted` 必须放在 `/<int:node_id>` 之前注册，避免被整数转换器吞掉（Flask 对非整数路径不会匹配，但保持顺序更清晰）。

- [ ] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_acl_view.py -v
```

预期：8 passed。

- [ ] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

## 自查：规格覆盖与阶段边界

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 4.2 授权只能授出自己拥有的权限 | 第一、四阶段 |
| 4.4 访问申请、理由必填、批准授予 view、审批写审计 | Task 2 |
| 4.5 用户组、不支持嵌套、组不承载角色 | Task 1 |
| 8.2 授权变更、组变更、申请与审批审计 | Task 1、Task 2 |
| 8.3 三类站内通知 | Task 3 |
| 12.1 access_requests / notifications | Task 2、Task 3 |
| 13.2 申请与审批接口 | Task 2 |
| 13.5 通知接口 | Task 3 |
| 14.2 授权面板（数据侧） | Task 4 |

### 明确留给后续计划

| 内容 | 计划 |
| --- | --- |
| 授权面板 UI、通知铃铛、申请审批页面 | 第五阶段 |
| 备份、定时清理、Windows 服务 | 第六阶段 |

### 本计划采用的实现口径（需评审确认）

1. **待审列表权限**：无任何 `manage` 节点的普通用户访问待审列表返回 403，而不是空列表，避免误以为“没有申请”。
2. **重复申请**：同一用户对同一节点只允许一条 `pending`；历史已审记录不阻断新申请。
3. **批准授予档位**：固定授予 `view`；如需更高权限由 `manage` 者在授权面板单独授予。
4. **通知范围**：授权通知只发给个人主体，组授权不逐个通知成员，避免一次授权产生大量通知。
5. **继承解释**：`chain` 包含当前节点本身；`source_node_id` 取“使有效权限发生提升的最深祖先”，便于前端高亮。
6. **受限节点列表**：只列非保密节点，保密节点始终按不存在处理。

### 类型与命名一致性检查

- 申请状态统一 `pending`/`approved`/`rejected`。
- 通知类型统一 `access_approved`、`access_rejected`、`permission_granted`。
- 授权主体统一 `user`/`group`，与 `node_acl` 一致。
- 权限档位统一 `view`/`edit`/`manage`，与第一、二阶段一致。

