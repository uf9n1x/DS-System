"""应用工厂：创建并配置 Flask 应用实例。"""

import os
import time
import uuid
from datetime import timedelta

from flask import Flask, g, jsonify, request, send_file, send_from_directory
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from .config import (
    DATASHARE_DB_BIND,
    DATASHARE_DB_CONFIG,
    DB_CONFIG,
    DEBUG,
    JWT_ACCESS_TOKEN_EXPIRES,
    JWT_SECRET_KEY,
    MAX_CONTENT_LENGTH,
    SECRET_KEY,
    UPLOAD_FOLDER,
)
from .errors import register_error_handlers
from .extensions import cors, db, jwt
from .logging_config import configure_logging
from .utils.db import build_mysql_uri


def create_app(config_overrides=None):
    """
    创建 Flask 应用。

    Args:
        config_overrides: 测试或特殊部署场景下的配置覆盖字典。

    Returns:
        Flask: 已完成扩展、蓝图与静态路由注册的应用实例。
    """
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        JWT_SECRET_KEY=JWT_SECRET_KEY,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(seconds=JWT_ACCESS_TOKEN_EXPIRES),
        UPLOAD_FOLDER=UPLOAD_FOLDER,
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH,
        SQLALCHEMY_DATABASE_URI=build_mysql_uri(DB_CONFIG),
        SQLALCHEMY_BINDS={DATASHARE_DB_BIND: build_mysql_uri(DATASHARE_DB_CONFIG)},
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True, 'pool_recycle': 3600},
        DEBUG=DEBUG,
    )
    if config_overrides:
        app.config.update(config_overrides)

    app.json.ensure_ascii = False
    configure_logging()
    _init_extensions(app)
    _register_jwt_hooks(app)
    _register_request_context(app)
    _register_password_change_guard(app)
    _register_blueprints(app)
    _register_static_routes(app)
    _register_test_routes(app)
    register_error_handlers(app)
    _register_row_hooks()
    from .services.scheduler import start_scheduler

    start_scheduler(app)
    return app


def _register_request_context(app):
    """为每个请求生成请求 ID 并记录起始时间。"""

    @app.before_request
    def attach_request_context():
        """写入 g.request_id 与 g.request_started，供错误处理与响应头使用。"""
        g.request_id = request.headers.get('X-Request-Id') or uuid.uuid4().hex
        g.request_started = time.perf_counter()

    @app.after_request
    def expose_request_id(response):
        """把 request_id 回写到响应头，成功/失败/二进制下载一致。"""
        request_id = getattr(g, 'request_id', None)
        if request_id:
            response.headers['X-Request-Id'] = request_id
        return response


def _register_row_hooks():
    """注册资料表行删除后的附件清理钩子。"""
    from .services.attachments import register_hooks

    register_hooks()


def _register_test_routes(app):
    """仅在开启测试异常开关时注册 500 测试路由。"""
    if not app.config.get('ENABLE_TEST_ERROR_ROUTE'):
        return

    @app.route('/api/_test_boom')
    def _test_boom():
        """测试专用：抛未捕获异常。"""
        raise RuntimeError('boom')

    @app.route('/api/_test_log_boom')
    def _test_log_boom():
        """测试专用：抛未捕获异常并记录日志。"""
        raise RuntimeError('log boom')


def _register_password_change_guard(app):
    """注册强制改密拦截，未改密用户只能访问认证白名单。"""
    allowlist = {
        '/api/auth/login',
        '/api/auth/logout',
        '/api/auth/me',
        '/api/auth/change-password',
        '/api/auth/health',
    }

    @app.before_request
    def block_until_password_changed():
        """在进入业务路由前拦截未完成首次改密的账号。"""
        if not request.path.startswith('/api/') or request.path in allowlist:
            return None
        try:
            verify_jwt_in_request(optional=True)
            identity = get_jwt_identity()
        except Exception:
            return None
        if not identity:
            return None

        from .models.user import User

        user = db.session.get(User, int(identity))
        if user is None:
            return None
        g.current_user = user
        g.current_user_identity = identity
        if user.must_change_password:
            return jsonify({
                'error': '请先修改初始密码',
                'code': 'password_change_required',
            }), 403
        return None


