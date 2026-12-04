"""资料表字段类型注册表：DDL、校验、序列化。"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class FieldValueError(ValueError):
    """字段值不合法，携带可直接展示给用户的中文原因。"""


def _is_blank(value):
    """判断值是否为空（None、空串、纯空白）。"""
    return value is None or (isinstance(value, str) and not value.strip())


def _to_text(value, limit):
    """把值转为去空白字符串并校验长度。"""
    text = str(value).strip()
    if len(text) > limit:
        raise FieldValueError(f'长度不能超过 {limit} 个字符')
    return text


# MySQL BIGINT 有符号范围；超出后写库会抛 1264 Out of range（最终变成 500）
BIGINT_MIN = -(2 ** 63)
BIGINT_MAX = 2 ** 63 - 1


def _to_int(value):
    """
    把值转为整数，拒绝小数与非法文本。

    必须在此处校验 BIGINT 范围：否则 `Decimal` 能解析的超大整数会一路走到
    写库，被 MySQL 以 1264 拒绝，最终呈现为「服务器内部错误」
    （阶段十二 Task9，用户报告的导入 500）。

    Args:
        value: 原始值。

    Returns:
        int: 合法整数。

    Raises:
        FieldValueError: 非整数或超出 BIGINT 范围。
    """
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        number = value
    else:
        text = str(value).strip()
        try:
            parsed = Decimal(text)
        except InvalidOperation:
            raise FieldValueError('必须是整数')
        if parsed != parsed.to_integral_value():
            raise FieldValueError('必须是整数')
        number = int(parsed)
    if number < BIGINT_MIN or number > BIGINT_MAX:
        raise FieldValueError(
            f'整数超出范围（{BIGINT_MIN} ~ {BIGINT_MAX}）'
        )
    return number


# DECIMAL(18,4)：总 18 位、小数 4 位 → 整数部分最多 14 位
DECIMAL_MAX_INTEGER = Decimal('9' * 14)


def _to_decimal(value):
    """
    把值转为 4 位小数，并校验 DECIMAL(18,4) 范围。

    同 `_to_int`：超范围必须在校验期拦下，不能交给 MySQL 报 1264。

    Args:
        value: 原始值。

    Returns:
        Decimal: 4 位小数。

    Raises:
        FieldValueError: 非数字或超出 DECIMAL(18,4) 范围。
    """
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise FieldValueError('必须是数字')
    quantized = number.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    if abs(quantized) > DECIMAL_MAX_INTEGER + Decimal('0.9999'):
        raise FieldValueError(
            '数值超出范围（整数最多 14 位、小数最多 4 位）'
        )
    return quantized


def _to_date(value):
    """把值转为 date，支持 datetime 与常见字符串。"""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise FieldValueError('日期格式应为 YYYY-MM-DD')


def _to_datetime(value):
    """把值转为 datetime，支持 Excel 日期与常见字符串。"""
    if isinstance(value, datetime):
        return value.replace(microsecond=0)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip().replace('T', ' ')
    for fmt in (
        '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y/%m/%d %H:%M:%S',
        '%Y/%m/%d %H:%M', '%Y-%m-%d',
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise FieldValueError('日期时间格式应为 YYYY-MM-DD HH:MM:SS')


TRUE_VALUES = {'1', 'true', 'yes', 'y', '是', '真', 'on'}
FALSE_VALUES = {'0', 'false', 'no', 'n', '否', '假', 'off'}


def _to_bool(value):
    """把常见真值/假值转为布尔。"""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise FieldValueError('必须是“是/否”或 true/false')


@dataclass(frozen=True)
class FieldType:
    """单个字段类型的定义。"""

    name: str
    sql_type: str | None
    python_type: type
    is_searchable: bool
    caster: object

    def ddl(self):
        """返回该类型的 MySQL 列定义，附件类型返回 None。"""
        return self.sql_type

    def cast(self, value):
        """调用类型转换函数。"""
        return self.caster(value)


FIELD_TYPES = {
    'text': FieldType('text', 'VARCHAR(255)', str, True, lambda v: _to_text(v, 255)),
    'textarea': FieldType('textarea', 'TEXT', str, True, lambda v: str(v)),
    'int': FieldType('int', 'BIGINT', int, False, _to_int),
    'decimal': FieldType('decimal', 'DECIMAL(18,4)', Decimal, False, _to_decimal),
    'date': FieldType('date', 'DATE', date, False, _to_date),
    'datetime': FieldType('datetime', 'DATETIME', datetime, False, _to_datetime),
    'bool': FieldType('bool', 'TINYINT(1)', bool, False, _to_bool),
    'select': FieldType('select', 'VARCHAR(64)', str, True, lambda v: _to_text(v, 64)),
    'attachment': FieldType('attachment', None, object, False, lambda v: None),
}


def get_field_type(name):
    """
    按名称取字段类型。

    Args:
        name: 字段类型标识。

    Returns:
        FieldType: 类型定义。
    """
    if name not in FIELD_TYPES:
        raise FieldValueError(f'不支持的字段类型：{name}')
    return FIELD_TYPES[name]


def cast_value(field, raw, for_import=False):
    """
    按字段定义校验并转换单个值。

    Args:
        field: 字段定义字典，至少包含 field_type、is_required、options。
        raw: 原始值。
        for_import: 导入场景下把空字符串视为空值。

    Returns:
        object: 可直接写入数据库的值；空值返回 None。

    Raises:
        FieldValueError: 值不合法。
    """
    field_type = field['field_type']
    if field_type == 'attachment':
        return None
    if _is_blank(raw):
        if field.get('is_required'):
            raise FieldValueError('该字段为必填')
        return None

    definition = get_field_type(field_type)
    value = definition.cast(raw)
    if field_type == 'select':
        options = field.get('options') or []
        if options and value not in options:
            raise FieldValueError(f'不在下拉选项内：{value}')
    return value


def serialize_value(value):
    """
    把数据库值转为 JSON 可序列化值。

    Args:
        value: 数据库返回的原生值。

    Returns:
        object: date/datetime 转 ISO 字符串，Decimal 转字符串，bool 转布尔。
    """
    if isinstance(value, datetime):
        return value.isoformat(sep=' ', timespec='seconds')
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bool):
        return value
    return value
