# DS-System 知识库 第二阶段实施计划：资料表

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在统一节点树之下实现资料表：字段设计器建表、物理表 DDL、行 CRUD 与乐观锁、批量导入、导出、附件字段，并把资料表接入回收站物理清理。

**Architecture:** 元数据存 `ds_system.table_meta` / `table_fields` / `attachments`，物理数据存 `ds_data.t_xxxxxxxx`。字段类型由注册表统一定义 DDL、校验与序列化；所有行操作走原生 SQL + 显式事务，写操作携带 `_version` 做乐观锁。

**Tech Stack:** Python 3.11、Flask 3.0、SQLAlchemy 2.1、PyMySQL 1.1、pandas 2.1.4、openpyxl 3.1.2、MySQL 8.0.45。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** `docs/superpowers/plans/2026-12-02-ds-system-phase1-foundation.md`

## Global Constraints

- 所有命令在项目根目录 `D:\Mytools\Code_editor\All_code_project\other\DS-System` 执行，Python 统一用 `.venv\Scripts\python.exe`。
- 权限只走 `backend/services/acl.py` 的 `effective_permission`；表级操作要求：读 `view`，行增删改与导入 `edit`，建表/改结构/删表/附件删除 `manage`。
- 物理表名固定 `t_` + 8 位小写十六进制，建后不变；字段物理列名固定 `f_` + 自增序号，不复用已删除序号。
- 所有系统表必须带表级中文 `COMMENT`，所有字段必须带字段级中文 `COMMENT`；动态物理表的业务列注释取字段显示名，改显示名时同步刷新列注释。
- `attachment` 字段不建物理列；附件清单只存 `attachments` 表。
- 每张物理表固定系统列：`id`、`_version`、`_created_by`、`_created_at`、`_updated_by`、`_updated_at`。
- 单文件上限 100MB；单次导入上限 5000 行；导入必须全有或全无。
- 行删除是物理删除，附件文件与记录一并删除；表删除是软删除，物理表保留。
- 表结构变更必须校验 `table_meta` 版本；本计划给 `table_meta` 增加 `version` 列用于结构并发控制。
- 不引入任务队列，导入、导出、正文抽取均同步执行。
- 所有新增 Python 函数必须有中文 docstring；前端新增函数必须有中文注释。
- 每个任务结束运行对应 pytest；通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。

---

## 文件结构（第二阶段）

```text
backend/
├── models/
│   ├── table_meta.py          # table_meta / table_fields
│   └── attachment.py          # attachments
├── services/
│   ├── field_types.py         # 9 种字段类型注册表
│   ├── table_schema.py        # 物理表 DDL 与结构演进
│   ├── tables.py              # 建表、表元数据、结构修改
│   ├── table_rows.py          # 行 CRUD、分页搜索、乐观锁
│   ├── table_import.py        # 导入与类型推断
│   ├── table_export.py        # xlsx/csv/zip 导出
│   └── attachments.py         # 附件落盘与清理
├── routes/
│   └── tables.py              # /api/tables 全部端点
├── utils/
│   └── identifiers.py         # 物理表名/列名校验
└── scripts/
    └── migrate_phase2.py      # 废弃旧表并建新表

tests/
├── test_field_types.py
├── test_table_schema.py
├── test_tables.py
├── test_table_rows.py
├── test_table_import.py
├── test_table_export.py
├── test_attachments.py
└── test_tables_api.py
```

---

### Task 1: 字段类型注册表

**Files:**
- Create: `backend/services/field_types.py`
- Create: `tests/test_field_types.py`

**Interfaces:**
- Produces: `FIELD_TYPES: dict[str, FieldType]`
- Produces: `get_field_type(name: str) -> FieldType`
- Produces: `cast_value(field, raw, for_import=False) -> object`
- Produces: `FieldType.ddl() -> str`、`FieldType.python_type`、`FieldType.is_searchable`
- Produces: 异常 `FieldValueError(message: str)`

- [x] **Step 1: 写失败的字段类型测试**

`tests/test_field_types.py`：

```python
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
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_field_types.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.field_types'`。

- [x] **Step 3: 实现字段类型注册表**

`backend/services/field_types.py`：

```python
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


def _to_int(value):
    """把值转为整数，拒绝小数与非法文本。"""
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    text = str(value).strip()
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise FieldValueError('必须是整数')
    if number != number.to_integral_value():
        raise FieldValueError('必须是整数')
    return int(number)


def _to_decimal(value):
    """把值转为 4 位小数。"""
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise FieldValueError('必须是数字')
    return number.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)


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
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return value
```

注意：`bool` 列在 MySQL 里是 `TINYINT(1)`，序列化时需要按字段类型区分，不能一律把 0/1 转布尔。`serialize_value` 仅作通用兜底，行序列化由 Task 4 按字段类型处理。

- [x] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_field_types.py -v
```

预期：18 passed。

- [x] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 2: 表元数据模型与物理表 DDL

**Files:**
- Create: `backend/models/table_meta.py`
- Create: `backend/models/attachment.py`
- Create: `backend/utils/identifiers.py`
- Create: `backend/services/table_schema.py`
- Create: `tests/test_table_schema.py`
- Modify: `backend/models/__init__.py`

**Interfaces:**
- Produces: `TableMeta`、`TableField`、`Attachment`
- Produces: `generate_physical_name() -> str`、`validate_physical_name(name) -> str`、`validate_column_name(name) -> str`
- Produces: `create_physical_table(engine, physical_name, fields)`、`add_physical_column(engine, physical_name, field)`、`drop_physical_table(engine, physical_name)`
- Produces: `physical_type_for(field_type) -> str`

- [x] **Step 1: 写失败的 DDL 测试**

`tests/test_table_schema.py`：

```python
"""物理表建表、加列、删表测试。"""

import pytest
from sqlalchemy import text

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_schema import (
    add_physical_column,
    create_physical_table,
    drop_physical_table,
    physical_type_for,
)
from backend.utils.identifiers import (
    generate_physical_name,
    validate_column_name,
    validate_physical_name,
)


def _fields():
    """返回一组覆盖主要类型的字段定义。"""
    return [
        {'name': 'f_1', 'display_name': '姓名', 'field_type': 'text'},
        {'name': 'f_2', 'display_name': '备注', 'field_type': 'textarea'},
        {'name': 'f_3', 'display_name': '年龄', 'field_type': 'int'},
        {'name': 'f_4', 'display_name': '分数', 'field_type': 'decimal'},
        {'name': 'f_5', 'display_name': '生日', 'field_type': 'date'},
        {'name': 'f_6', 'display_name': '登记时间', 'field_type': 'datetime'},
        {'name': 'f_7', 'display_name': '是否有效', 'field_type': 'bool'},
        {'name': 'f_8', 'display_name': '类别', 'field_type': 'select'},
        {'name': 'f_9', 'display_name': '附件', 'field_type': 'attachment'},
    ]


def test_generate_physical_name_format():
    """物理表名固定为 t_ + 8 位小写十六进制。"""
    name = generate_physical_name()
    assert validate_physical_name(name) == name
    assert len(name) == 10


def test_reject_invalid_identifiers():
    """非法表名与列名必须拒绝，防止 SQL 注入。"""
    with pytest.raises(ApiError):
        validate_physical_name('t_zzzzzzzz')
    with pytest.raises(ApiError):
        validate_physical_name('users; DROP TABLE users')
    with pytest.raises(ApiError):
        validate_column_name('f_1; DROP TABLE x')
    assert validate_column_name('f_12') == 'f_12'


def test_physical_type_mapping():
    """字段类型到 MySQL 类型的映射与规格一致。"""
    assert physical_type_for('text') == 'VARCHAR(255)'
    assert physical_type_for('int') == 'BIGINT'
    with pytest.raises(ApiError):
        physical_type_for('attachment')


def test_create_physical_table_with_system_columns(app, db_session):
    """建表后包含系统列，且附件字段不建物理列。"""
    engine = db.get_engine(bind='data')
    name = generate_physical_name()
    create_physical_table(engine, name, _fields())

    with engine.connect() as connection:
        columns = {
            row[0]
            for row in connection.execute(text(f'SHOW COLUMNS FROM `{name}`'))
        }
    assert {'id', '_version', '_created_by', '_created_at',
            '_updated_by', '_updated_at'} <= columns
    assert 'f_1' in columns
    assert 'f_9' not in columns
    drop_physical_table(engine, name)


def test_add_column_keeps_existing_data(app, db_session):
    """加列后旧数据保留，新列为 NULL。"""
    engine = db.get_engine(bind='data')
    name = generate_physical_name()
    create_physical_table(engine, name, _fields()[:1])
    with engine.begin() as connection:
        connection.execute(text(
            f'INSERT INTO `{name}` (`f_1`, `_version`) VALUES (:v, 0)'
        ), {'v': '张三'})

    add_physical_column(engine, name, {
        'name': 'f_10', 'display_name': '新列', 'field_type': 'int',
    })
    with engine.connect() as connection:
        row = connection.execute(text(
            f'SELECT `f_1`, `f_10` FROM `{name}`'
        )).one()
    assert row[0] == '张三'
    assert row[1] is None
    drop_physical_table(engine, name)


def test_drop_physical_table_is_idempotent(app, db_session):
    """删除不存在的物理表不报错。"""
    engine = db.get_engine(bind='data')
    name = generate_physical_name()
    drop_physical_table(engine, name)


def test_create_physical_table_writes_chinese_comments(app, db_session):
    """建表时写入表级与字段级中文备注。"""
    engine = db.get_engine(bind='data')
    name = generate_physical_name()
    create_physical_table(engine, name, _fields())

    with engine.connect() as connection:
        table_comment = connection.execute(text(
            "SELECT table_comment FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = :name"
        ), {'name': name}).scalar_one()
        comments = dict(connection.execute(text(
            "SELECT column_name, column_comment FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :name"
        ), {'name': name}).all())

    assert table_comment == '资料表数据'
    assert comments['f_1'] == '姓名'
    assert comments['f_3'] == '年龄'
    assert comments['_version'] == '乐观锁版本号'
    drop_physical_table(engine, name)


def test_update_column_comment_follows_display_name(app, db_session):
    """改字段显示名后，物理列 COMMENT 同步更新。"""
    from backend.services.table_schema import update_column_comment

    engine = db.get_engine(bind='data')
    name = generate_physical_name()
    create_physical_table(engine, name, _fields()[:1])

    update_column_comment(engine, name, {
        'name': 'f_1', 'display_name': '姓名（新）', 'field_type': 'text',
    })

    with engine.connect() as connection:
        comment = connection.execute(text(
            "SELECT column_comment FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :name "
            "AND column_name = 'f_1'"
        ), {'name': name}).scalar_one()

    assert comment == '姓名（新）'
    drop_physical_table(engine, name)
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_schema.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.models.table_meta'`。

- [x] **Step 3: 实现模型**

`backend/models/table_meta.py`：

```python
"""资料表元数据与字段模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)

from ..extensions import db


class TableMeta(db.Model):
    """一张资料表的元数据，与 nodes 一一对应。"""

    __tablename__ = 'table_meta'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='资料表元数据主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,
        comment='对应的 table 类型节点 ID',
    )
    physical_name = Column(
        String(32), nullable=False, unique=True,
        comment='物理表名，t_ + 8 位十六进制，建后不变',
    )
    description = Column(Text, nullable=True, comment='表说明')
    row_count = Column(Integer, nullable=False, default=0, comment='冗余行数统计')
    version = Column(Integer, nullable=False, default=0, comment='结构版本号，用于结构并发控制')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    fields = db.relationship(
        'TableField',
        backref='table_meta',
        lazy='select',
        cascade='all, delete-orphan',
        order_by='TableField.sort_order',
    )
    node = db.relationship('Node', lazy='joined', foreign_keys=[node_id])

    __table_args__ = ({'comment': '资料表元数据表'},)

    def __repr__(self):
        return f"<TableMeta {self.id} {self.physical_name}>"


class TableField(db.Model):
    """资料表字段定义。"""

    __tablename__ = 'table_fields'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='字段主键')
    table_meta_id = Column(
        BigInteger,
        ForeignKey('table_meta.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='所属资料表元数据 ID',
    )
    name = Column(String(16), nullable=False, comment='物理列名，f_ + 序号，不复用')
    display_name = Column(String(100), nullable=False, comment='字段显示名')
    field_type = Column(
        Enum(
            'text', 'textarea', 'int', 'decimal', 'date',
            'datetime', 'bool', 'select', 'attachment',
            name='field_type',
        ),
        nullable=False,
        comment='字段类型，共 9 种',
    )
    is_required = Column(Boolean, nullable=False, default=False, comment='是否必填')
    default_value = Column(String(255), nullable=True, comment='默认值')
    options = Column(JSON, nullable=True, comment='下拉选项 JSON 数组')
    sort_order = Column(SmallInteger, nullable=False, default=0, comment='显示顺序')
    is_deleted = Column(Boolean, nullable=False, default=False, comment='是否软删除')
    deleted_at = Column(DateTime, nullable=True, comment='软删除时间')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        UniqueConstraint('table_meta_id', 'name', name='uq_table_field_name'),
        Index('ix_table_fields_meta_sort', 'table_meta_id', 'sort_order'),
        {'comment': '资料表字段定义表'},
    )

    def to_dict(self):
        """转为服务层与接口层通用的字段定义字典。"""
        return {
            'id': self.id,
            'name': self.name,
            'display_name': self.display_name,
            'field_type': self.field_type,
            'is_required': self.is_required,
            'default_value': self.default_value,
            'options': self.options or [],
            'sort_order': self.sort_order,
            'is_deleted': self.is_deleted,
        }
```

`backend/models/attachment.py`：

