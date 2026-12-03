"""应用工厂：创建并配置 Flask 应用实例。"""

import logging
import os
from datetime import timedelta

from flask import Flask, jsonify, send_file, send_from_directory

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
    _configure_logging(app)
    _init_extensions(app)
    _register_jwt_hooks(app)
    _register_blueprints(app)
    _register_static_routes(app)
    register_error_handlers(app)
    _register_row_hooks()
    return app


def _register_row_hooks():
    """注册资料表行删除后的附件清理钩子。"""
    from .services.attachments import register_hooks

    register_hooks()


def _configure_logging(app):
    """配置生产日志；测试环境不写文件。"""
    if app.config.get('TESTING'):
        return
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.FileHandler('app.log'), logging.StreamHandler()],
    )


def _init_extensions(app):
    """初始化 CORS、JWT 与数据库扩展。"""
    cors.init_app(
        app,
        origins="*",
        supports_credentials=True,
        expose_headers=["Authorization"],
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


def _register_blueprints(app):
    """注册现有路由蓝图。"""
    from .routes.auth import bp as auth_bp
    from .routes.access_requests import bp as access_requests_bp
    from .routes.admin_groups import bp as admin_groups_bp
    from .routes.admin_users import bp as admin_users_bp
    from .routes.audit import bp as audit_bp
    from .routes.data import bp as data_bp
    from .routes.documents import bp as documents_bp
    from .routes.files import bp as files_bp
    from .routes.nodes import bp as nodes_bp
    from .routes.notifications import bp as notifications_bp
    from .routes.recycle_bin import bp as recycle_bin_bp
    from .routes.search import bp as search_bp
    from .routes.tables import bp as tables_bp
    from .routes.users import bp as users_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(access_requests_bp)
    app.register_blueprint(admin_groups_bp)
    app.register_blueprint(admin_users_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(documents_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(nodes_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(recycle_bin_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(tables_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(data_bp)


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
