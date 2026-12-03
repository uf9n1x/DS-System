"""按天轮转的日志配置。"""

import logging
import os
from logging.handlers import TimedRotatingFileHandler

LOG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs'
)
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'


def configure_logging(force=False):
    """
    配置根日志器：按天轮转，保留 30 天。

    Args:
        force: 是否移除已有 handler 后重配。

    Returns:
        logging.Logger: 根日志器。
    """
    os.makedirs(LOG_DIR, exist_ok=True)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    if force:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
    if logger.handlers:
        return logger

    file_handler = TimedRotatingFileHandler(
        os.path.join(LOG_DIR, 'app.log'),
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8',
        delay=True,
    )
    file_handler.suffix = '%Y%m%d'
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(console)
    return logger
