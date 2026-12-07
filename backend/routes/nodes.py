"""节点树与节点 ACL 接口。"""

from flask import Blueprint, g, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models.acl import NodeAcl
from ..models.node import NODE_CATEGORY, Node
from ..models.user import User
from ..models.user_group import UserGroup
from ..services.acl import (
    PERMISSION_LEVELS,
    assert_node_visible,
    confidential_visible_ancestors,
    effective_permission,
    effective_permission_map,
    permission_at_least,
)
from ..services.acl_view import (
    acl_panel,
    explain_permission,
    grant_principals,
    restricted_nodes,
)
from ..services.audit import record_audit
from ..services.nodes import (
    build_tree,
    confidential_ancestor_ids,
    create_node,
    get_node,
    move_node,
    node_display_meta,
    rename_node,
    serialize_node,
    soft_delete_subtree,
)
from ..utils.auth import get_current_user
from ..utils.permissions import require_node_permission

bp = Blueprint('nodes', __name__, url_prefix='/api/nodes')


@bp.route('/tree', methods=['GET'], strict_slashes=False)
@jwt_required()
def tree():
    """返回当前用户可见的节点树。"""
    user = get_current_user()
    return jsonify({'tree': build_tree(user)}), 200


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
    assert_node_visible(user, node, 'view')
    return jsonify({'explanation': explain_permission(user, node)}), 200


@bp.route('/<int:node_id>/acl/panel', methods=['GET'], strict_slashes=False)
@jwt_required()
def acl_panel_endpoint(node_id):
    """返回授权面板数据。"""
    user = get_current_user()
    node = get_node(node_id)
    assert_node_visible(user, node, 'manage')
    return jsonify({'panel': acl_panel(user, node)}), 200


@bp.route(
    '/<int:node_id>/acl/principals', methods=['GET'], strict_slashes=False
)
@jwt_required()
def acl_principals_endpoint(node_id):
    """返回 manage 用户可选择的授权主体（active、排除自己、支持搜索与分页）。"""
    user = get_current_user()
    node = get_node(node_id)
    return jsonify(grant_principals(
        user,
        node,
        q=request.args.get('q'),
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )), 200


