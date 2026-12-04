"""Excel/CSV 导入：类型推断、全有或全无写入、错误报告。"""

from io import BytesIO, StringIO

import csv

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill
from sqlalchemy.exc import DataError, IntegrityError

from ..errors import ApiError
from ..extensions import db
from .field_types import FieldValueError, cast_value
from .table_rows import create_rows_bulk, list_rows, serialize_field_value
from .tables import active_fields, create_table

MAX_IMPORT_ROWS = 5000
# 国内 Excel「另存为 CSV」默认 GBK；按尝试顺序探测
CSV_ENCODINGS = ('utf-8-sig', 'utf-8', 'gbk', 'gb18030', 'big5')
MAX_SAMPLE_ROWS = 200
RED_FILL = PatternFill(
    start_color='FFFFC7CE', end_color='FFFFC7CE', fill_type='solid'
)


def _decode_csv(file_bytes):
    """
    把 CSV 字节解码为文本，自动探测编码。

    为什么需要探测（阶段十二 Task10）：Windows 上 Excel「另存为 CSV」默认
    写 GBK，用户拿这种文件导入会得到「文件解析失败：'utf-8' codec can't
    decode …」，而这条信息对普通用户毫无指导意义。

    Args:
        file_bytes: CSV 原始字节。

    Returns:
        tuple[str, str]: 解码后的文本与实际使用的编码。

    Raises:
        ApiError: 所有候选编码都失败时返回 400。
    """
    for encoding in CSV_ENCODINGS:
        try:
            return file_bytes.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ApiError(
        '文件编码无法识别，请用 Excel 另存为「CSV UTF-8」后重试'
    )


def _sheet_names(file_bytes):
    """
    读取 xlsx 的全部 sheet 名，用于"选错 sheet 时告诉用户有哪些"。

    Args:
        file_bytes: xlsx 字节。

    Returns:
        list[str]: sheet 名列表。
    """
    workbook = load_workbook(BytesIO(file_bytes), read_only=True)
    try:
        return list(workbook.sheetnames)
    finally:
        workbook.close()


def _pick_sheet(file_bytes, sheet=None):
    """
    决定读取哪张 sheet。

    Args:
        file_bytes: xlsx 字节。
        sheet: 指定 sheet 名；None 表示第一张。

    Returns:
        str: sheet 名。

    Raises:
        ApiError: 指定名不存在时返回 400，并列出可用名称。
    """
    names = _sheet_names(file_bytes)
    if not names:
        raise ApiError('文件里没有工作表')
    if sheet is None:
        return names[0]
    if sheet not in names:
        raise ApiError(
            f'工作表「{sheet}」不存在，可用：{", ".join(names)}'
        )
    return sheet


def _raw_headers(file_bytes, filename, sheet=None):
    """
    直接读取文件第一行原始表头，避免 pandas 自动改名掩盖重复列。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名，用于判断格式。
        sheet: xlsx 指定 sheet 名；None 取第一张。

    Returns:
        list[str]: 去首尾空白后的原始表头。
    """
    name = (filename or '').lower()
    if name.endswith('.xlsx'):
        target = _pick_sheet(file_bytes, sheet)
        workbook = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        try:
            sheet_obj = workbook[target]
            first_row = next(
                sheet_obj.iter_rows(min_row=1, max_row=1, values_only=True), ()
            )
        finally:
            workbook.close()
        headers = ['' if value is None else str(value).strip() for value in first_row]
    elif name.endswith('.csv'):
        text, _ = _decode_csv(file_bytes)
        first_line = text.splitlines()[0] if text.splitlines() else ''
        headers = [cell.strip() for cell in next(csv.reader([first_line]))]
    else:
        raise ApiError('仅支持 .xlsx 与 .csv 文件')
    return headers


