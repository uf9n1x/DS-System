"""统一 API 错误定义与 JSON 错误处理。"""

from flask import jsonify, request
from werkzeug.exceptions import HTTPException

from .extensions import db


class ApiError(Exception):
    """业务异常，携带 HTTP 状态码与可选结构化详情。"""

    def __init__(self, message, status_code=400, detail=None):
        """初始化业务异常，保存消息、状态码与结构化详情。"""
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail


def register_error_handlers(app):
    """
    注册统一错误处理器。

    Args:
        app: Flask 应用实例。
    """

    @app.errorhandler(ApiError)
    def handle_api_error(error):
        """把业务异常转换为 JSON 响应，并回滚未提交事务。"""
        db.session.rollback()
        payload = {'error': error.message}
        if error.detail is not None:
            payload['detail'] = error.detail
        return jsonify(payload), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        """API 路径的 HTTP 异常统一返回 JSON。"""
        if request.path.startswith('/api/'):
            return jsonify({'error': error.description}), error.code
        return error