@bp.route('/<int:node_id>', methods=['GET'], strict_slashes=False)
@jwt_required()
def node_detail(node_id):
    """返回节点详情与当前用户有效权限。"""
    user = get_current_user()
    node = get_node(node_id)
    if user.role != 'admin' and confidential_visible_ancestors(user, node):
        raise ApiError('节点不存在', 404)
    permission = effective_permission(user, node)
    if permission is None:
        return jsonify({'node': serialize_node(node, None, restricted=True)}), 200
    return jsonify({'node': serialize_node(node, permission)}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_node_endpoint():
    """新建分类节点；资料表与文档由后续模块创建。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    node_type = data.get('node_type', NODE_CATEGORY)
    if node_type != NODE_CATEGORY:
        raise ApiError('资料表与文档创建将在后续模块提供')

    node = create_node(
        user,
        data.get('parent_id'),
        node_type,
        data.get('name'),
        bool(data.get('is_confidential', False)),
    )
    record_audit(
        'node.create',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'parent_id': node.parent_id, 'node_type': node.node_type},
        user=user,
    )
    db.session.commit()
    return jsonify({'node': serialize_node(node, 'manage')}), 201


@bp.route('/<int:node_id>', methods=['PUT'], strict_slashes=False)
@require_node_permission('manage')
def update_node_endpoint(node_id):
    """重命名、移动、排序或切换保密标记。"""
    user = get_current_user()
    node = g.current_node
    data = request.get_json(silent=True) or {}
    changed = []

    if 'name' in data and data['name'] != node.name:
        old_name = rename_node(user, node, data['name'])
        changed.append({'field': 'name', 'old': old_name, 'new': node.name})
    if 'is_confidential' in data:
        value = bool(data['is_confidential'])
        if value != node.is_confidential:
            changed.append({
                'field': 'is_confidential',
                'old': node.is_confidential,
                'new': value,
            })
            node.is_confidential = value
            node.updated_by = user.id
    if 'parent_id' in data and data['parent_id'] != node.parent_id:
        move_node(user, node, data['parent_id'], data.get('sort_order'))
        changed.append({
            'field': 'parent_id',
            'new': data['parent_id'],
        })
    elif 'sort_order' in data:
        node.sort_order = int(data['sort_order'])
        node.updated_by = user.id
        changed.append({'field': 'sort_order', 'new': node.sort_order})

    if not changed:
        raise ApiError('没有可更新的字段')
    record_audit(
        'node.update',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'changed': changed},
        user=user,
    )
    db.session.commit()
    return jsonify({'node': serialize_node(node, g.current_permission)}), 200


@bp.route('/<int:node_id>', methods=['DELETE'], strict_slashes=False)
@require_node_permission('manage')
def delete_node_endpoint(node_id):
    """软删除节点及其整棵子树。"""
    user = get_current_user()
    node = g.current_node
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'node.delete',
        target_type='node',
        target_id=node.id,
        target_name=node.name,
        detail={'batch_id': batch_id, 'deleted_count': deleted_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:node_id>/children', methods=['GET'], strict_slashes=False)
@require_node_permission('view')
def node_children(node_id):
    """返回直接子节点，按权限裁剪。"""
    user = get_current_user()
    parent = g.current_node
    if (user.role != 'admin'
            and parent.id in confidential_ancestor_ids([parent], user)):
        raise ApiError('节点不存在', 404)
    children = (
        Node.query.filter(
            Node.parent_id == node_id,
            Node.deleted_at.is_(None),
        )
        .order_by(Node.sort_order.asc(), Node.id.asc())
        .all()
    )
    permissions = effective_permission_map(user, children)
    hidden_ids = confidential_ancestor_ids(children, user)
    display_meta = node_display_meta(children)

    # 分类子节点的 child_count 必须只统计当前用户可见的孙节点：
    # 一次性查全部孙节点，再复用批量权限与保密裁剪结果，禁止逐节点查询。
    category_ids = [
        child.id for child in children if child.node_type == NODE_CATEGORY
    ]
    grandchild_counts = {}
    if category_ids:
        grandchildren = (
            Node.query.filter(
                Node.parent_id.in_(category_ids),
                Node.deleted_at.is_(None),
            )
            .all()
        )
        grand_permissions = effective_permission_map(user, grandchildren)
        grand_hidden_ids = confidential_ancestor_ids(grandchildren, user)
        for grandchild in grandchildren:
            permission = grand_permissions.get(grandchild.id)
            if permission is None and grandchild.id in grand_hidden_ids:
                continue
            grandchild_counts[grandchild.parent_id] = (
                grandchild_counts.get(grandchild.parent_id, 0) + 1
            )

    items = []
    for child in children:
        permission = permissions.get(child.id)
        if permission is None:
            if child.id in hidden_ids:
                continue
            items.append(serialize_node(child, None, restricted=True))
        else:
            meta = dict(display_meta.get(child.id) or {})
            if child.node_type == NODE_CATEGORY:
                meta['child_count'] = grandchild_counts.get(child.id, 0)
            items.append(serialize_node(
                child,
                permission,
                display_meta=meta or None,
                detail_ids=(None, None),
            ))
    return jsonify({'children': items}), 200


@bp.route('/<int:node_id>/acl', methods=['GET'], strict_slashes=False)
@require_node_permission('manage')
def list_acl(node_id):
    """查看节点上的直接授权。"""
    rows = NodeAcl.query.filter_by(node_id=node_id).order_by(NodeAcl.id.asc()).all()
    items = []
    for row in rows:
        if row.principal_type == 'user':
            principal = db.session.get(User, row.principal_id)
            name = principal.username if principal else None
        else:
            principal = db.session.get(UserGroup, row.principal_id)
            name = principal.name if principal else None
        items.append({
            'id': row.id,
            'principal_type': row.principal_type,
            'principal_id': row.principal_id,
            'principal_name': name,
            'permission': row.permission,
            'granted_by': row.granted_by,
        })
    return jsonify({'acl': items}), 200


@bp.route('/<int:node_id>/acl', methods=['POST'], strict_slashes=False)
@require_node_permission('manage')
def grant_acl(node_id):
    """新增或更新一条授权。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    principal_type = data.get('principal_type')
    principal_id = data.get('principal_id')
    permission = data.get('permission')

    if principal_type not in ('user', 'group'):
        raise ApiError('授权对象类型不合法')
    if principal_id is None or str(principal_id).strip() == '':
        raise ApiError('缺少 principal_id')
    try:
        principal_id = int(principal_id)
    except (TypeError, ValueError):
        raise ApiError('principal_id 必须为整数')
    if permission not in PERMISSION_LEVELS:
        raise ApiError('权限档位不合法')
    if not permission_at_least(g.current_permission, permission):
        raise ApiError('不能授出高于自己的权限', 403)
    if principal_type == 'user':
        principal = db.session.get(User, principal_id)
        if principal is None:
            raise ApiError('用户不存在', 404)
        # D-3 定稿：未启用账号不可被授权，否则会出现"授权了却登不进来"的悬空 ACL
        if principal.status != 'active':
            raise ApiError('该账号尚未启用，无法授权')
    else:
        principal = db.session.get(UserGroup, principal_id)
        if principal is None:
            raise ApiError('用户组不存在', 404)

    row = NodeAcl.query.filter_by(
        node_id=node_id,
        principal_type=principal_type,
        principal_id=principal_id,
    ).first()
    if row is None:
        row = NodeAcl(
            node_id=node_id,
            principal_type=principal_type,
            principal_id=principal_id,
            permission=permission,
            granted_by=user.id,
        )
        db.session.add(row)
    else:
        row.permission = permission
        row.granted_by = user.id
    record_audit(
        'node.acl.grant',
        target_type='node',
        target_id=node_id,
        target_name=g.current_node.name,
        detail={
            'principal_type': principal_type,
            'principal_id': principal_id,
            'permission': permission,
        },
        user=user,
    )
    if principal_type == 'user':
        from ..services.notifications import notify

        notify(
            int(principal_id),
            'permission_granted',
            '获得新权限',
            f'你获得了“{g.current_node.name}”的 {permission} 权限。',
            f'/nodes/{node_id}',
        )
    db.session.commit()
    return jsonify({'message': '授权成功'}), 201


@bp.route('/<int:node_id>/acl', methods=['DELETE'], strict_slashes=False)
@require_node_permission('manage')
def revoke_acl(node_id):
    """撤销指定主体的直接授权。"""
    user = get_current_user()
    principal_type = request.args.get('principal_type')
    principal_id = request.args.get('principal_id')
    if principal_type not in ('user', 'group') or not principal_id:
        raise ApiError('缺少 principal_type 或 principal_id')
    try:
        principal_id = int(principal_id)
    except (TypeError, ValueError):
        raise ApiError('principal_id 必须为整数')

    row = NodeAcl.query.filter_by(
        node_id=node_id,
        principal_type=principal_type,
        principal_id=principal_id,
    ).first()
    if row is None:
        raise ApiError('授权记录不存在', 404)
    db.session.delete(row)
    record_audit(
        'node.acl.revoke',
        target_type='node',
        target_id=node_id,
        target_name=g.current_node.name,
        detail={'principal_type': principal_type, 'principal_id': principal_id},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '授权已撤销'}), 200