def _db_reason(exc):
    """
    从 SQLAlchemy 异常里提取一句简短原因，便于用户理解。

    Args:
        exc: SQLAlchemy 异常。

    Returns:
        str: 精简后的原因文案（最长 120 字符）。
    """
    original = getattr(exc, 'orig', None) or exc
    text = str(original).splitlines()[0].strip() if str(original) else ''
    return text[:120] or '未知原因'


def _detect_formula_cells(file_bytes, sheet):
    """
    找出 xlsx 里「是公式、但没有缓存计算结果」的单元格。

    `data_only=True` 读公式单元格时，若文件从未被 Excel 计算并保存，
    拿到的是 None —— 表现为"整行被静默跳过"，用户会以为数据丢了
    （阶段十二 Task10）。这里提前给明确提示。

    Args:
        file_bytes: xlsx 字节。
        sheet: sheet 名。

    Returns:
        list[str]: 形如 "B2=SUM(A1:A3)" 的说明；无此类单元格时为空列表。
    """
    from openpyxl.utils import get_column_letter

    formula_book = load_workbook(BytesIO(file_bytes), read_only=True, data_only=False)
    value_book = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    try:
        formula_sheet = formula_book[sheet]
        value_sheet = value_book[sheet]
        found = []
        formula_rows = formula_sheet.iter_rows(values_only=True)
        value_rows = value_sheet.iter_rows(values_only=True)
        for row_index, (formula_row, value_row) in enumerate(
            zip(formula_rows, value_rows), start=1
        ):
            for column_index, (formula, cached) in enumerate(
                zip(formula_row, value_row), start=1
            ):
                if isinstance(formula, str) and formula.startswith('=') and cached is None:
                    found.append(
                        f'{get_column_letter(column_index)}{row_index}={formula}'
                    )
                    break
            if len(found) >= 3:
                break
        return found
    finally:
        formula_book.close()
        value_book.close()


def _read_frame(file_bytes, filename, sheet=None):
    """
    把上传文件读成 DataFrame。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名，用于判断格式。
        sheet: xlsx 指定 sheet 名；None 取第一张。

    Returns:
        tuple[pd.DataFrame, str | None]: 表头已转字符串的数据与实际读取的 sheet 名
            （CSV 返回 None）。

    Raises:
        ApiError: 格式不支持、编码无法识别、sheet 不存在或含未计算公式时。
    """
    name = (filename or '').lower()
    used_sheet = None
    try:
        if name.endswith('.csv'):
            text, _ = _decode_csv(file_bytes)
            frame = pd.read_csv(StringIO(text), dtype=object)
        elif name.endswith('.xlsx'):
            used_sheet = _pick_sheet(file_bytes, sheet)
            formula_cells = _detect_formula_cells(file_bytes, used_sheet)
            if formula_cells:
                raise ApiError(
                    '文件含未计算的公式（如 '
                    f'{formula_cells[0]}），请在 Excel 中打开后「全选→复制→'
                    '选择性粘贴为值」再导入'
                )
            frame = pd.read_excel(
                BytesIO(file_bytes), dtype=object, sheet_name=used_sheet
            )
        else:
            raise ApiError('仅支持 .xlsx 与 .csv 文件')
    except ApiError:
        raise
    except Exception as exc:
        raise ApiError(f'文件解析失败：{exc}', 400)

    frame.columns = [str(column).strip() for column in frame.columns]
    raw_headers = _raw_headers(file_bytes, filename, sheet)
    if any(not column or column.startswith('Unnamed') for column in raw_headers):
        raise ApiError('表头不能为空')
    if len(set(raw_headers)) != len(raw_headers):
        raise ApiError('表头存在重复列名')
    if len(raw_headers) == len(frame.columns):
        frame.columns = raw_headers
    return frame.dropna(how='all').reset_index(drop=True), used_sheet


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