```python
"""附件清单模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
)

from ..extensions import db


class Attachment(db.Model):
    """行附件与文档附件的统一清单，文件本体在文件系统。"""

    __tablename__ = 'attachments'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='附件主键')
    scope = Column(
        Enum('row', 'document', name='attachment_scope'), nullable=False,
        comment='附件归属：row 表行 / document 文档',
    )
    table_meta_id = Column(
        BigInteger,
        ForeignKey('table_meta.id', ondelete='CASCADE'),
        nullable=True,
        comment='所属资料表元数据 ID（行附件）',
    )
    row_id = Column(BigInteger, nullable=True, comment='所属行主键（行附件）')
    field_id = Column(
        BigInteger,
        ForeignKey('table_fields.id', ondelete='CASCADE'),
        nullable=True,
        comment='所属附件字段 ID',
    )
    document_version_id = Column(
        BigInteger, nullable=True, comment='所属文档版本 ID（文档附件）'
    )
    filename = Column(String(255), nullable=False, comment='原始文件名')
    stored_name = Column(
        String(255), nullable=False, comment='相对 UPLOAD_FOLDER 的存储路径'
    )
    size = Column(BigInteger, nullable=False, default=0, comment='文件字节数')
    mime = Column(String(100), nullable=True, comment='MIME 类型')
    uploaded_by = Column(BigInteger, nullable=True, comment='上传人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='上传时间')

    __table_args__ = (
        Index('ix_attachment_row', 'table_meta_id', 'row_id', 'field_id'),
        Index('ix_attachment_document', 'document_version_id'),
        {'comment': '附件清单表'},
    )

    def to_dict(self):
        """返回附件接口结构。"""
        return {
            'id': self.id,
            'filename': self.filename,
            'size': self.size,
            'mime': self.mime,
            'field_id': self.field_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
```

`backend/models/__init__.py` 追加：

```python
from .table_meta import TableMeta, TableField
from .attachment import Attachment

__all__ += ['TableMeta', 'TableField', 'Attachment']
```

- [x] **Step 4: 实现标识符校验**

`backend/utils/identifiers.py`：

```python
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
```

- [x] **Step 5: 实现物理表 DDL 服务**

`backend/services/table_schema.py`：

```python
"""物理表 DDL：建表、加列、删表。"""

from sqlalchemy import text

from ..errors import ApiError
from ..utils.identifiers import validate_column_name, validate_physical_name
from .field_types import get_field_type

SYSTEM_COLUMNS_SQL = """
  `id` BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '行主键',
  `_version` INT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
  `_created_by` BIGINT NULL COMMENT '创建人用户 ID',
  `_created_at` DATETIME NULL COMMENT '创建时间',
  `_updated_by` BIGINT NULL COMMENT '最后修改人用户 ID',
  `_updated_at` DATETIME NULL COMMENT '最后修改时间'
"""


def physical_type_for(field_type):
    """
    返回字段类型对应的 MySQL 列类型。

    Args:
        field_type: 字段类型标识。

    Returns:
        str: MySQL 类型。
    """
    definition = get_field_type(field_type)
    if definition.ddl() is None:
        raise ApiError('附件字段不创建物理列')
    return definition.ddl()


def _column_sql(field):
    """生成单个业务列的 DDL 片段。"""
    name = validate_column_name(field['name'])
    column_type = physical_type_for(field['field_type'])
    display_name = (field.get('display_name') or name).replace("'", "''")
    return f"`{name}` {column_type} NULL COMMENT '{display_name}'"


def create_physical_table(engine, physical_name, fields):
    """
    创建资料表物理表。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        fields: 字段定义列表。
    """
    validate_physical_name(physical_name)
    columns = [_column_sql(field) for field in fields if field['field_type'] != 'attachment']
    body = ',\n'.join(columns + [SYSTEM_COLUMNS_SQL])
    sql = (
        f"CREATE TABLE IF NOT EXISTS `{physical_name}` (\n"
        f"{body}\n"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci"
        " COMMENT='资料表数据'"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def add_physical_column(engine, physical_name, field):
    """
    给物理表追加一列。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        field: 字段定义。
    """
    validate_physical_name(physical_name)
    if field['field_type'] == 'attachment':
        return
    sql = (
        f"ALTER TABLE `{physical_name}` "
        f"ADD COLUMN {_column_sql(field)}"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def update_column_comment(engine, physical_name, field):
    """
    同步物理列的 COMMENT 与字段显示名。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
        field: 字段定义，需含 name、field_type、display_name。
    """
    validate_physical_name(physical_name)
    if field['field_type'] == 'attachment':
        return
    column_type = physical_type_for(field['field_type'])
    display_name = (field.get('display_name') or field['name']).replace("'", "''")
    sql = (
        f"ALTER TABLE `{physical_name}` "
        f"MODIFY COLUMN `{field['name']}` {column_type} NULL "
        f"COMMENT '{display_name}'"
    )
    with engine.begin() as connection:
        connection.execute(text(sql))


def drop_physical_table(engine, physical_name):
    """
    删除物理表，表不存在时不报错。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。
    """
    validate_physical_name(physical_name)
    with engine.begin() as connection:
        connection.execute(text(f"DROP TABLE IF EXISTS `{physical_name}`"))


def physical_table_exists(engine, physical_name):
    """
    判断物理表是否存在。

    Args:
        engine: ds_data 库的 SQLAlchemy engine。
        physical_name: 物理表名。

    Returns:
        bool: 是否存在。
    """
    validate_physical_name(physical_name)
    from sqlalchemy import inspect

    return physical_name in inspect(engine).get_table_names()
```

- [x] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_schema.py -v
```

预期：8 passed。

- [x] **Step 7: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 3: 建表服务与表结构演进

**Files:**
- Create: `backend/services/tables.py`
- Create: `tests/test_tables.py`

**Interfaces:**
- Consumes: `create_node(user, parent_id, node_type, name)`、`effective_permission`、`create_physical_table`、`add_physical_column`
- Produces: `create_table(user, parent_id, display_name, description, fields) -> TableMeta`
- Produces: `get_table_meta(table_id, user, required='view') -> TableMeta`
- Produces: `update_table_structure(user, table_id, payload) -> TableMeta`
- Produces: `next_field_name(table_meta) -> str`
- Produces: `active_fields(table_meta) -> list[dict]`

- [x] **Step 1: 写失败的建表测试**

`tests/test_tables.py`：

```python
"""建表、字段命名、结构演进测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.node import Node
from backend.models.table_meta import TableField, TableMeta
from backend.services.tables import (
    active_fields,
    create_table,
    get_table_meta,
    next_field_name,
    update_table_structure,
)
from tests.helpers import create_node, grant


def _fields():
    """返回字段设计器的典型输入。"""
    return [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '备注', 'field_type': 'textarea'},
        {'display_name': '年龄', 'field_type': 'int'},
    ]


def test_create_table_creates_node_meta_and_physical_table(
    app, db_session, make_user
):
    """建表同时产生 table 节点、元数据、字段与物理表。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '基础信息', _fields())

    assert meta.physical_name.startswith('t_')
    node = db_session.get(Node, meta.node_id)
    assert node.node_type == 'table'
    assert node.name == '人员表'
    assert [field.name for field in meta.fields] == ['f_1', 'f_2', 'f_3']

    engine = db.get_engine(bind='data')
    from sqlalchemy import inspect

    assert meta.physical_name in inspect(engine).get_table_names()


def test_create_table_requires_manage_on_parent(db_session, make_user):
    """父分类没有 manage 权限时拒绝建表。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    grant(db_session, parent, user.id, 'edit')

    with pytest.raises(ApiError) as exc:
        create_table(user, parent.id, '人员表', '', _fields())

    assert exc.value.status_code == 403


def test_create_table_rejects_empty_and_attachment_only(db_session, make_user):
    """至少需要一个非附件字段。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')

    with pytest.raises(ApiError):
        create_table(admin, parent.id, '空表', '', [])
    with pytest.raises(ApiError):
        create_table(admin, parent.id, '附件表', '', [
            {'display_name': '附件', 'field_type': 'attachment'},
        ])


def test_create_table_rolls_back_on_physical_failure(
    app, db_session, make_user, monkeypatch
):
    """物理表创建失败时元数据不得残留。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')

    def boom(*args, **kwargs):
        """模拟物理建表失败。"""
        raise RuntimeError('ddl failed')

    monkeypatch.setattr('backend.services.tables.create_physical_table', boom)
    with pytest.raises(RuntimeError):
        create_table(admin, parent.id, '人员表', '', _fields())

    db_session.expire_all()
    assert TableMeta.query.count() == 0
    assert Node.query.filter_by(node_type='table').count() == 0


def test_next_field_name_never_reuses_deleted_number(app, db_session, make_user):
    """新增字段的物理列名不复用已删除序号。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    assert next_field_name(meta) == 'f_4'
    meta.fields[0].is_deleted = True
    db_session.flush()
    db_session.expire(meta, ['fields'])
    assert next_field_name(meta) == 'f_4'


def test_add_field_extends_physical_table(app, db_session, make_user):
    """加字段后元数据与物理列同时增加。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())
    original_version = meta.version

    updated = update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '部门', 'field_type': 'select',
                        'options': ['甲部', '乙部']}],
    })
    db_session.expire_all()

    fields = active_fields(db_session.get(TableMeta, meta.id))
    assert fields[-1]['name'] == 'f_4'
    assert fields[-1]['field_type'] == 'select'
    assert updated.version == original_version + 1


def test_structure_update_rejects_stale_version(db_session, make_user):
    """结构版本不一致返回 409。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    with pytest.raises(ApiError) as exc:
        update_table_structure(admin, meta.id, {
            'version': meta.version + 5,
            'add_fields': [{'display_name': '部门', 'field_type': 'text'}],
        })

    assert exc.value.status_code == 409


def test_soft_delete_field_hides_but_keeps_column(app, db_session, make_user):
    """软删字段只隐藏界面，物理列保留。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())
    field = meta.fields[0]

    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'delete_field_ids': [field.id],
    })
    db_session.expire_all()

    names = [item['name'] for item in active_fields(db_session.get(TableMeta, meta.id))]
    assert 'f_1' not in names
    engine = db.get_engine(bind='data')
    from sqlalchemy import text

    with engine.connect() as connection:
        columns = {
            row[0] for row in connection.execute(
                text(f'SHOW COLUMNS FROM `{meta.physical_name}`')
            )
        }
    assert 'f_1' in columns


def test_lossy_type_change_is_rejected(db_session, make_user):
    """小数改整数属于有损转换，必须拒绝。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '分数', 'field_type': 'decimal'},
    ])

    with pytest.raises(ApiError) as exc:
        update_table_structure(admin, meta.id, {
            'version': meta.version,
            'change_fields': [{
                'id': meta.fields[0].id,
                'field_type': 'int',
            }],
        })

    assert exc.value.status_code == 400
    assert '有损' in exc.value.message


def test_safe_type_change_is_applied(app, db_session, make_user):
    """整数改小数属于无损转换，可以执行。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '数量', 'field_type': 'int'},
    ])

    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'change_fields': [{
            'id': meta.fields[0].id,
            'field_type': 'decimal',
        }],
    })
    db_session.expire_all()

    field = db_session.get(TableField, meta.fields[0].id)
    assert field.field_type == 'decimal'


def test_get_table_meta_enforces_permission(db_session, make_user):
    """无权限用户读取表元数据返回 403，保密表返回 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', _fields())

    with pytest.raises(ApiError) as exc:
        get_table_meta(meta.id, user, 'view')
    assert exc.value.status_code == 403

    node = db_session.get(Node, meta.node_id)
    node.is_confidential = True
    db_session.flush()
    with pytest.raises(ApiError) as exc:
        get_table_meta(meta.id, user, 'view')
    assert exc.value.status_code == 404
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_tables.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.tables'`。

- [x] **Step 3: 实现建表服务**

`backend/services/tables.py`：

