"""数据库连接串工具。"""

from urllib.parse import quote_plus


def build_mysql_uri(config):
    """
    根据配置字典生成 MySQL 连接串。

    Args:
        config: 包含 user/password/host/port/database 的字典。

    Returns:
        str: SQLAlchemy 可用的 mysql+pymysql 连接串。
    """
    user = quote_plus(str(config['user']))
    password = quote_plus(str(config['password']))
    return (
        f"mysql+pymysql://{user}:{password}@"
        f"{config['host']}:{config['port']}/{config['database']}?charset=utf8mb4"
    )
