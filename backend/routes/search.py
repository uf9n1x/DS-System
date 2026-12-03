"""全局搜索接口。"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..errors import ApiError
from ..services.search import global_search
from ..utils.auth import get_current_user

bp = Blueprint('search', __name__, url_prefix='/api/search')


@bp.route('', methods=['GET'], strict_slashes=False)
@jwt_required()
def search():
    """按关键词搜索分类、表与文档。"""
    keyword = (request.args.get('q') or '').strip()
    if not keyword:
        raise ApiError('请输入搜索关键词')
    if len(keyword) > 50:
        raise ApiError('关键词不能超过 50 个字符')
    user = get_current_user()
    limit = min(max(request.args.get('limit', 20, type=int), 1), 50)
    return jsonify(global_search(user, keyword, limit)), 200