```python
"""资料表：建表、元数据读取与结构演进。"""

from ..errors import ApiError
from ..extensions import db
from ..models.node import NODE_TABLE, Node
from ..models.table_meta import TableField, TableMeta
from ..utils.identifiers import generate_physical_name
from .acl import effective_permission, is_hidden_by_confidential, permission_at_least
from .field_types import FIELD_TYPES
from .nodes import create_node, get_node
from .table_schema import (
    add_physical_column,
    create_physical_table,
    update_column_comment,
)

LOSSY_TRANSITIONS = {
    ('text', 'int'), ('text', 'decimal'), ('text', 'date'), ('text', 'datetime'),
    ('text', 'bool'), ('textarea', 'text'), ('textarea', 'int'),
    ('textarea', 'decimal'), ('textarea', 'date'), ('textarea', 'datetime'),
    ('textarea', 'bool'), ('decimal', 'int'), ('datetime', 'date'),
    ('select', 'int'), ('select', 'decimal'),
    ('int', 'bool'), ('bool', 'int'), ('bool', 'decimal'),
}


def _data_engine():
    """返回 ds_data 库的 engine。"""
    return db.get_engine(bind='data')


def _normalize_field_payload(payload, index):
    """校验并补全单个字段设计器输入。"""
    display_name = (payload.get('display_name') or '').strip()
    if not display_name:
        raise ApiError(f'第 {index + 1} 个字段缺少显示名')
    if len(display_name) > 100:
        raise ApiError(f'字段显示名过长：{display_name}')
    field_type = payload.get('field_type')
    if field_type not in FIELD_TYPES:
        raise ApiError(f'字段类型不合法：{field_type}')
    options = payload.get('options') or []
    if field_type == 'select':
        options = [str(item).strip() for item in options if str(item).strip()]
        if not options:
            raise ApiError(f'下拉字段“{display_name}”至少需要一个选项')
        if len(options) > 64:
            raise ApiError(f'下拉字段“{display_name}”选项过多')
    else:
        options = []
    return {
        'display_name': display_name,
        'field_type': field_type,
        'is_required': bool(payload.get('is_required', False)),
        'default_value': payload.get('default_value'),
        'options': options,
    }


def create_table(user, parent_id, display_name, description, fields):
    """
    在指定分类下创建资料表。

    Args:
        user: 操作人。
        parent_id: 父分类节点 ID。
        display_name: 表显示名，全库唯一。
        description: 表说明。
        fields: 字段设计器输入列表。

    Returns:
        TableMeta: 已建好的表元数据。
    """
    normalized = [_normalize_field_payload(item, index)
                  for index, item in enumerate(fields or [])]
    if not normalized:
        raise ApiError('至少需要一个字段')
    if all(item['field_type'] == 'attachment' for item in normalized):
        raise ApiError('至少需要一个非附件字段')

    if parent_id is None:
        raise ApiError('资料表必须建在分类下', 400)
    parent = get_node(parent_id)
    if not permission_at_least(effective_permission(user, parent), 'manage'):
        raise ApiError('没有在该分类下建表的权限', 403)

    physical_name = generate_physical_name()
    node = create_node(user, parent_id, NODE_TABLE, display_name)
    meta = TableMeta(
        node_id=node.id,
        physical_name=physical_name,
        description=(description or '').strip() or None,
        row_count=0,
        version=0,
    )
    db.session.add(meta)
    db.session.flush()

    field_dicts = []
    for index, item in enumerate(normalized, start=1):
        field = TableField(
            name=f'f_{index}',
            display_name=item['display_name'],
            field_type=item['field_type'],
            is_required=item['is_required'],
            default_value=item['default_value'],
            options=item['options'],
            sort_order=index,
        )
        meta.fields.append(field)
        field_dicts.append({
            'name': field.name,
            'display_name': field.display_name,
            'field_type': field.field_type,
            'is_required': field.is_required,
            'options': field.options,
        })

    try:
        create_physical_table(_data_engine(), physical_name, field_dicts)
    except Exception:
        db.session.rollback()
        raise
    db.session.flush()
    return meta


def get_table_meta(table_id, user, required='view'):
    """
    读取表元数据并校验权限。

    Args:
        table_id: table_meta 主键。
        user: 当前用户。
        required: 要求的最低权限。

    Returns:
        TableMeta: 表元数据。
    """
    meta = db.session.get(TableMeta, table_id)
    if meta is None:
        raise ApiError('资料表不存在', 404)
    node = db.session.get(Node, meta.node_id)
    if node is None or node.deleted_at is not None:
        raise ApiError('资料表不存在', 404)
    permission = effective_permission(user, node)
    if permission is None:
        if is_hidden_by_confidential(node):
            raise ApiError('资料表不存在', 404)
        raise ApiError('没有访问该资料表的权限', 403)
    if not permission_at_least(permission, required):
        raise ApiError('没有执行该操作的权限', 403)
    return meta


def active_fields(table_meta):
    """
    返回未删除字段的定义列表。

    Args:
        table_meta: TableMeta 对象。

    Returns:
        list[dict]: 按排序号排列的字段定义。
    """
    return [
        field.to_dict()
        for field in sorted(table_meta.fields, key=lambda item: item.sort_order)
        if not field.is_deleted
    ]


def next_field_name(table_meta):
    """
    计算下一个字段物理列名，含已软删字段的序号。

    Args:
        table_meta: TableMeta 对象。

    Returns:
        str: 形如 f_4 的新列名。
    """
    numbers = [
        int(field.name.split('_')[1])
        for field in table_meta.fields
        if field.name.startswith('f_')
    ]
    return f'f_{(max(numbers) if numbers else 0) + 1}'


def _apply_type_change(field, new_type):
    """校验类型转换是否无损并执行 ALTER。"""
    if field.field_type == new_type:
        return
    if (field.field_type, new_type) in LOSSY_TRANSITIONS:
        raise ApiError(
            f'“{field.display_name}”从 {field.field_type} 改为 {new_type} 是有损转换，'
            '请新建字段后迁移',
            400,
        )
    allowed = {
        ('text', 'textarea'), ('int', 'decimal'), ('date', 'datetime'),
        ('int', 'text'), ('decimal', 'text'), ('bool', 'text'),
    }
    if (field.field_type, new_type) not in allowed:
        raise ApiError(
            f'不支持从 {field.field_type} 转换为 {new_type}',
            400,
        )
    column_type = FIELD_TYPES[new_type].ddl()
    display_name = (field.display_name or field.name).replace("'", "''")
    engine = _data_engine()
    from sqlalchemy import text

    with engine.begin() as connection:
        connection.execute(text(
            f"ALTER TABLE `{field.table_meta.physical_name}` "
            f"MODIFY COLUMN `{field.name}` {column_type} NULL "
            f"COMMENT '{display_name}'"
        ))
    field.field_type = new_type


def update_table_structure(user, table_id, payload):
    """
    修改表结构：加字段、改字段、软删字段、改显示名。

    Args:
        user: 操作人。
        table_id: table_meta 主键。
        payload: 含 version 与变更列表的字典。

    Returns:
        TableMeta: 更新后的表元数据。
    """
    meta = get_table_meta(table_id, user, 'manage')
    if int(payload.get('version', -1)) != meta.version:
        raise ApiError('表结构已被他人修改，请重新加载', 409)

    if 'display_name' in payload:
        new_name = (payload['display_name'] or '').strip()
        if not new_name:
            raise ApiError('表显示名不能为空')
        node = db.session.get(Node, meta.node_id)
        from .nodes import rename_node

        rename_node(user, node, new_name)
    if 'description' in payload:
        meta.description = (payload['description'] or '').strip() or None

    for field_id in payload.get('delete_field_ids') or []:
        field = db.session.get(TableField, int(field_id))
        if field is None or field.table_meta_id != meta.id or field.is_deleted:
            raise ApiError('待删除字段不存在', 404)
        field.is_deleted = True
        from datetime import datetime

        field.deleted_at = datetime.now()

    for item in payload.get('change_fields') or []:
        field = db.session.get(TableField, int(item['id']))
        if field is None or field.table_meta_id != meta.id or field.is_deleted:
            raise ApiError('待修改字段不存在', 404)
        if 'display_name' in item:
            new_display = (item['display_name'] or '').strip()
            if not new_display:
                raise ApiError('字段显示名不能为空')
            if new_display != field.display_name:
                field.display_name = new_display
                update_column_comment(_data_engine(), meta.physical_name, {
                    'name': field.name,
                    'display_name': field.display_name,
                    'field_type': field.field_type,
                })
        if 'is_required' in item:
            field.is_required = bool(item['is_required'])
        if 'options' in item and field.field_type == 'select':
            field.options = [str(value).strip() for value in item['options'] if str(value).strip()]
        if 'field_type' in item:
            _apply_type_change(field, item['field_type'])

    for item in payload.get('add_fields') or []:
        normalized = _normalize_field_payload(item, len(meta.fields))
        name = next_field_name(meta)
        field = TableField(
            name=name,
            display_name=normalized['display_name'],
            field_type=normalized['field_type'],
            is_required=normalized['is_required'],
            default_value=normalized['default_value'],
            options=normalized['options'],
            sort_order=len(meta.fields) + 1,
        )
        meta.fields.append(field)
        db.session.flush()
        add_physical_column(_data_engine(), meta.physical_name, {
            'name': field.name,
            'display_name': field.display_name,
            'field_type': field.field_type,
        })

    meta.version += 1
    db.session.flush()
    return meta
```

- [x] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_tables.py -v
```

预期：11 passed。

- [x] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 4: 行 CRUD、分页搜索与乐观锁

**Files:**
- Create: `backend/services/table_rows.py`
- Create: `tests/test_table_rows.py`

**Interfaces:**
- Consumes: `get_table_meta`、`active_fields`、`cast_value`
- Produces: `list_rows(meta, page=1, page_size=50, sort_by=None, sort_dir='asc', filters=None) -> tuple[list[dict], int]`
- Produces: `get_row(meta, row_id) -> dict`
- Produces: `create_row(meta, user, values) -> dict`
- Produces: `update_row(meta, user, row_id, values, version, force=False) -> dict`
- Produces: `delete_row(meta, user, row_id) -> None`
- Produces: `register_row_delete_hook(handler)`
- Produces: `recount_rows(meta) -> int`

- [ ] **Step 1: 写失败的行操作测试**

`tests/test_table_rows.py`：

```python
"""行增删改查、搜索、排序与乐观锁测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.services.table_rows import (
    create_row,
    delete_row,
    get_row,
    list_rows,
    register_row_delete_hook,
    update_row,
)
from backend.services.tables import create_table
from tests.helpers import create_node


@pytest.fixture()
def table(app, db_session, make_user):
    """构造一张含文本、整数、小数、日期、布尔、下拉的表。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '分数', 'field_type': 'decimal'},
        {'display_name': '生日', 'field_type': 'date'},
        {'display_name': '在职', 'field_type': 'bool'},
        {'display_name': '类别', 'field_type': 'select', 'options': ['甲', '乙']},
    ])
    db_session.commit()
    return meta


def _values(**overrides):
    """构造一行合法数据。"""
    values = {
        'f_1': '张三',
        'f_2': '30',
        'f_3': '95.5',
        'f_4': '2020-01-02',
        'f_5': '是',
        'f_6': '甲',
    }
    values.update(overrides)
    return values


def test_create_row_returns_id_and_version(db_session, make_user, table):
    """新增行返回主键、版本号与规范化后的值。"""
    admin = make_user('admin', role='admin')

    row = create_row(table, admin, _values())
    db_session.commit()

    assert row['id'] > 0
    assert row['_version'] == 0
    assert row['f_2'] == 30
    assert row['f_3'] == '95.5000'
    assert row['f_4'] == '2020-01-02'
    assert row['f_5'] is True


def test_create_row_validates_required_and_select(db_session, make_user, table):
    """必填为空或下拉越界时拒绝写入。"""
    admin = make_user('admin', role='admin')

    with pytest.raises(ApiError) as exc:
        create_row(table, admin, _values(f_1='  '))
    assert '必填' in exc.value.message

    with pytest.raises(ApiError) as exc:
        create_row(table, admin, _values(f_6='丙'))
    assert '选项' in exc.value.message


def test_create_row_updates_row_count(db_session, make_user, table):
    """新增与删除行同步维护 row_count。"""
    from backend.models.table_meta import TableMeta

    admin = make_user('admin', role='admin')
    create_row(table, admin, _values())
    create_row(table, admin, _values(f_1='李四'))
    db_session.commit()
    db_session.expire_all()
    table = db_session.get(TableMeta, table.id)
    assert table.row_count == 2

    first = list_rows(table)[0][0]
    delete_row(table, admin, first['id'])
    db_session.commit()
    db_session.expire_all()
    table = db_session.get(TableMeta, table.id)
    assert table.row_count == 1


def test_update_row_bumps_version(db_session, make_user, table):
    """更新成功后版本号加一。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()

    updated = update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    assert updated['f_1'] == '张三丰'
    assert updated['_version'] == 1


def test_update_row_detects_conflict(db_session, make_user, table):
    """版本不一致返回 409 并带冲突详情。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        update_row(table, admin, row['id'], {'f_1': '覆盖'}, row['_version'])

    assert exc.value.status_code == 409
    assert exc.value.detail['conflict']['username'] == 'admin'
    assert exc.value.detail['conflict']['version'] == 1


def test_update_row_force_overwrites(db_session, make_user, table):
    """force=True 时忽略版本并继续加一。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    update_row(table, admin, row['id'], {'f_1': '张三丰'}, row['_version'])
    db_session.commit()

    forced = update_row(
        table, admin, row['id'], {'f_1': '覆盖'}, row['_version'], force=True
    )
    db_session.commit()

    assert forced['f_1'] == '覆盖'
    assert forced['_version'] == 2


def test_list_rows_pagination_and_total(db_session, make_user, table):
    """分页返回当前页数据与总数。"""
    admin = make_user('admin', role='admin')
    for index in range(7):
        create_row(table, admin, _values(f_1=f'人员{index}'))
    db_session.commit()

    items, total = list_rows(table, page=2, page_size=3)

    assert total == 7
    assert len(items) == 3


def test_list_rows_search_text_and_select(db_session, make_user, table):
    """关键词在文本与下拉字段内做 LIKE 匹配。"""
    admin = make_user('admin', role='admin')
    create_row(table, admin, _values(f_1='张三'))
    create_row(table, admin, _values(f_1='李四', f_6='乙'))
    db_session.commit()

    items, total = list_rows(table, filters={'f_1': '张'})
    assert total == 1
    assert items[0]['f_1'] == '张三'

    items, total = list_rows(table, filters={'f_6': '乙'})
    assert total == 1
    assert items[0]['f_1'] == '李四'


def test_list_rows_rejects_unknown_sort_field(db_session, make_user, table):
    """排序字段必须来自白名单。"""
    with pytest.raises(ApiError):
        list_rows(table, sort_by='id; DROP TABLE x')


def test_delete_row_removes_physical_row(db_session, make_user, table):
    """删除行后物理记录不存在。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()

    delete_row(table, admin, row['id'])
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        get_row(table, row['id'])
    assert exc.value.status_code == 404


def test_delete_row_runs_registered_hooks(db_session, make_user, table):
    """删除行时触发附件清理钩子。"""
    admin = make_user('admin', role='admin')
    row = create_row(table, admin, _values())
    db_session.commit()
    seen = []

    def hook(meta, row_id):
        """记录被清理的行。"""
        seen.append((meta.id, row_id))

    register_row_delete_hook(hook)
    delete_row(table, admin, row['id'])
    db_session.commit()

    assert seen == [(table.id, row['id'])]


def test_recount_rows_repairs_denormalized_count(db_session, make_user, table):
    """recount_rows 修正不一致的 row_count。"""
    from backend.services.table_rows import recount_rows

    admin = make_user('admin', role='admin')
    create_row(table, admin, _values())
    db_session.commit()
    table.row_count = 99
    db_session.flush()

    assert recount_rows(table) == 1
    assert table.row_count == 1
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_rows.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.table_rows'`。

- [ ] **Step 3: 实现行服务**

`backend/services/table_rows.py`：