def infer_columns(file_bytes, filename, sheet=None):
    """
    推断导入文件的列定义。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名。
        sheet: xlsx 指定 sheet 名；None 取第一张。

    Returns:
        list[dict]: 每列含 display_name、field_type 与 sample_values。
    """
    frame, _ = _read_frame(file_bytes, filename, sheet)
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
                          field_overrides=None, sheet=None):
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
    columns = infer_columns(file_bytes, filename, sheet)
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
        meta, user, file_bytes, filename,
        allow_duplicates=True, commit=False, sheet=sheet,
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
        if field['field_type'] != 'attachment'
        and field['display_name'] not in headers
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
                    'headers': headers,
                    'values': [
                        None if pd.isna(item) else item
                        for item in series.tolist()
                    ],
                })
        if not row_error:
            rows.append(values)
    return rows, errors, fields


def _summarize_errors(errors, limit=3):
    """
    生成可直接塞进 toast 的错误摘要。

    只给"整批未写入"而不给原因，用户只能看到一句无信息量的话
    （阶段十二 Task9：用户报告导入只显示"服务器内部错误"）。
    这里把前几条错误拼进顶层 message，完整列表仍在 detail.errors。

    Args:
        errors: 校验错误列表。
        limit: 摘要最多引用几条。

    Returns:
        str: 中文摘要。
    """
    parts = []
    for item in errors[:limit]:
        parts.append(
            f"第 {item['row']} 行「{item['column']}」{item['reason']}"
        )
    more = len(errors) - limit
    suffix = f' 等共 {len(errors)} 处错误' if more > 0 else ''
    return f"导入校验失败，整批未写入：{'；'.join(parts)}{suffix}"


def import_rows(meta, user, file_bytes, filename, allow_duplicates=False,
                commit=True, sheet=None):
    """
    向已有表导入数据，全有或全无。

    Args:
        meta: 目标表元数据。
        user: 操作人。
        file_bytes: 文件字节。
        filename: 原始文件名。
        allow_duplicates: 是否允许与现有行完全重复。
        commit: 是否在成功后提交事务。
        sheet: xlsx 指定 sheet 名；None 取第一张。

    Returns:
        dict: imported、duplicate_rows、skipped 与实际读取的 sheet（CSV 为 None）。
    """
    frame, used_sheet = _read_frame(file_bytes, filename, sheet)
    if len(frame) > MAX_IMPORT_ROWS:
        raise ApiError(f'单次最多导入 {MAX_IMPORT_ROWS} 行')

    rows, errors, fields = _validate_frame(meta, frame)
    if errors:
        raise ApiError(
            _summarize_errors(errors),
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
    except DataError as exc:
        # 精确校验之外的最后一道网：数据层拒绝（如列长度/精度）按 400 返回，
        # 不再呈现为「服务器内部错误」。真正的编程错误仍走 500 并被测试守卫捕获。
        db.session.rollback()
        raise ApiError(f'导入失败：数据超出字段允许范围（{_db_reason(exc)}）', 400)
    except IntegrityError as exc:
        db.session.rollback()
        raise ApiError(f'导入失败：数据违反数据库约束（{_db_reason(exc)}）', 400)
    except Exception:
        db.session.rollback()
        raise
    return {
        'imported': len(rows),
        'sheet': used_sheet,
        'duplicate_rows': duplicate_rows,
        'skipped': 0,
    }


def build_error_report(errors, frame=None):
    """
    把错误列表导出为带红色标记的 xlsx。

    Args:
        errors: 每项含 row、column、reason，可含 headers 与 values。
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

    headers = list(frame.columns) if frame is not None else None
    if headers is None and errors and errors[0].get('headers'):
        headers = list(errors[0]['headers'])
    if headers:
        sheet = workbook.create_sheet('导入数据', 0)
        sheet.append(headers)
        header_index = {
            str(name): position + 1 for position, name in enumerate(headers)
        }
        for error in errors:
            values = error.get('values')
            if values is None:
                continue
            target_row = int(error['row'])
            for column, value in enumerate(values, start=1):
                sheet.cell(row=target_row, column=column, value=value)
            column = header_index.get(error['column'])
            if column is not None:
                sheet.cell(row=target_row, column=column).fill = RED_FILL

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
