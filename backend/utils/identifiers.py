"""物理表名与列名校验，防止 SQL 注入。"""

import re
import secrets

from ..errors import ApiError

PHYSICAL_NAME_RE = re.compile(r'^t_[0-9a-f]{8}$')
COLUMN_NAME_RE = re.compile(r'^f_\d{1,4}$')


def generate_physical_name():
    """
    生成一个合法的物理表名。

    Returns:
        str: t_ 加 8 位十六进制。
    """
    return f't_{secrets.token_hex(4)}'


def validate_physical_name(name):
    """
    校验物理表名格式。

    Args:
        name: 表名。

    Returns:
        str: 原样返回合法表名。
    """
    if not isinstance(name, str) or not PHYSICAL_NAME_RE.match(name):
        raise ApiError('物理表名不合法')
    return name


def validate_column_name(name):
    """
    校验物理列名格式。

    Args:
        name: 列名。

    Returns:
        str: 原样返回合法列名。
    """
    if not isinstance(name, str) or not COLUMN_NAME_RE.match(name):
        raise ApiError('字段物理列名不合法')
    return name