```python
"""资料表行 CRUD：原生 SQL、分页搜索、乐观锁。"""

from datetime import datetime

from sqlalchemy import text

from ..errors import ApiError
from ..extensions import db
from ..models.user import User
from ..utils.identifiers import validate_column_name, validate_physical_name
from .field_types import FieldValueError, cast_value, serialize_value
from .tables import active_fields

SYSTEM_COLUMNS = ('id', '_version', '_created_by', '_created_at', '_updated_by', '_updated_at')
ROW_DELETE_HOOKS = []
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


def register_row_delete_hook(handler):
    """
    注册行删除后的清理钩子，用于附件等关联资源。

    Args:
        handler: 接收 (table_meta, row_id) 的可调用对象。
    """
    if handler not in ROW_DELETE_HOOKS:
        ROW_DELETE_HOOKS.append(handler)


def _data_engine():
    """返回 ds_data 库的 engine。"""
    return db.get_engine(bind='data')


def _field_map(meta):
    """返回物理列名到字段定义的映射。"""
    return {item['name']: item for item in active_fields(meta)}


def _coerce_values(meta, values):
    """
    校验并转换提交值。

    Args:
        meta: 表元数据。
        values: 前端提交的字段字典。

    Returns:
        dict: 物理列名到数据库值的映射。
    """
    fields = _field_map(meta)
    unknown = set(values) - set(fields)
    if unknown:
        raise ApiError(f'未知字段：{", ".join(sorted(unknown))}')

    result = {}
    for name, field in fields.items():
        if field['field_type'] == 'attachment':
            continue
        if name not in values:
            continue
        try:
            result[name] = cast_value(field, values[name])
        except FieldValueError as exc:
            raise ApiError(f'“{field["display_name"]}”：{exc}', 400)
    return result


def _attachment_map(meta, row_ids):
    """
    批量读取多行的附件清单，避免逐行查询。

    Args:
        meta: 表元数据。
        row_ids: 行主键列表。

    Returns:
        dict[tuple[int, int], list[dict]]: (行 ID, 字段 ID) 到附件列表。
    """
    from ..models.attachment import Attachment

    if not row_ids:
        return {}
    rows = Attachment.query.filter(
        Attachment.scope == 'row',
        Attachment.table_meta_id == meta.id,
        Attachment.row_id.in_(list(row_ids)),
    ).order_by(Attachment.id.asc()).all()
    grouped = {}
    for item in rows:
        grouped.setdefault((item.row_id, item.field_id), []).append(item.to_dict())
    return grouped


def _row_to_dict(meta, row, attachments=None):
    """
    把原生查询结果转为接口结构。

    Args:
        meta: 表元数据。
        row: SQLAlchemy RowMapping。
        attachments: 可选的附件映射，缺省时附件字段为空列表。

    Returns:
        dict: 含系统列与业务字段的字典。
    """
    fields = _field_map(meta)
    payload = {
        'id': row['id'],
        '_version': row['_version'],
        '_created_by': row['_created_by'],
        '_created_at': serialize_value(row['_created_at']),
        '_updated_by': row['_updated_by'],
        '_updated_at': serialize_value(row['_updated_at']),
    }
    for name, field in fields.items():
        if field['field_type'] == 'attachment':
            payload[name] = (attachments or {}).get((row['id'], field['id']), [])
            continue
        payload[name] = serialize_field_value(field, row[name])
    return payload


def serialize_field_value(field, value):
    """
    按字段类型序列化单个值，供行序列化、导入去重与导出一致使用。

    Args:
        field: 字段定义字典。
        value: 数据库原生值或已转换值。

    Returns:
        object: 可比较、可 JSON 序列化的值。
    """
    if value is None:
        return None
    if field['field_type'] == 'bool':
        return bool(value)
    if field['field_type'] == 'decimal':
        return f'{value:.4f}'
    return serialize_value(value)


def _select_columns(meta):
    """生成安全的查询列清单。"""
    names = ['id', '_version', '_created_by', '_created_at', '_updated_by', '_updated_at']
    names.extend(_field_map(meta).keys())
    for name in names:
        if name not in SYSTEM_COLUMNS:
            validate_column_name(name)
    return ', '.join(f'`{name}`' for name in names)


def _build_filters(meta, filters):
    """
    构造搜索条件与参数。

    Args:
        meta: 表元数据。
        filters: 字段名到关键词的映射。

    Returns:
        tuple[str, dict]: WHERE 片段与参数。
    """
    fields = _field_map(meta)
    clauses = []
    params = {}
    for index, (name, keyword) in enumerate((filters or {}).items()):
        if name not in fields:
            raise ApiError(f'不支持的筛选字段：{name}')
        if fields[name]['field_type'] not in ('text', 'textarea', 'select'):
            raise ApiError(f'字段“{fields[name]["display_name"]}”不支持文本搜索')
        validate_column_name(name)
        key = f'kw_{index}'
        clauses.append(f'`{name}` LIKE :{key}')
        params[key] = f'%{keyword}%'
    return (' AND '.join(clauses), params)


def list_rows(meta, page=1, page_size=DEFAULT_PAGE_SIZE, sort_by=None,
              sort_dir='asc', filters=None):
    """
    分页查询行。

    Args:
        meta: 表元数据。
        page: 页码，从 1 开始。
        page_size: 每页条数，最大 200。
        sort_by: 排序列名，缺省按 id。
        sort_dir: asc 或 desc。
        filters: 字段关键词筛选。

    Returns:
        tuple[list[dict], int]: 当前页数据与总数。
    """
    validate_physical_name(meta.physical_name)
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or DEFAULT_PAGE_SIZE), 1), MAX_PAGE_SIZE)

    sort_by = sort_by or 'id'
    if sort_by not in SYSTEM_COLUMNS:
        validate_column_name(sort_by)
        if sort_by not in _field_map(meta):
            raise ApiError(f'不支持的排序字段：{sort_by}')
    direction = 'DESC' if str(sort_dir).lower() == 'desc' else 'ASC'

    where_sql, params = _build_filters(meta, filters)
    where_clause = f'WHERE {where_sql}' if where_sql else ''
    table_name = meta.physical_name

    with _data_engine().connect() as connection:
        total = connection.execute(
            text(f'SELECT COUNT(*) FROM `{table_name}` {where_clause}'),
            params,
        ).scalar_one()
        rows = connection.execute(
            text(
                f'SELECT {_select_columns(meta)} FROM `{table_name}` '
                f'{where_clause} ORDER BY `{sort_by}` {direction}, `id` {direction} '
                'LIMIT :limit OFFSET :offset'
            ),
            {**params, 'limit': page_size, 'offset': (page - 1) * page_size},
        ).mappings().all()
    attachments = _attachment_map(meta, [row['id'] for row in rows])
    return [
        _row_to_dict(meta, row, attachments) for row in rows
    ], int(total)


def get_row(meta, row_id):
    """
    读取单行。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        dict: 行数据。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().connect() as connection:
        row = connection.execute(
            text(
                f'SELECT {_select_columns(meta)} FROM `{meta.physical_name}` '
                'WHERE `id` = :row_id'
            ),
            {'row_id': int(row_id)},
        ).mappings().first()
    if row is None:
        raise ApiError('记录不存在', 404)
    attachments = _attachment_map(meta, [row['id']])
    return _row_to_dict(meta, row, attachments)


def create_row(meta, user, values):
    """
    新增一行。

    Args:
        meta: 表元数据。
        user: 操作人。
        values: 业务字段值。

    Returns:
        dict: 新增后的行数据。
    """
    validate_physical_name(meta.physical_name)
    payload = _coerce_values(meta, values)
    fields = _field_map(meta)
    for name, field in fields.items():
        if field['is_required'] and field['field_type'] != 'attachment':
            if payload.get(name) in (None, ''):
                raise ApiError(f'“{field["display_name"]}”为必填', 400)

    now = datetime.now()
    columns = list(payload.keys()) + [
        '_version', '_created_by', '_created_at', '_updated_by', '_updated_at',
    ]
    params = dict(payload)
    params.update({
        '_version': 0,
        '_created_by': user.id,
        '_created_at': now,
        '_updated_by': user.id,
        '_updated_at': now,
    })
    placeholders = ', '.join(f':{name}' for name in columns)
    column_sql = ', '.join(f'`{name}`' for name in columns)

    with _data_engine().begin() as connection:
        result = connection.execute(
            text(
                f'INSERT INTO `{meta.physical_name}` ({column_sql}) '
                f'VALUES ({placeholders})'
            ),
            params,
        )
        row_id = result.lastrowid
    meta.row_count = (meta.row_count or 0) + 1
    db.session.flush()
    return get_row(meta, row_id)


def update_row(meta, user, row_id, values, version, force=False):
    """
    更新一行，默认使用乐观锁。

    Args:
        meta: 表元数据。
        user: 操作人。
        row_id: 行主键。
        values: 待更新字段。
        version: 客户端持有的版本号。
        force: 是否强制覆盖冲突。

    Returns:
        dict: 更新后的行数据。
    """
    validate_physical_name(meta.physical_name)
    payload = _coerce_values(meta, values)
    if not payload:
        raise ApiError('没有可更新的字段')

    assignments = ', '.join(f'`{name}` = :{name}' for name in payload)
    params = dict(payload)
    params.update({
        'row_id': int(row_id),
        'version': int(version),
        'updated_by': user.id,
        'updated_at': datetime.now(),
    })
    where_version = '' if force else 'AND `_version` = :version'

    with _data_engine().begin() as connection:
        result = connection.execute(
            text(
                f'UPDATE `{meta.physical_name}` SET {assignments}, '
                '`_version` = `_version` + 1, '
                '`_updated_by` = :updated_by, `_updated_at` = :updated_at '
                f'WHERE `id` = :row_id {where_version}'
            ),
            params,
        )
        affected = result.rowcount

    if affected == 0:
        current = get_row(meta, row_id)
        if force:
            raise ApiError('记录不存在', 404)
        user_id = current['_updated_by']
        actor = db.session.get(User, user_id) if user_id else None
        raise ApiError(
            f'该记录已被 {actor.username if actor else "他人"} 于 '
            f'{current["_updated_at"] or "未知时间"} 修改',
            409,
            detail={
                'conflict': {
                    'username': actor.username if actor else None,
                    'updated_at': current['_updated_at'],
                    'version': current['_version'],
                },
            },
        )
    return get_row(meta, row_id)


def delete_row(meta, user, row_id):
    """
    物理删除一行，并触发关联资源清理。

    Args:
        meta: 表元数据。
        user: 操作人。
        row_id: 行主键。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().begin() as connection:
        result = connection.execute(
            text(f'DELETE FROM `{meta.physical_name}` WHERE `id` = :row_id'),
            {'row_id': int(row_id)},
        )
        affected = result.rowcount
    if affected == 0:
        raise ApiError('记录不存在', 404)

    for handler in ROW_DELETE_HOOKS:
        handler(meta, int(row_id))
    meta.row_count = max((meta.row_count or 0) - 1, 0)
    db.session.flush()


def recount_rows(meta):
    """
    重新统计物理表行数并写回元数据。

    Args:
        meta: 表元数据。

    Returns:
        int: 实际行数。
    """
    validate_physical_name(meta.physical_name)
    with _data_engine().connect() as connection:
        total = connection.execute(
            text(f'SELECT COUNT(*) FROM `{meta.physical_name}`')
        ).scalar_one()
    meta.row_count = int(total)
    db.session.flush()
    return meta.row_count


def create_rows_bulk(meta, user, rows):
    """
    在单个数据库事务内批量新增行，供导入使用。

    Args:
        meta: 表元数据。
        user: 操作人。
        rows: 已校验的业务字段列表。

    Returns:
        int: 成功写入的行数。
    """
    validate_physical_name(meta.physical_name)
    fields = _field_map(meta)
    now = datetime.now()
    statements = []
    for values in rows:
        payload = _coerce_values(meta, values)
        for name, field in fields.items():
            if field['is_required'] and field['field_type'] != 'attachment':
                if payload.get(name) in (None, ''):
                    raise ApiError(f'“{field["display_name"]}”为必填', 400)
        params = dict(payload)
        params.update({
            '_version': 0,
            '_created_by': user.id,
            '_created_at': now,
            '_updated_by': user.id,
            '_updated_at': now,
        })
        columns = list(payload.keys()) + [
            '_version', '_created_by', '_created_at', '_updated_by', '_updated_at',
        ]
        statements.append((
            'INSERT INTO `{table}` ({columns}) VALUES ({values})'.format(
                table=meta.physical_name,
                columns=', '.join(f'`{name}`' for name in columns),
                values=', '.join(f':{name}' for name in columns),
            ),
            params,
        ))

    with _data_engine().begin() as connection:
        for sql, params in statements:
            connection.execute(text(sql), params)
    meta.row_count = (meta.row_count or 0) + len(rows)
    db.session.flush()
    return len(rows)
```

- [ ] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_rows.py -v
```

预期：12 passed。

- [ ] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---
### Task 5: 批量导入与类型推断

**Files:**
- Create: `backend/services/table_import.py`
- Create: `tests/test_table_import.py`

**Interfaces:**
- Consumes: `create_table`、`create_row`、`list_rows`、`active_fields`、`cast_value`
- Produces: `MAX_IMPORT_ROWS = 5000`
- Produces: `infer_columns(file_bytes, filename) -> list[dict]`
- Produces: `import_into_new_table(user, parent_id, display_name, file_bytes, filename, field_overrides=None) -> tuple[TableMeta, int]`
- Produces: `import_rows(meta, user, file_bytes, filename, allow_duplicates=False, commit=True) -> dict`
- Produces: `build_error_report(errors) -> bytes`

- [ ] **Step 1: 写失败的导入测试**

`tests/test_table_import.py`：

```python
"""Excel/CSV 导入、类型推断与错误报告测试。"""

from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from backend.errors import ApiError
from backend.services.table_import import (
    build_error_report,
    import_into_new_table,
    import_rows,
    infer_columns,
)
from backend.services.table_rows import list_rows
from backend.services.tables import create_table
from tests.helpers import create_node