def _init_extensions(app):
    """初始化 CORS、JWT 与数据库扩展。"""
    cors.init_app(
        app,
        origins="*",
        supports_credentials=True,
        expose_headers=[
            "Authorization",
            "X-Request-Id",
            "X-Template-Note",
            "X-Template-Note-Encoded",
            "X-Export-Hint",
            "X-Export-Hint-Encoded",
        ],
    )
    jwt.init_app(app)
    db.init_app(app)


def _register_jwt_hooks(app):
    """注册 JWT 令牌校验与常见失败响应。"""
    from .models.user import User

    @jwt.token_verification_loader
    def verify_token_identifier(headers, payload):
        """校验令牌标识符与用户状态，保证同一账号只在一处登录。"""
        try:
            token_identifier = payload.get('token_identifier')
            user_id = payload.get('sub')
            if not token_identifier or not user_id:
                return False
            user = db.session.get(User, int(user_id))
            return bool(
                user
                and user.status == 'active'
                and user.jwt_token_identifier == token_identifier
            )
        except Exception:
            return False

    @jwt.unauthorized_loader
    def missing_token(reason):
        """缺少令牌时返回 401。"""
        return jsonify({'error': '未登录或令牌缺失'}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        """令牌无效时返回 401。"""
        return jsonify({'error': '令牌无效'}), 401

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        """令牌过期时返回 401。"""
        return jsonify({'error': '登录已过期，请重新登录'}), 401

    @jwt.token_verification_failed_loader
    def token_verification_failed(jwt_header, jwt_payload):
        """令牌被顶替或账号失效时统一返回 401。"""
        return jsonify({'error': '登录已失效，请重新登录'}), 401


def _register_blueprints(app):
    """注册现有路由蓝图。"""
    from .routes.admin_backup import bp as admin_backup_bp
    from .routes.auth import bp as auth_bp
    from .routes.access_requests import bp as access_requests_bp
    from .routes.admin_groups import bp as admin_groups_bp
    from .routes.admin_users import bp as admin_users_bp
    from .routes.audit import bp as audit_bp
    from .routes.documents import bp as documents_bp
    from .routes.nodes import bp as nodes_bp
    from .routes.notifications import bp as notifications_bp
    from .routes.recycle_bin import bp as recycle_bin_bp
    from .routes.search import bp as search_bp
    from .routes.tables import bp as tables_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_backup_bp)
    app.register_blueprint(access_requests_bp)
    app.register_blueprint(admin_groups_bp)
    app.register_blueprint(admin_users_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(nodes_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(recycle_bin_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(tables_bp)


def _register_static_routes(app):
    """注册前端构建产物与 SPA 回退路由。"""
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    frontend_dist = os.path.join(project_root, 'frontend', 'dist')

    @app.route('/')
    def index():
        """返回前端首页。"""
        index_path = os.path.join(frontend_dist, 'index.html')
        if os.path.exists(index_path):
            return send_file(index_path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/assets/<path:path>')
    def frontend_assets(path):
        """返回 Vite 构建的 assets 静态文件。"""
        assets_dir = os.path.join(frontend_dist, 'assets')
        if os.path.exists(os.path.join(assets_dir, path)):
            return send_from_directory(assets_dir, path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/static/<path:path>')
    def static_files(path):
        """兼容旧版 static 目录的静态文件访问。"""
        static_dir = os.path.join(frontend_dist, 'static')
        if os.path.exists(os.path.join(static_dir, path)):
            return send_from_directory(static_dir, path)
        return jsonify({'error': 'Not found'}), 404

    @app.route('/api/<path:path>')
    def api_not_found(path):
        """未知 API 路径统一返回 JSON 404。"""
        return jsonify({'error': '接口不存在'}), 404

    @app.route('/<path:path>')
    def frontend_routes(path):
        """把非 API 路径交给前端 SPA 路由。"""
        index_path = os.path.join(frontend_dist, 'index.html')
        if os.path.exists(index_path):
            return send_file(index_path)
        return jsonify({'error': 'Not found'}), 404
