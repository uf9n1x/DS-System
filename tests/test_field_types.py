"""字段类型 DDL、校验与类型转换测试。"""

from datetime import date, datetime
from decimal import Decimal

import pytest

from backend.services.field_types import (
    FIELD_TYPES,
    FieldValueError,
    cast_value,
    get_field_type,
)


def _field(field_type, options=None, required=False):
    """构造字段定义字典，模拟 table_fields 行。"""
    return {
        'name': 'f_1',
        'display_name': '测试字段',
        'field_type': field_type,
        'is_required': required,
        'options': options or [],
    }


def test_all_nine_types_registered():
    """规格要求的 9 种字段类型必须全部注册。"""
    assert set(FIELD_TYPES) == {
        'text', 'textarea', 'int', 'decimal', 'date',
        'datetime', 'bool', 'select', 'attachment',
    }


@pytest.mark.parametrize('field_type,expected', [
    ('text', 'VARCHAR(255)'),
    ('textarea', 'TEXT'),
    ('int', 'BIGINT'),
    ('decimal', 'DECIMAL(18,4)'),
    ('date', 'DATE'),
    ('datetime', 'DATETIME'),
    ('bool', 'TINYINT(1)'),
    ('select', 'VARCHAR(64)'),
    ('attachment', None),
])
def test_ddl_matches_spec(field_type, expected):
    """每种字段类型生成规格约定的 MySQL 类型。"""
    assert get_field_type(field_type).ddl() == expected


def test_text_truncates_and_rejects_overlong():
    """单行文本超过 255 字符必须拒绝。"""
    field = _field('text')
    assert cast_value(field, '  你好  ') == '你好'
    with pytest.raises(FieldValueError):
        cast_value(field, 'x' * 256)


def test_int_rejects_float_string():
    """整数列不接受小数文本。"""
    field = _field('int')
    assert cast_value(field, '42') == 42
    with pytest.raises(FieldValueError):
        cast_value(field, '42.5')


def test_decimal_quantizes_to_four_places():
    """小数统一保留 4 位。"""
    field = _field('decimal')
    assert cast_value(field, '1.23456') == Decimal('1.2346')


def test_date_and_datetime_parse_common_formats():
    """日期与日期时间支持 Excel 与常见字符串格式。"""
    assert cast_value(_field('date'), '2025-03-01') == date(2025, 3, 1)
    assert cast_value(_field('date'), datetime(2025, 3, 1, 8, 0)) == date(2025, 3, 1)
    assert cast_value(_field('datetime'), '2025-03-01 08:30:00') == datetime(2025, 3, 1, 8, 30)
    with pytest.raises(FieldValueError):
        cast_value(_field('date'), '2025-13-01')


def test_bool_accepts_common_values():
    """是否列接受 0/1、真假与中英文。"""
    field = _field('bool')
    assert cast_value(field, '是') is True
    assert cast_value(field, '否') is False
    assert cast_value(field, 1) is True
    assert cast_value(field, 'false') is False
    with pytest.raises(FieldValueError):
        cast_value(field, '也许')


def test_select_validates_options():
    """下拉值必须在选项内。"""
    field = _field('select', options=['甲', '乙'])
    assert cast_value(field, '甲') == '甲'
    with pytest.raises(FieldValueError) as exc:
        cast_value(field, '丙')
    assert '选项' in str(exc.value)


def test_required_rejects_blank():
    """必填字段的空值必须拒绝。"""
    field = _field('text', required=True)
    with pytest.raises(FieldValueError) as exc:
        cast_value(field, '   ')
    assert '必填' in str(exc.value)


def test_attachment_has_no_value_cast():
    """附件字段不参与值转换，直接返回 None。"""
    assert cast_value(_field('attachment'), 'x') is None