def _xlsx(rows):
    """把二维列表写成 xlsx 字节。"""
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def table(app, db_session, make_user):
    """构造导入目标表。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '生日', 'field_type': 'date'},
    ])
    db_session.commit()
    return meta


def test_infer_columns_detects_types():
    """类型推断识别文本、整数、小数、日期、布尔。"""
    data = _xlsx([
        ['姓名', '年龄', '分数', '生日', '在职'],
        ['张三', 30, 95.5, '2020-01-02', '是'],
        ['李四', 28, 88.0, '2021-02-03', '否'],
    ])

    columns = infer_columns(data, 'demo.xlsx')

    assert [item['display_name'] for item in columns] == [
        '姓名', '年龄', '分数', '生日', '在职',
    ]
    assert [item['field_type'] for item in columns] == [
        'text', 'int', 'decimal', 'date', 'bool',
    ]


def test_infer_columns_falls_back_to_text():
    """混合列退化为单行文本。"""
    columns = infer_columns(_xlsx([['备注'], ['abc'], [123]]), 'demo.xlsx')
    assert columns[0]['field_type'] == 'text'


def test_infer_columns_rejects_empty_and_duplicate_headers():
    """空表头与重复表头必须拒绝。"""
    with pytest.raises(ApiError):
        infer_columns(_xlsx([['姓名', ''], ['a', 'b']]), 'demo.xlsx')
    with pytest.raises(ApiError) as exc:
        infer_columns(_xlsx([['姓名', '姓名'], ['a', 'b']]), 'demo.xlsx')
    assert '重复' in exc.value.message


def test_import_into_new_table_creates_table_and_rows(
    app, db_session, make_user
):
    """导入建表同时写入数据。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    data = _xlsx([['姓名', '年龄'], ['张三', 30], ['李四', 28]])

    meta, count = import_into_new_table(
        admin, parent.id, '导入表', data, 'demo.xlsx'
    )
    db_session.commit()

    assert count == 2
    items, total = list_rows(meta)
    assert total == 2
    assert items[0]['f_1'] == '张三'


def test_import_into_new_table_applies_overrides(app, db_session, make_user):
    """导入建表支持覆盖推断出的字段类型。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    data = _xlsx([['编号', '姓名'], ['001', '张三']])

    meta, _ = import_into_new_table(
        admin, parent.id, '覆盖表', data, 'demo.xlsx',
        field_overrides=[{'field_type': 'text'}, {'field_type': 'text'}],
    )
    db_session.commit()

    assert [field.field_type for field in meta.fields] == ['text', 'text']


def test_import_rows_is_all_or_nothing(app, db_session, make_user, table):
    """任意一行失败则整批回滚。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
        ['李四', 28, '2020-13-01'],
    ])

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    assert exc.value.status_code == 400
    assert exc.value.detail['errors'][0]['row'] == 3
    items, total = list_rows(table)
    assert total == 0


def test_import_rows_reports_row_column_reason(app, db_session, make_user, table):
    """错误报告包含行号、列名与原因。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 'abc', '2020-01-02'],
    ])

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    error = exc.value.detail['errors'][0]
    assert error['column'] == '年龄'
    assert '整数' in error['reason']


def test_import_rows_rejects_over_row_limit(app, db_session, make_user, table):
    """超过 5000 行直接拒绝。"""
    admin = make_user('admin', role='admin')
    rows = [['姓名', '年龄', '生日']]
    rows.extend([['张三', 30, '2020-01-02']] * 5001)

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, _xlsx(rows), 'demo.xlsx')

    assert exc.value.status_code == 400
    assert '5000' in exc.value.message


def test_import_rows_detects_duplicates_against_existing_rows(
    app, db_session, make_user, table
):
    """与表内已有行完全相同的记录会被统计。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
    ])
    import_rows(table, admin, data, 'demo.xlsx')
    db_session.commit()

    result = import_rows(table, admin, data, 'demo.xlsx', allow_duplicates=True)
    db_session.commit()

    assert result['duplicate_rows'] == 1
    assert result['imported'] == 1


def test_import_rows_can_abort_on_duplicates(app, db_session, make_user, table):
    """未确认重复时返回 409，不写入。"""
    admin = make_user('admin', role='admin')
    data = _xlsx([
        ['姓名', '年龄', '生日'],
        ['张三', 30, '2020-01-02'],
    ])
    import_rows(table, admin, data, 'demo.xlsx')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        import_rows(table, admin, data, 'demo.xlsx')

    assert exc.value.status_code == 409
    assert exc.value.detail['duplicate_rows'] == 1
    _, total = list_rows(table)
    assert total == 1


def test_build_error_report_marks_cells_red():
    """错误报告是可下载的 xlsx，错误单元格填充红色。"""
    errors = [{
        'row': 3,
        'column': '年龄',
        'reason': '必须是整数',
        'headers': ['姓名', '年龄'],
        'values': ['张三', 'abc'],
    }]

    workbook = load_workbook(BytesIO(build_error_report(errors)))
    sheet = workbook['导入数据']

    assert sheet.cell(row=1, column=1).value == '姓名'
    assert sheet.cell(row=3, column=2).value == 'abc'
    assert sheet.cell(row=3, column=2).fill.fgColor.rgb.endswith('FFC7CE')
    detail = workbook['错误明细']
    assert detail.cell(row=2, column=1).value == 3
    assert detail.cell(row=2, column=2).value == '年龄'
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_import.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.table_import'`。

- [ ] **Step 3: 实现导入服务**

`backend/services/table_import.py`：

```python
"""Excel/CSV 导入：类型推断、全有或全无写入、错误报告。"""

from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import PatternFill

from ..errors import ApiError
from ..extensions import db
from .field_types import FieldValueError, cast_value
from .table_rows import create_rows_bulk, list_rows, serialize_field_value
from .tables import active_fields, create_table

MAX_IMPORT_ROWS = 5000
MAX_SAMPLE_ROWS = 200
RED_FILL = PatternFill(
    start_color='FFFFC7CE', end_color='FFFFC7CE', fill_type='solid'
)


def _read_frame(file_bytes, filename):
    """
    把上传文件读成 DataFrame。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名，用于判断格式。

    Returns:
        pd.DataFrame: 表头已转字符串的数据。
    """
    name = (filename or '').lower()
    try:
        if name.endswith('.csv'):
            frame = pd.read_csv(BytesIO(file_bytes), dtype=object)
        elif name.endswith('.xlsx'):
            frame = pd.read_excel(BytesIO(file_bytes), dtype=object)
        else:
            raise ApiError('仅支持 .xlsx 与 .csv 文件')
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError(f'文件解析失败：{exc}', 400)

    frame.columns = [str(column).strip() for column in frame.columns]
    if any(not column or column.startswith('Unnamed') for column in frame.columns):
        raise ApiError('表头不能为空')
    if len(set(frame.columns)) != len(frame.columns):
        raise ApiError('表头存在重复列名')
    return frame.dropna(how='all').reset_index(drop=True)


def _detect_type(values):
    """
    根据样本值推断字段类型。

    Args:
        values: 样本值列表。

    Returns:
        str: 字段类型标识。
    """
    samples = [value for value in values if not pd.isna(value)]
    if not samples:
        return 'text'
    for field_type in ('int', 'decimal', 'date', 'datetime', 'bool'):
        matched = True
        for value in samples[:50]:
            try:
                cast_value(
                    {'field_type': field_type, 'is_required': False},
                    value,
                )
            except (FieldValueError, TypeError, ValueError):
                matched = False
                break
        if matched:
            return field_type
    return 'text'


def infer_columns(file_bytes, filename):
    """
    推断导入文件的列定义。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名。

    Returns:
        list[dict]: 每列含 display_name、field_type 与 sample_values。
    """
    frame = _read_frame(file_bytes, filename)
    if frame.empty:
        raise ApiError('文件没有数据行')
    columns = []
    for name in frame.columns:
        values = frame[name].head(MAX_SAMPLE_ROWS).tolist()
        columns.append({
            'display_name': name,
            'field_type': _detect_type(values),
            'sample_values': [
                str(value) for value in values[:5] if not pd.isna(value)
            ],
        })
    return columns


def import_into_new_table(user, parent_id, display_name, file_bytes, filename,
                          field_overrides=None):
    """
    从文件推断字段并建表，再导入数据。

    Args:
        user: 操作人。
        parent_id: 父分类 ID。
        display_name: 新表显示名。
        file_bytes: 文件字节。
        filename: 原始文件名。
        field_overrides: 与列顺序一致的字段类型覆盖。

    Returns:
        tuple[TableMeta, int]: 表元数据与导入行数。
    """
    columns = infer_columns(file_bytes, filename)
    overrides = field_overrides or []
    fields = []
    for index, column in enumerate(columns):
        override = overrides[index] if index < len(overrides) else {}
        fields.append({
            'display_name': override.get('display_name', column['display_name']),
            'field_type': override.get('field_type', column['field_type']),
            'is_required': bool(override.get('is_required', False)),
            'options': override.get('options', []),
        })

    meta = create_table(user, parent_id, display_name, '', fields)
    result = import_rows(
        meta, user, file_bytes, filename, allow_duplicates=True, commit=False
    )
    db.session.commit()
    return meta, result['imported']


def _existing_keys(meta, fields):
    """
    读取表内现有数据，生成用于重复判断的键集合。

    Args:
        meta: 表元数据。
        fields: 字段定义列表。

    Returns:
        set[tuple]: 现有行的字段值元组集合。
    """
    keys = set()
    page = 1
    while True:
        rows, total = list_rows(meta, page=page, page_size=200)
        for row in rows:
            keys.add(tuple(
                serialize_field_value(field, row.get(field['name']))
                for field in fields
                if field['field_type'] != 'attachment'
            ))
        if page * 200 >= total:
            break
        page += 1
    return keys


def _validate_frame(meta, frame):
    """
    校验整个文件，返回规范化行与错误列表。

    Args:
        meta: 目标表元数据。
        frame: 已读取的数据。

    Returns:
        tuple[list[dict], list[dict], list[dict]]: 行数据、错误、字段定义。
    """
    fields = active_fields(meta)
    headers = list(frame.columns)
    display_map = {field['display_name']: field for field in fields}
    missing = [
        field['display_name'] for field in fields
        if field['display_name'] not in headers
    ]
    if missing:
        raise ApiError(f'缺少列：{", ".join(missing)}')

    rows = []
    errors = []
    for offset, (_, series) in enumerate(frame.iterrows(), start=2):
        values = {}
        row_error = False
        for header in headers:
            field = display_map.get(header)
            if field is None or field['field_type'] == 'attachment':
                continue
            raw = series[header]
            if pd.isna(raw):
                raw = None
            try:
                values[field['name']] = cast_value(field, raw)
            except FieldValueError as exc:
                row_error = True
                errors.append({
                    'row': offset,
                    'column': field['display_name'],
                    'reason': str(exc),
                })
        if not row_error:
            rows.append(values)
    return rows, errors, fields


def import_rows(meta, user, file_bytes, filename, allow_duplicates=False,
                commit=True):
    """
    向已有表导入数据，全有或全无。

    Args:
        meta: 目标表元数据。
        user: 操作人。
        file_bytes: 文件字节。
        filename: 原始文件名。
        allow_duplicates: 是否允许与现有行完全重复。
        commit: 是否在成功后提交事务。

    Returns:
        dict: imported、duplicate_rows 与 skipped。
    """
    frame = _read_frame(file_bytes, filename)
    if len(frame) > MAX_IMPORT_ROWS:
        raise ApiError(f'单次最多导入 {MAX_IMPORT_ROWS} 行')

    rows, errors, fields = _validate_frame(meta, frame)
    if errors:
        raise ApiError(
            '导入校验失败，整批未写入',
            400,
            detail={
                'errors': errors,
                'error_count': len(errors),
                'report': build_error_report(errors, frame),
            },
        )

    existing = _existing_keys(meta, fields)
    duplicate_rows = 0
    for values in rows:
        key = tuple(
            serialize_field_value(field, values.get(field['name']))
            for field in fields
            if field['field_type'] != 'attachment'
        )
        if key in existing:
            duplicate_rows += 1
        existing.add(key)

    if duplicate_rows and not allow_duplicates:
        raise ApiError(
            f'检测到 {duplicate_rows} 行与表内已有数据重复，请确认是否继续',
            409,
            detail={'duplicate_rows': duplicate_rows},
        )

    try:
        create_rows_bulk(meta, user, rows)
        if commit:
            db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {
        'imported': len(rows),
        'duplicate_rows': duplicate_rows,
        'skipped': 0,
    }


def build_error_report(errors, frame=None):
    """
    把错误列表导出为带红色标记的 xlsx。

    Args:
        errors: 每项含 row、column、reason。
        frame: 原始 DataFrame，提供时生成“导入数据”工作表。

    Returns:
        bytes: xlsx 文件内容。
    """
    workbook = Workbook()
    detail = workbook.active
    detail.title = '错误明细'
    detail.append(['行号', '列名', '原因'])
    for error in errors:
        detail.append([error['row'], error['column'], error['reason']])

    if frame is not None:
        sheet = workbook.create_sheet('导入数据', 0)
        sheet.append(list(frame.columns))
        for _, series in frame.iterrows():
            sheet.append([
                None if pd.isna(value) else value for value in series.tolist()
            ])
        header_index = {
            str(name): position + 1 for position, name in enumerate(frame.columns)
        }
        for error in errors:
            column = header_index.get(error['column'])
            if column is None:
                continue
            sheet.cell(row=error['row'], column=column).fill = RED_FILL

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
```

- [ ] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_import.py -v
```

预期：11 passed。

- [ ] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 6: 导出 Excel / CSV / 含附件 zip

**Files:**
- Create: `backend/services/table_export.py`
- Create: `tests/test_table_export.py`

**Interfaces:**
- Consumes: `list_rows`、`active_fields`、`Attachment`
- Produces: `export_table(meta, user, fmt='xlsx', filters=None, sort_by=None, sort_dir='asc', include_attachments=False) -> tuple[bytes, str, str]`
- Produces: `export_filename(meta, fmt) -> str`
- Produces: `attachment_path(attachment) -> str`

- [ ] **Step 1: 写失败的导出测试**

`tests/test_table_export.py`：

```python
"""导出 xlsx、csv 与含附件 zip 测试。"""

from io import BytesIO
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from backend.errors import ApiError
from backend.extensions import db
from backend.models.attachment import Attachment
from backend.services.table_export import export_table
from backend.services.table_rows import create_row
from backend.services.tables import create_table
from tests.helpers import create_node


