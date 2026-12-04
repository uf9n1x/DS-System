"""查询参数解析工具。"""

from ..errors import ApiError


def parse_positive_int(value, name, default=1, maximum=None):
    """
    解析正整数查询参数，非法值抛 400。

    Args:
        value: 原始查询值，允许 None 或空字符串。
        name: 参数名，用于错误文案。
        default: 缺省值。
        maximum: 可选上限。

    Returns:
        int: 解析后的正整数。

    Raises:
        ApiError: 非整数或小于 1 时返回 400。
    """
    if value is None or str(value).strip() == '':
        number = int(default)
    else:
        try:
            number = int(str(value).strip())
        except (TypeError, ValueError):
            raise ApiError(f'{name} 必须为整数', 400)
    if number < 1:
        raise ApiError(f'{name} 必须大于 0', 400)
    if maximum is not None and number > maximum:
        number = int(maximum)
    return number
