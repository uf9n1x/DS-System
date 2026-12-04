"""Excel/CSV 导入：类型推断、全有或全无写入、错误报告。"""

from io import BytesIO

import csv

import pandas as pd
from openpyxl import Workbook, load_workbook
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


def _raw_headers(file_bytes, filename):
    """
    直接读取文件第一行原始表头，避免 pandas 自动改名掩盖重复列。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名，用于判断格式。

    Returns:
        list[str]: 去首尾空白后的原始表头。
    """
    name = (filename or '').lower()
    if name.endswith('.xlsx'):
        workbook = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        try:
            sheet = workbook.worksheets[0]
            first_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())
        finally:
            workbook.close()
        headers = ['' if value is None else str(value).strip() for value in first_row]
    elif name.endswith('.csv'):
        text = file_bytes.decode('utf-8-sig', errors='replace')
        first_line = text.splitlines()[0] if text.splitlines() else ''
        headers = [cell.strip() for cell in next(csv.reader([first_line]))]
    else:
        raise ApiError('仅支持 .xlsx 与 .csv 文件')
    return headers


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
    raw_headers = _raw_headers(file_bytes, filename)
    if any(not column or column.startswith('Unnamed') for column in raw_headers):
        raise ApiError('表头不能为空')
    if len(set(raw_headers)) != len(raw_headers):
        raise ApiError('表头存在重复列名')
    if len(raw_headers) == len(frame.columns):
        frame.columns = raw_headers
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