@pytest.fixture()
def table(app, db_session, make_user):
    """构造带数据的导出表。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
        {'display_name': '年龄', 'field_type': 'int'},
        {'display_name': '生日', 'field_type': 'date'},
    ])
    create_row(meta, admin, {'f_1': '张三', 'f_2': 30, 'f_3': '2020-01-02'})
    create_row(meta, admin, {'f_1': '李四', 'f_2': 28, 'f_3': '2021-02-03'})
    db_session.commit()
    return meta


def test_export_xlsx_has_header_and_rows(app, db_session, make_user, table):
    """xlsx 导出包含显示名表头与全部数据。"""
    admin = make_user('admin', role='admin')

    content, filename, mime = export_table(table, admin, 'xlsx')

    assert filename.endswith('.xlsx')
    assert 'spreadsheetml' in mime
    sheet = load_workbook(BytesIO(content)).active
    assert [cell.value for cell in sheet[1]][:3] == ['姓名', '年龄', '生日']
    assert sheet.max_row == 3
    assert sheet.cell(row=2, column=2).value == 30


def test_export_csv_is_utf8_with_bom(app, db_session, make_user, table):
    """csv 使用 UTF-8 BOM，Excel 打开不乱码。"""
    admin = make_user('admin', role='admin')

    content, filename, mime = export_table(table, admin, 'csv')

    assert filename.endswith('.csv')
    assert content.startswith(b'\xef\xbb\xbf')
    assert '张三'.encode('utf-8') in content


def test_export_respects_filters(app, db_session, make_user, table):
    """按筛选条件导出时只包含命中行。"""
    admin = make_user('admin', role='admin')

    content, _, _ = export_table(table, admin, 'xlsx', filters={'f_1': '张'})
    sheet = load_workbook(BytesIO(content)).active

    assert sheet.max_row == 2
    assert sheet.cell(row=2, column=1).value == '张三'


def test_export_attachment_column_lists_filenames(
    app, db_session, make_user, table
):
    """附件列导出文件名，多值换行分隔。"""
    from backend.services.attachments import save_attachment
    from backend.models.table_meta import TableField

    admin = make_user('admin', role='admin')
    from backend.services.tables import update_table_structure

    update_table_structure(admin, table.id, {
        'version': table.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = TableField.query.filter_by(
        table_meta_id=table.id, field_type='attachment'
    ).one()
    row = create_row(table, admin, {'f_1': '张三'})
    db_session.commit()
    save_attachment(table, field, row['id'], admin, b'hello', 'a.txt')
    save_attachment(table, field, row['id'], admin, b'world', 'b.txt')
    db_session.commit()

    content, _, _ = export_table(table, admin, 'xlsx')
    sheet = load_workbook(BytesIO(content)).active
    headers = [cell.value for cell in sheet[1]]
    column = headers.index('材料') + 1

    assert sheet.cell(row=2, column=column).value == 'a.txt\nb.txt'


def test_export_with_attachments_returns_zip(app, db_session, make_user, table):
    """导出含附件时返回 zip，内含 Excel 与按行分目录的附件。"""
    from backend.services.attachments import save_attachment
    from backend.models.table_meta import TableField
    from backend.services.tables import update_table_structure

    admin = make_user('admin', role='admin')
    update_table_structure(admin, table.id, {
        'version': table.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.expire_all()
    field = TableField.query.filter_by(
        table_meta_id=table.id, field_type='attachment'
    ).one()
    row = create_row(table, admin, {'f_1': '张三'})
    db_session.commit()
    save_attachment(table, field, row['id'], admin, b'hello', 'a.txt')
    db_session.commit()

    content, filename, mime = export_table(
        table, admin, 'xlsx', include_attachments=True
    )

    assert filename.endswith('.zip')
    assert mime == 'application/zip'
    with ZipFile(BytesIO(content)) as archive:
        names = archive.namelist()
        assert any(name.endswith('.xlsx') for name in names)
        assert f'row_{row["id"]}/a.txt' in names


def test_export_rejects_unknown_format(app, db_session, make_user, table):
    """不支持的导出格式直接拒绝。"""
    admin = make_user('admin', role='admin')
    with pytest.raises(ApiError):
        export_table(table, admin, 'pdf')


def test_export_requires_view_permission(app, db_session, make_user, table):
    """无 view 权限不能导出。"""
    from backend.services.tables import get_table_meta

    stranger = make_user('stranger')
    with pytest.raises(ApiError) as exc:
        get_table_meta(table.id, stranger, 'view')
    assert exc.value.status_code == 403
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_export.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.table_export'`。

- [ ] **Step 3: 实现导出服务**

`backend/services/table_export.py`：

```python
"""资料表导出：xlsx、csv、含附件 zip。"""

import csv
from io import BytesIO, StringIO
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from ..config import UPLOAD_FOLDER
from ..errors import ApiError
from ..models.attachment import Attachment
from .table_rows import list_rows
from .tables import active_fields

EXPORT_FORMATS = {'xlsx', 'csv'}


def export_filename(meta, fmt):
    """
    生成导出文件名。

    Args:
        meta: 表元数据。
        fmt: xlsx 或 csv。

    Returns:
        str: 形如 人员表_20261203.xlsx 的文件名。
    """
    from datetime import date

    node_name = meta.node.name if getattr(meta, 'node', None) else str(meta.id)
    safe = ''.join(
        char for char in node_name
        if char not in '\\/:*?"<>|'
    ).strip() or f'table_{meta.id}'
    return f'{safe}_{date.today():%Y%m%d}.{fmt}'


def _attachment_map(meta, row_ids):
    """批量读取指定行的附件清单。"""
    if not row_ids:
        return {}
    rows = Attachment.query.filter(
        Attachment.scope == 'row',
        Attachment.table_meta_id == meta.id,
        Attachment.row_id.in_(list(row_ids)),
    ).order_by(Attachment.id.asc()).all()
    result = {}
    for item in rows:
        result.setdefault(item.row_id, {}).setdefault(item.field_id, []).append(item)
    return result


def _collect_rows(meta, filters, sort_by, sort_dir):
    """
    读取全部导出数据（不分页）。

    Args:
        meta: 表元数据。
        filters: 筛选条件。
        sort_by: 排序列。
        sort_dir: 排序方向。

    Returns:
        list[dict]: 全部命中行。
    """
    items = []
    page = 1
    while True:
        rows, total = list_rows(
            meta, page=page, page_size=200,
            sort_by=sort_by, sort_dir=sort_dir, filters=filters,
        )
        items.extend(rows)
        if page * 200 >= total:
            break
        page += 1
    return items


def _export_matrix(meta, rows):
    """
    把行数据转换为表头与二维值矩阵。

    Args:
        meta: 表元数据。
        rows: 行数据列表。

    Returns:
        tuple[list[str], list[list[object]]]: 表头与数据。
    """
    fields = active_fields(meta)
    headers = [field['display_name'] for field in fields]
    attachments = _attachment_map(meta, [row['id'] for row in rows])
    matrix = []
    for row in rows:
        values = []
        for field in fields:
            if field['field_type'] == 'attachment':
                items = attachments.get(row['id'], {}).get(field['id'], [])
                values.append('\n'.join(item.filename for item in items) or None)
            else:
                values.append(row.get(field['name']))
        matrix.append(values)
    return headers, matrix


def _to_xlsx(headers, matrix):
    """生成 xlsx 字节。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = '数据'
    sheet.append(headers)
    for row in matrix:
        sheet.append(row)
    for index, header in enumerate(headers, start=1):
        width = max(len(str(header)) * 2 + 4, 12)
        sheet.column_dimensions[get_column_letter(index)].width = min(width, 40)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _to_csv(headers, matrix):
    """生成带 BOM 的 csv 字节。"""
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(matrix)
    return b'\xef\xbb\xbf' + buffer.getvalue().encode('utf-8')


def attachment_path(attachment):
    """
    返回附件的绝对路径。

    Args:
        attachment: Attachment 对象。

    Returns:
        str: 文件绝对路径。
    """
    import os

    return os.path.join(UPLOAD_FOLDER, attachment.stored_name)


def _with_attachments(meta, rows, excel_bytes, excel_name):
    """
    把 Excel 与附件打包为 zip。

    Args:
        meta: 表元数据。
        rows: 行数据。
        excel_bytes: Excel 内容。
        excel_name: Excel 文件名。

    Returns:
        bytes: zip 内容。
    """
    import os

    attachments = _attachment_map(meta, [row['id'] for row in rows])
    buffer = BytesIO()
    with ZipFile(buffer, 'w', ZIP_DEFLATED) as archive:
        archive.writestr(excel_name, excel_bytes)
        for row_id, by_field in attachments.items():
            for items in by_field.values():
                for item in items:
                    path = attachment_path(item)
                    if os.path.exists(path):
                        archive.write(path, f'row_{row_id}/{item.filename}')
    return buffer.getvalue()


