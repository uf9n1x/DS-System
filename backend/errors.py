"""统一 API 错误定义与 JSON 错误处理。"""

import time
import uuid

from flask import g, jsonify, request
from werkzeug.exceptions import HTTPException

from .extensions import db

HTTP_MESSAGES = {
    400: '请求参数不正确',
    401: '未登录或令牌失效',
    403: '没有访问权限',
    404: '接口不存在',
    405: '请求方法不被允许',
    413: '文件超过大小限制',
    415: '不支持的内容类型',
    429: '请求过于频繁，请稍后再试',
}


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
            message = HTTP_MESSAGES.get(
                error.code, '请求处理失败，请稍后重试'
            )
            return jsonify({'error': message}), error.code
        return error

    @app.errorhandler(Exception)
    def handle_unhandled_error(error):
        """未捕获异常：生成请求 ID，记录上下文日志并返回中文 500。"""
        if isinstance(error, HTTPException):
            return handle_http_error(error)
        db.session.rollback()
        request_id = getattr(g, 'request_id', None) or uuid.uuid4().hex
        g.request_id = request_id
        duration_ms = int(
            (time.perf_counter() - getattr(g, 'request_started', time.perf_counter()))
            * 1000
        )
        user = getattr(g, 'current_user', None)
        app.logger.exception(
            'request_id=%s user_id=%s method=%s path=%s status=500 duration_ms=%s',
            request_id,
            getattr(user, 'id', None),
            request.method,
            request.path,
            duration_ms,
        )
        response = jsonify({
            'error': '服务器内部错误，请稍后重试',
            'request_id': request_id,
        })
        response.status_code = 500
        response.headers['X-Request-Id'] = request_id
        return response
