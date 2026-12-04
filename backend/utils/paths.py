"""运行时路径解析：上传目录与备份目录。

为什么需要它：`backend/config.py` 的 `UPLOAD_FOLDER` 在 import 时求值，
服务层若直接 `from ..config import UPLOAD_FOLDER`，`app.config['UPLOAD_FOLDER']`
的覆盖会静默失效（阶段十一复核 P11-003/P11-004）。这里统一改为优先读
`current_app.config`，无应用上下文时回落到 `backend.config`。
"""

import os

from flask import current_app, has_app_context

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_UPLOAD_FOLDER = os.path.join(PROJECT_ROOT, 'backend', 'uploads')
DEFAULT_BACKUP_FOLDER = os.path.join(PROJECT_ROOT, 'backups')


def get_upload_folder():
    """
    返回当前生效的上传根目录。

    应用上下文内优先取 `app.config['UPLOAD_FOLDER']`，否则回落到模块级
    `DEFAULT_UPLOAD_FOLDER`（测试会把该属性重定向到临时目录）。

    Returns:
        str: 绝对路径。
    """
    if has_app_context():
        configured = current_app.config.get('UPLOAD_FOLDER')
        if configured:
            return configured
    return globals()['DEFAULT_UPLOAD_FOLDER']


def get_backup_folder():
    """
    返回当前生效的备份目录。

    应用上下文内优先取 `app.config['BACKUP_FOLDER']`，否则回落到模块级
    `DEFAULT_BACKUP_FOLDER`（测试会把该属性重定向到临时目录）。

    Returns:
        str: 绝对路径。
    """
    if has_app_context():
        configured = current_app.config.get('BACKUP_FOLDER')
        if configured:
            return configured
    return globals()['DEFAULT_BACKUP_FOLDER']
