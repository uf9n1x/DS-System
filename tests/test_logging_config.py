"""日志轮转配置测试。"""

import logging
import os

from backend.logging_config import configure_logging


def test_configure_logging_writes_daily_files(tmp_path, monkeypatch):
    """日志写入 app.log，轮转后缀由 TimedRotatingFileHandler 处理。"""
    monkeypatch.setattr('backend.logging_config.LOG_DIR', str(tmp_path))
    logger = configure_logging(force=True)

    logger.info('hello')
    for handler in logger.handlers:
        handler.flush()

    assert 'app.log' in os.listdir(tmp_path)