def export_table(meta, user, fmt='xlsx', filters=None, sort_by=None,
                 sort_dir='asc', include_attachments=False):
    """
    导出整表或筛选结果。

    Args:
        meta: 表元数据。
        user: 操作人，用于审计上下文。
        fmt: xlsx 或 csv。
        filters: 筛选条件。
        sort_by: 排序列。
        sort_dir: 排序方向。
        include_attachments: 是否打包附件。

    Returns:
        tuple[bytes, str, str]: 内容、文件名与 MIME。
    """
    fmt = (fmt or 'xlsx').lower()
    if fmt not in EXPORT_FORMATS:
        raise ApiError('仅支持 xlsx 与 csv 导出')

    rows = _collect_rows(meta, filters, sort_by, sort_dir)
    headers, matrix = _export_matrix(meta, rows)
    if fmt == 'xlsx':
        content = _to_xlsx(headers, matrix)
        mime = (
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    else:
        content = _to_csv(headers, matrix)
        mime = 'text/csv; charset=utf-8'

    if not include_attachments:
        return content, export_filename(meta, fmt), mime

    archive = _with_attachments(meta, rows, content, export_filename(meta, fmt))
    return archive, export_filename(meta, fmt).rsplit('.', 1)[0] + '.zip', 'application/zip'
```

- [ ] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_table_export.py -v
```

预期：7 passed。

- [ ] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 7: 附件上传、下载与随行删除

**Files:**
- Create: `backend/services/attachments.py`
- Create: `tests/test_attachments.py`
- Modify: `backend/app.py`（启动时注册行删除钩子）

**Interfaces:**
- Produces: `attachment_dir(meta, row_id, field_id) -> str`
- Produces: `save_attachment(meta, field, row_id, user, stream, filename, mime=None) -> Attachment`
- Produces: `delete_attachment(meta, attachment_id, user) -> None`
- Produces: `list_row_attachments(meta, row_id) -> dict[int, list[dict]]`
- Produces: `purge_row_attachments(meta, row_id) -> int`
- Produces: `MAX_ATTACHMENT_SIZE = 100 * 1024 * 1024`

- [ ] **Step 1: 写失败的附件测试**

`tests/test_attachments.py`：

```python
"""附件落盘、清单、删除与随行清理测试。"""

import os

import pytest

from backend.errors import ApiError
from backend.models.attachment import Attachment
from backend.services.attachments import (
    attachment_dir,
    delete_attachment,
    list_row_attachments,
    purge_row_attachments,
    save_attachment,
)
from backend.services.table_rows import create_row, delete_row
from backend.services.tables import create_table, update_table_structure
from tests.helpers import create_node


@pytest.fixture()
def table(app, db_session, make_user):
    """构造带附件字段的表与一行数据。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    meta = create_table(admin, parent.id, '材料表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    update_table_structure(admin, meta.id, {
        'version': meta.version,
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    })
    db_session.commit()
    db_session.expire_all()
    row = create_row(meta, admin, {'f_1': '张三'})
    db_session.commit()
    return meta, row, admin


def test_attachment_dir_matches_spec(app, db_session, table):
    """附件目录为 uploads/attachments/<meta>/<row>/<field>/。"""
    meta, row, _ = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')

    path = attachment_dir(meta, row['id'], field.id)

    assert path.replace('\\', '/').endswith(
        f'attachments/{meta.id}/{row["id"]}/{field.id}'
    )
    assert os.path.isdir(path)


def test_save_attachment_writes_file_and_record(app, db_session, table):
    """上传附件同时落盘与写清单。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')

    attachment = save_attachment(
        meta, field, row['id'], admin, b'hello world', '说明.txt', 'text/plain'
    )
    db_session.commit()

    assert attachment.filename == '说明.txt'
    assert attachment.size == 11
    assert attachment.mime == 'text/plain'
    assert os.path.exists(
        os.path.join(os.path.dirname(attachment_dir(meta, row['id'], field.id)),
                     os.path.basename(attachment.stored_name))
    )


def test_save_attachment_rejects_oversize(app, db_session, table, monkeypatch):
    """超过 100MB 返回 413。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    monkeypatch.setattr('backend.services.attachments.MAX_ATTACHMENT_SIZE', 5)

    with pytest.raises(ApiError) as exc:
        save_attachment(meta, field, row['id'], admin, b'123456', 'big.txt')

    assert exc.value.status_code == 413


def test_save_attachment_rejects_non_attachment_field(app, db_session, table):
    """非附件字段不能上传附件。"""
    meta, row, admin = table
    text_field = next(item for item in meta.fields if item.field_type == 'text')

    with pytest.raises(ApiError):
        save_attachment(meta, text_field, row['id'], admin, b'x', 'a.txt')


def test_list_row_attachments_groups_by_field(app, db_session, table):
    """附件列表按字段分组。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    save_attachment(meta, field, row['id'], admin, b'b', 'b.txt')
    db_session.commit()

    grouped = list_row_attachments(meta, row['id'])

    assert [item['filename'] for item in grouped[field.id]] == ['a.txt', 'b.txt']


def test_delete_attachment_removes_file_and_record(app, db_session, table):
    """删除附件同时删文件与记录。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    db_session.commit()
    path = os.path.join(
        os.path.dirname(attachment_dir(meta, row['id'], field.id)),
        os.path.basename(attachment.stored_name),
    )
    assert os.path.exists(path)

    delete_attachment(meta, attachment.id, admin)
    db_session.commit()

    assert db_session.get(Attachment, attachment.id) is None
    assert not os.path.exists(path)


def test_delete_row_purges_attachments(app, db_session, table):
    """删除行时附件文件与记录一并清理。"""
    from backend.services.attachments import register_hooks

    register_hooks()
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    attachment = save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    db_session.commit()
    stored = attachment.stored_name
    path = os.path.join(
        os.path.dirname(attachment_dir(meta, row['id'], field.id)),
        os.path.basename(stored),
    )

    delete_row(meta, admin, row['id'])
    db_session.commit()

    assert Attachment.query.filter_by(row_id=row['id']).count() == 0
    assert not os.path.exists(path)


def test_purge_row_attachments_returns_count(app, db_session, table):
    """批量清理返回删除的文件数。"""
    meta, row, admin = table
    field = next(item for item in meta.fields if item.field_type == 'attachment')
    save_attachment(meta, field, row['id'], admin, b'a', 'a.txt')
    save_attachment(meta, field, row['id'], admin, b'b', 'b.txt')
    db_session.commit()

    assert purge_row_attachments(meta, row['id']) == 2
    db_session.commit()
    assert Attachment.query.filter_by(row_id=row['id']).count() == 0
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_attachments.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.attachments'`。

- [ ] **Step 3: 实现附件服务**

`backend/services/attachments.py`：

```python
"""附件：落盘、清单、删除与随行清理。"""

import os
import uuid

from werkzeug.utils import secure_filename

from ..config import UPLOAD_FOLDER
from ..errors import ApiError
from ..extensions import db
from ..models.attachment import Attachment
from .acl import effective_permission, permission_at_least
from ..models.node import Node

MAX_ATTACHMENT_SIZE = 100 * 1024 * 1024


def attachment_dir(meta, row_id, field_id):
    """
    返回并创建附件目录。

    Args:
        meta: 表元数据。
        row_id: 行主键。
        field_id: 字段主键。

    Returns:
        str: 绝对目录路径。
    """
    path = os.path.join(
        UPLOAD_FOLDER, 'attachments', str(meta.id), str(row_id), str(field_id)
    )
    os.makedirs(path, exist_ok=True)
    return path


def _require_edit(meta, user):
    """校验用户对表节点具备 edit 权限（附件属于行内容）。"""
    node = db.session.get(Node, meta.node_id)
    if node is None or node.deleted_at is not None:
        raise ApiError('资料表不存在', 404)
    permission = effective_permission(user, node)
    if not permission_at_least(permission, 'edit'):
        raise ApiError('没有编辑该资料表附件的权限', 403)


def save_attachment(meta, field, row_id, user, stream, filename, mime=None):
    """
    保存一个附件。

    Args:
        meta: 表元数据。
        field: TableField 对象，必须为 attachment 类型。
        row_id: 行主键。
        user: 操作人。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        mime: MIME 类型。

    Returns:
        Attachment: 附件记录。
    """
    _require_edit(meta, user)
    if field.field_type != 'attachment' or field.table_meta_id != meta.id:
        raise ApiError('目标字段不是该表的附件字段')

    data = stream.read() if hasattr(stream, 'read') else stream
    if len(data) > MAX_ATTACHMENT_SIZE:
        raise ApiError('单个附件不能超过 100MB', 413)
    if not data:
        raise ApiError('不能上传空文件')

    original = (filename or '').strip() or 'unnamed'
    safe_name = secure_filename(original) or 'unnamed'
    stored = f'{uuid.uuid4().hex}_{safe_name}'
    directory = attachment_dir(meta, row_id, field.id)
    path = os.path.join(directory, stored)
    with open(path, 'wb') as handle:
        handle.write(data)

    attachment = Attachment(
        scope='row',
        table_meta_id=meta.id,
        row_id=int(row_id),
        field_id=field.id,
        filename=original,
        stored_name=os.path.join(
            'attachments', str(meta.id), str(row_id), str(field.id), stored
        ),
        size=len(data),
        mime=mime,
        uploaded_by=user.id,
    )
    db.session.add(attachment)
    db.session.flush()
    return attachment


def _remove_file(attachment):
    """删除附件对应的物理文件。"""
    path = os.path.join(UPLOAD_FOLDER, attachment.stored_name)
    if os.path.exists(path):
        os.remove(path)


def delete_attachment(meta, attachment_id, user):
    """
    删除一个附件。

    Args:
        meta: 表元数据。
        attachment_id: 附件主键。
        user: 操作人。
    """
    _require_edit(meta, user)
    attachment = db.session.get(Attachment, attachment_id)
    if attachment is None or attachment.table_meta_id != meta.id:
        raise ApiError('附件不存在', 404)
    _remove_file(attachment)
    db.session.delete(attachment)
    db.session.flush()


def list_row_attachments(meta, row_id):
    """
    列出某一行的全部附件，按字段分组。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        dict[int, list[dict]]: 字段 ID 到附件列表。
    """
    rows = Attachment.query.filter_by(
        scope='row', table_meta_id=meta.id, row_id=int(row_id)
    ).order_by(Attachment.id.asc()).all()
    grouped = {}
    for item in rows:
        grouped.setdefault(item.field_id, []).append(item.to_dict())
    return grouped


def purge_row_attachments(meta, row_id):
    """
    删除某行的全部附件文件与记录。

    Args:
        meta: 表元数据。
        row_id: 行主键。

    Returns:
        int: 清理的附件数。
    """
    rows = Attachment.query.filter_by(
        scope='row', table_meta_id=meta.id, row_id=int(row_id)
    ).all()
    for item in rows:
        _remove_file(item)
        db.session.delete(item)
    db.session.flush()
    return len(rows)


def register_hooks():
    """把行删除清理钩子注册到行服务。"""
    from .table_rows import ROW_DELETE_HOOKS, register_row_delete_hook

    def handler(meta, row_id):
        """行删除时清理该行附件。"""
        purge_row_attachments(meta, row_id)

    if handler not in ROW_DELETE_HOOKS:
        register_row_delete_hook(handler)
```

- [ ] **Step 4: 启动时注册钩子**

`backend/app.py` 的 `create_app` 中，在 `_register_blueprints(app)` 之后加：

```python
    from .services.attachments import register_hooks

    register_hooks()
```

- [ ] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_attachments.py -v
```

预期：8 passed。

- [ ] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 8: 资料表 API 与回收站物理清理

**Files:**
- Create: `backend/routes/tables.py`
- Create: `tests/test_tables_api.py`
- Modify: `backend/app.py`（注册 `tables` 蓝图）
- Modify: `backend/services/recycle_bin.py`（注册 table 清理处理器）
- Create: `backend/scripts/migrate_phase2.py`

**Interfaces:**
- Consumes: 前面全部服务
- Produces: `/api/tables` 下全部端点（见规格 13.3）
- Produces: `purge_table_nodes(nodes)` 回收站物理清理处理器

- [ ] **Step 1: 写失败的 API 测试**

`tests/test_tables_api.py`：

```python
"""资料表接口端到端测试。"""

from io import BytesIO

from openpyxl import Workbook

from backend.models.attachment import Attachment


def _xlsx(rows):
    """生成测试用 xlsx 字节。"""
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _create_table(client, headers, parent_id, name='人员表'):
    """通过接口建表并返回元数据。"""
    response = client.post('/api/tables', json={
        'parent_id': parent_id,
        'display_name': name,
        'description': '基础信息',
        'fields': [
            {'display_name': '姓名', 'field_type': 'text', 'is_required': True},
            {'display_name': '年龄', 'field_type': 'int'},
        ],
    }, headers=headers)
    assert response.status_code == 201, response.get_json()
    return response.get_json()['table']


def _create_category(client, headers, name):
    """通过接口建分类。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']


def test_table_crud_flow(client, login, make_user):
    """建表、查元数据、增改删行闭环。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    detail = client.get(f"/api/tables/{table['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.get_json()['table']['fields'][0]['display_name'] == '姓名'

    created = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三', 'f_2': 30},
    }, headers=headers)
    assert created.status_code == 201
    row = created.get_json()['row']

    listed = client.get(f"/api/tables/{table['id']}/rows?page=1&page_size=10",
                        headers=headers)
    assert listed.get_json()['total'] == 1

    updated = client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': '张三丰'}, 'version': row['_version']},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()['row']['f_1'] == '张三丰'

    deleted = client.delete(
        f"/api/tables/{table['id']}/rows/{row['id']}", headers=headers
    )
    assert deleted.status_code == 200


def test_row_conflict_returns_409(client, login, make_user):
    """版本冲突返回 409 与冲突详情。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers).get_json()['row']
    client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': 'A'}, 'version': row['_version']},
        headers=headers,
    )

    response = client.put(
        f"/api/tables/{table['id']}/rows/{row['id']}",
        json={'values': {'f_1': 'B'}, 'version': row['_version']},
        headers=headers,
    )

    assert response.status_code == 409
    assert response.get_json()['detail']['conflict']['username'] == 'admin'


def test_view_user_cannot_write_rows(client, login, make_user):
    """view 权限用户只能读，不能增删改。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _create_category(client, admin_headers, '项目')
    table = _create_table(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'view',
    }, headers=admin_headers)

    headers = login(user)
    assert client.get(f"/api/tables/{table['id']}/rows",
                      headers=headers).status_code == 200
    denied = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '越权'},
    }, headers=headers)
    assert denied.status_code == 403


def test_structure_update_requires_version(client, login, make_user):
    """改结构必须带正确版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    stale = client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'] + 3,
        'add_fields': [{'display_name': '备注', 'field_type': 'text'}],
    }, headers=headers)
    assert stale.status_code == 409

    ok = client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'],
        'add_fields': [{'display_name': '备注', 'field_type': 'text'}],
    }, headers=headers)
    assert ok.status_code == 200
    assert ok.get_json()['table']['version'] == table['version'] + 1


def test_import_preview_and_commit(client, login, make_user):
    """导入建表先预览列类型，再确认建表。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    data = _xlsx([['姓名', '年龄'], ['张三', 30]])

    preview = client.post('/api/tables/import?mode=preview', data={
        'file': (BytesIO(data), 'demo.xlsx'),
    }, headers=headers, content_type='multipart/form-data')
    assert preview.status_code == 200
    assert preview.get_json()['columns'][1]['field_type'] == 'int'

    commit = client.post('/api/tables/import', data={
        'file': (BytesIO(data), 'demo.xlsx'),
        'parent_id': str(category['id']),
        'display_name': '导入表',
    }, headers=headers, content_type='multipart/form-data')
    assert commit.status_code == 201
    assert commit.get_json()['imported'] == 1


def test_import_rows_error_returns_report(client, login, make_user):
    """导入校验失败返回 400、行级错误与可下载报告。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    data = _xlsx([['姓名', '年龄'], ['张三', 'abc']])

    response = client.post(
        f"/api/tables/{table['id']}/rows/import",
        data={'file': (BytesIO(data), 'demo.xlsx')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 400
    detail = response.get_json()['detail']
    assert detail['errors'][0]['column'] == '年龄'
    assert detail['report']


def test_export_endpoint_streams_file(client, login, make_user):
    """导出返回带文件名的二进制响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers)

    response = client.get(
        f"/api/tables/{table['id']}/export?format=xlsx", headers=headers
    )

    assert response.status_code == 200
    assert 'spreadsheetml' in response.mimetype
    assert 'attachment' in response.headers['Content-Disposition']


def test_attachment_upload_and_delete(client, login, make_user, db_session):
    """附件上传后可列出并删除。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])
    client.put(f"/api/tables/{table['id']}", json={
        'version': table['version'],
        'add_fields': [{'display_name': '材料', 'field_type': 'attachment'}],
    }, headers=headers)
    detail = client.get(f"/api/tables/{table['id']}", headers=headers).get_json()['table']
    field = next(item for item in detail['fields'] if item['field_type'] == 'attachment')
    row = client.post(f"/api/tables/{table['id']}/rows", json={
        'values': {'f_1': '张三'},
    }, headers=headers).get_json()['row']

    uploaded = client.post(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments",
        data={'field_id': str(field['id']), 'file': (BytesIO(b'hello'), 'a.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )
    assert uploaded.status_code == 201
    attachment = uploaded.get_json()['attachment']

    deleted = client.delete(
        f"/api/tables/{table['id']}/rows/{row['id']}/attachments/{attachment['id']}",
        headers=headers,
    )
    assert deleted.status_code == 200
    db_session.expire_all()
    assert db_session.get(Attachment, attachment['id']) is None


def test_delete_table_soft_deletes_and_purge_removes_physical(
    client, login, make_user, db_session
):
    """删表进回收站，彻底删除时物理表一并移除。"""
    from sqlalchemy import inspect

    from backend.extensions import db
    from backend.models.table_meta import TableMeta

    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _create_category(client, headers, '项目')
    table = _create_table(client, headers, category['id'])

    deleted = client.delete(f"/api/tables/{table['id']}", headers=headers)
    assert deleted.status_code == 200
    batch_id = deleted.get_json()['batch_id']

    purge = client.delete(
        f"/api/recycle-bin/{batch_id}",
        json={'confirm_name': '人员表'},
        headers=headers,
    )
    assert purge.status_code == 200

    engine = db.get_engine(bind='data')
    assert table['physical_name'] not in inspect(engine).get_table_names()
    db_session.expire_all()
    assert db_session.get(TableMeta, table['id']) is None


def test_non_admin_cannot_create_root_table(client, login, make_user):
    """普通用户不能直接在根层建表。"""
    user = make_user('bob')
    headers = login(user)

    response = client.post('/api/tables', json={
        'parent_id': None,
        'display_name': '越权表',
        'fields': [{'display_name': 'A', 'field_type': 'text'}],
    }, headers=headers)

    assert response.status_code in (403, 400)
```

- [ ] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_tables_api.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.routes.tables'`。

- [ ] **Step 3: 实现资料表路由**

`backend/routes/tables.py`：

```python
"""资料表接口：建表、结构、行、导入导出、附件。"""

from flask import Blueprint, Response, jsonify, request

from ..errors import ApiError
from ..extensions import db
from ..models.table_meta import TableMeta, TableField
from ..services.attachments import (
    delete_attachment,
    list_row_attachments,
    save_attachment,
)
from ..services.audit import record_audit
from ..services.nodes import get_node, soft_delete_subtree
from ..services.table_export import export_table
from ..services.table_import import (
    build_error_report,
    import_into_new_table,
    import_rows,
    infer_columns,
)
from ..services.table_rows import (
    create_row,
    delete_row,
    get_row,
    list_rows,
    update_row,
)
from ..services.tables import (
    active_fields,
    create_table,
    get_table_meta,
    update_table_structure,
)
from ..utils.auth import get_current_user
from ..utils.permissions import require_node_permission

bp = Blueprint('tables', __name__, url_prefix='/api/tables')


def _table_payload(meta, user=None):
    """把表元数据序列化为接口结构，并附带当前用户权限。"""
    from ..services.acl import effective_permission

    node = meta.node
    return {
        'id': meta.id,
        'node_id': meta.node_id,
        'display_name': node.name if node else None,
        'physical_name': meta.physical_name,
        'description': meta.description,
        'row_count': meta.row_count,
        'version': meta.version,
        'permission': effective_permission(user, node) if user else None,
        'fields': active_fields(meta),
    }


def _read_upload(field_name='file'):
    """读取并校验上传文件。"""
    upload = request.files.get(field_name)
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    return upload.read(), upload.filename


@bp.route('', methods=['POST'], strict_slashes=False)
def create_table_endpoint():
    """字段设计器建表。"""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    if data.get('parent_id') is None:
        raise ApiError('请选择分类后再建表', 400)
    meta = create_table(
        user,
        data.get('parent_id'),
        data.get('display_name'),
        data.get('description', ''),
        data.get('fields') or [],
    )
    record_audit(
        'table.create',
        target_type='table',
        target_id=meta.id,
        target_name=data.get('display_name'),
        detail={'physical_name': meta.physical_name},
        user=user,
    )
    db.session.commit()
    return jsonify({'table': _table_payload(meta, user)}), 201


@bp.route('/import', methods=['POST'], strict_slashes=False)
def import_table_endpoint():
    """导入建表；mode=preview 时只返回类型推断结果。"""
    user = get_current_user()
    file_bytes, filename = _read_upload()
    mode = request.args.get('mode', 'commit')
    if mode == 'preview':
        return jsonify({'columns': infer_columns(file_bytes, filename)}), 200

    parent_id = request.form.get('parent_id', type=int)
    display_name = (request.form.get('display_name') or '').strip()
    if not display_name:
        raise ApiError('缺少表显示名')
    meta, imported = import_into_new_table(
        user, parent_id, display_name, file_bytes, filename
    )
    record_audit(
        'table.import_create',
        target_type='table',
        target_id=meta.id,
        target_name=display_name,
        detail={'imported': imported},
        user=user,
    )
    return jsonify({
        'table': _table_payload(meta, user),
        'imported': imported,
    }), 201


@bp.route('/<int:table_id>', methods=['GET'], strict_slashes=False)
def table_detail(table_id):
    """返回表元数据与字段定义。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    return jsonify({'table': _table_payload(meta, user)}), 200


