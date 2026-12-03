"""回收站接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..services.audit import record_audit
from ..services.recycle_bin import list_recycle_batches, purge_batch, restore_batch
from ..utils.auth import get_current_user

bp = Blueprint('recycle_bin', __name__, url_prefix='/api/recycle-bin')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_batches():
    """列出当前用户权限范围内的回收站批次。"""
    user = get_current_user()
    batches, total = list_recycle_batches(
        user,
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 20),
    )
    return jsonify({'total': total, 'batches': batches}), 200


@bp.route('/<batch_id>/restore', methods=['POST'], strict_slashes=False)
@jwt_required()
def restore(batch_id):
    """整批恢复节点。"""
    user = get_current_user()
    restored_count = restore_batch(user, batch_id)
    record_audit(
        'recycle.restore',
        target_type='batch',
        target_name=batch_id,
        detail={'restored_count': restored_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '恢复成功', 'restored_count': restored_count}), 200


@bp.route('/<batch_id>', methods=['DELETE'], strict_slashes=False)
@jwt_required()
def purge(batch_id):
    """输入根节点名称后彻底删除。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    purged_count = purge_batch(user, batch_id, data.get('confirm_name', ''))
    record_audit(
        'recycle.purge',
        target_type='batch',
        target_name=batch_id,
        detail={'purged_count': purged_count},
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '已彻底删除', 'purged_count': purged_count}), 200