@bp.route('/<int:table_id>', methods=['PUT'], strict_slashes=False)
def update_table_endpoint(table_id):
    """修改表显示名、说明与结构。"""
    user = get_current_user()
    meta = update_table_structure(
        user, table_id, request.get_json(silent=True) or {}
    )
    record_audit(
        'table.update',
        target_type='table',
        target_id=meta.id,
        target_name=_table_payload(meta, user)['display_name'],
        detail={'version': meta.version},
        user=user,
    )
    db.session.commit()
    return jsonify({'table': _table_payload(meta, user)}), 200


@bp.route('/<int:table_id>', methods=['DELETE'], strict_slashes=False)
def delete_table_endpoint(table_id):
    """软删除资料表节点。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'manage')
    node = get_node(meta.node_id)
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'table.delete',
        target_type='table',
        target_id=meta.id,
        target_name=node.name,
        detail={'batch_id': batch_id},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:table_id>/rows', methods=['GET'], strict_slashes=False)
def list_rows_endpoint(table_id):
    """分页、排序、搜索行数据。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    filters = {
        key: value
        for key, value in request.args.items()
        if key.startswith('f_') and value
    }
    items, total = list_rows(
        meta,
        page=request.args.get('page', 1),
        page_size=request.args.get('page_size', 50),
        sort_by=request.args.get('sort_by'),
        sort_dir=request.args.get('sort_dir', 'asc'),
        filters=filters,
    )
    return jsonify({
        'rows': items,
        'total': total,
        'page': int(request.args.get('page', 1)),
        'page_size': int(request.args.get('page_size', 50)),
        'fields': active_fields(meta),
    }), 200


@bp.route('/<int:table_id>/rows', methods=['POST'], strict_slashes=False)
def create_row_endpoint(table_id):
    """新增一行。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    row = create_row(meta, user, data.get('values') or {})
    record_audit(
        'table.row.create',
        target_type='table_row',
        target_id=row['id'],
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'row': row}), 201


@bp.route('/<int:table_id>/rows/<int:row_id>', methods=['PUT'], strict_slashes=False)
def update_row_endpoint(table_id, row_id):
    """更新一行，默认启用乐观锁。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    if 'version' not in data:
        raise ApiError('缺少 version，无法校验并发')
    row = update_row(
        meta, user, row_id,
        data.get('values') or {},
        data['version'],
        force=bool(data.get('force', False)),
    )
    record_audit(
        'table.row.update',
        target_type='table_row',
        target_id=row_id,
        target_name=meta.physical_name,
        detail={'force': bool(data.get('force', False))},
        user=user,
    )
    db.session.commit()
    return jsonify({'row': row}), 200


@bp.route('/<int:table_id>/rows/<int:row_id>', methods=['DELETE'], strict_slashes=False)
def delete_row_endpoint(table_id, row_id):
    """物理删除一行及其附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    delete_row(meta, user, row_id)
    record_audit(
        'table.row.delete',
        target_type='table_row',
        target_id=row_id,
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '已删除'}), 200


@bp.route('/<int:table_id>/rows/import', methods=['POST'], strict_slashes=False)
def import_rows_endpoint(table_id):
    """向已有表导入，全有或全无。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    file_bytes, filename = _read_upload()
    allow_duplicates = request.form.get('allow_duplicates', 'false') == 'true'
    try:
        result = import_rows(
            meta, user, file_bytes, filename, allow_duplicates=allow_duplicates
        )
    except ApiError as error:
        if error.detail and error.detail.get('report'):
            error.detail['report'] = _encode_report(error.detail['report'])
        raise
    record_audit(
        'table.import',
        target_type='table',
        target_id=meta.id,
        target_name=meta.physical_name,
        detail=result,
        user=user,
    )
    return jsonify(result), 200


def _encode_report(content):
    """把错误报告字节转为可 JSON 传输的 base64。"""
    import base64

    return base64.b64encode(content).decode('ascii')


@bp.route('/<int:table_id>/export', methods=['GET'], strict_slashes=False)
def export_endpoint(table_id):
    """导出 xlsx / csv，可选含附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    filters = {
        key: value
        for key, value in request.args.items()
        if key.startswith('f_') and value
    }
    content, filename, mime = export_table(
        meta, user,
        fmt=request.args.get('format', 'xlsx'),
        filters=filters,
        sort_by=request.args.get('sort_by'),
        sort_dir=request.args.get('sort_dir', 'asc'),
        include_attachments=request.args.get('include_attachments') == 'true',
    )
    record_audit(
        'table.export',
        target_type='table',
        target_id=meta.id,
        target_name=meta.physical_name,
        detail={
            'format': request.args.get('format', 'xlsx'),
            'filters': filters,
            'include_attachments': request.args.get('include_attachments') == 'true',
        },
        user=user,
    )
    db.session.commit()
    return Response(
        content,
        mimetype=mime,
        headers={'Content-Disposition': f'attachment; filename="{filename}"'},
    )


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments',
    methods=['GET'],
    strict_slashes=False,
)
def list_attachments_endpoint(table_id, row_id):
    """列出某行的附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'view')
    return jsonify({'attachments': list_row_attachments(meta, row_id)}), 200


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments',
    methods=['POST'],
    strict_slashes=False,
)
def upload_attachment_endpoint(table_id, row_id):
    """给某行上传附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    field_id = request.form.get('field_id', type=int)
    field = db.session.get(TableField, field_id) if field_id else None
    if field is None or field.table_meta_id != meta.id:
        raise ApiError('附件字段不存在', 404)
    upload = request.files.get('file')
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    attachment = save_attachment(
        meta, field, row_id, user, upload, upload.filename, upload.mimetype
    )
    record_audit(
        'table.attachment.upload',
        target_type='attachment',
        target_id=attachment.id,
        target_name=attachment.filename,
        user=user,
    )
    db.session.commit()
    return jsonify({'attachment': attachment.to_dict()}), 201


@bp.route(
    '/<int:table_id>/rows/<int:row_id>/attachments/<int:attachment_id>',
    methods=['DELETE'],
    strict_slashes=False,
)
def delete_attachment_endpoint(table_id, row_id, attachment_id):
    """删除一个附件。"""
    user = get_current_user()
    meta = get_table_meta(table_id, user, 'edit')
    delete_attachment(meta, attachment_id, user)
    record_audit(
        'table.attachment.delete',
        target_type='attachment',
        target_id=attachment_id,
        target_name=meta.physical_name,
        user=user,
    )
    db.session.commit()
    return jsonify({'message': '附件已删除'}), 200
```

在 `backend/app.py` 的 `_register_blueprints` 中注册：

```python
from .routes.tables import bp as tables_bp

app.register_blueprint(tables_bp)
```

- [ ] **Step 4: 接入回收站物理清理**

在 `backend/services/recycle_bin.py` 末尾追加：

```python
def purge_table_nodes(nodes):
    """
    彻底删除资料表：先删附件与物理表，再删元数据。

    Args:
        nodes: 属于 table 类型的节点列表。
    """
    from ..models.attachment import Attachment
    from ..models.table_meta import TableMeta
    from .table_schema import drop_physical_table

    meta_rows = TableMeta.query.filter(
        TableMeta.node_id.in_([node.id for node in nodes])
    ).all()
    for meta in meta_rows:
        Attachment.query.filter_by(table_meta_id=meta.id).delete(
            synchronize_session=False
        )
        drop_physical_table(db.get_engine(bind='data'), meta.physical_name)
        db.session.delete(meta)
    db.session.flush()


register_purge_handler('table', purge_table_nodes)
```

- [ ] **Step 5: 写第二阶段迁移脚本**

`backend/scripts/migrate_phase2.py`：

```python
"""第二阶段迁移：废弃旧数据共享表，建立新元数据表。"""

import argparse
import sys

from sqlalchemy import text

from backend.app import create_app
from backend.extensions import db


def drop_legacy_tables():
    """
    删除旧的 table_metadata 与 table_access 表。

    Returns:
        list[str]: 实际删除的表名。
    """
    removed = []
    with db.engine.begin() as connection:
        existing = {
            row[0] for row in connection.execute(text('SHOW TABLES'))
        }
        for name in ('table_access', 'table_metadata', 'files'):
            if name in existing:
                connection.execute(text(f'DROP TABLE `{name}`'))
                removed.append(name)
    return removed


def main():
    """执行迁移。"""
    parser = argparse.ArgumentParser(description='第二阶段数据库迁移')
    parser.add_argument('--yes', action='store_true', help='跳过确认')
    args = parser.parse_args()
    if not args.yes:
        answer = input('将删除旧表 table_metadata / table_access / files，输入 YES 继续：')
        if answer != 'YES':
            print('已取消')
            return 1

    app = create_app()
    with app.app_context():
        removed = drop_legacy_tables()
        db.create_all()
        print(f'已删除旧表：{", ".join(removed) or "无"}')
        print('新元数据表已建立')
    return 0


if __name__ == '__main__':
    sys.exit(main())
```

- [ ] **Step 6: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_tables_api.py -v
```

预期：10 passed。

- [ ] **Step 7: 全量回归**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

## 自查：规格覆盖与阶段边界

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 5.1 九种字段类型与 MySQL 映射 | Task 1 |
| 5.2 字段设计器建表、导入建表、物理表名规则 | Task 3、Task 5、Task 8 |
| 5.3 系统列 | Task 2 |
| 5.4 加字段、改字段、软删字段、改显示名 | Task 3 |
| 5.5 附件 0..N、100MB、随行删除 | Task 7 |
| 5.6 分页排序搜索、5 万行提示（前端阶段） | Task 4 |
| 5.7 全有或全无、5000 行、错误报告、重复检测 | Task 5 |
| 5.8 xlsx/csv、含附件 zip、导出审计 | Task 6、Task 8 |
| 10 乐观锁 409、附件先保存行再上传 | Task 4、Task 7 |
| 12.1 table_meta / table_fields / attachments | Task 2 |
| 12.2 ds_data 物理表 | Task 2 |
| 13.3 资料表全部端点 | Task 8 |
| 9.1 资料表软删除、物理表保留 | Task 8 |
| 9.2 彻底删除时物理清理 | Task 8 |

### 明确留给后续计划

| 内容 | 计划 |
| --- | --- |
| 文档上传、版本、预览、正文抽取 | 第三阶段 |
| 授权面板、用户组管理、访问申请、通知 | 第四阶段 |
| 前端分类树、表数据页、字段设计器 | 第五阶段 |
| 备份、定时清理调度、Windows 服务 | 第六阶段 |

### 本计划采用的实现口径（需评审确认）

1. **建表字段来源**：界面字段设计器只传显示名与类型，物理列名由服务端按 `f_序号` 生成，前端不可指定。
2. **附件权限**：上传与删除附件按 `edit` 校验；规格中“删除节点”才是 `manage`，附件属于行内容，按 `edit` 处理更符合日常协作。
3. **表结构版本**：给 `table_meta` 增加 `version`，与行级 `_version` 分开，避免结构修改与行修改互相干扰。
4. **重复检测范围**：按全部非附件字段的值元组与表内现有行比较；`allow_duplicates=true` 时仍然导入。
5. **有损转换清单**：`text→int/decimal/date/datetime/bool`、`decimal→int`、`datetime→date`、`textarea→text` 等拒绝；`int→decimal`、`date→datetime`、`text→textarea` 允许。
6. **导出附件目录**：zip 内按 `row_<id>/<原文件名>` 组织，重名文件由 zip 层覆盖，导出前不做额外去重。

### 类型与命名一致性检查

- 字段类型字符串与 `field_types.FIELD_TYPES` 完全一致，没有别名字符串。
- 行接口统一使用 `values` 包裹业务字段，系统列只读。
- 附件统一存 `attachments.stored_name`（相对 `UPLOAD_FOLDER`），导出与删除都通过 `attachment_path`。
- 表权限统一走 `get_table_meta(table_id, user, required)`，路由内不重复判断 ACL。
