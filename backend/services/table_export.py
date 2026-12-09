"""资料表导出：xlsx、csv、含附件 zip。"""

import csv
import os
from datetime import date
from io import BytesIO, StringIO
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from ..errors import ApiError
from ..utils.paths import get_upload_folder
from ..models.attachment import Attachment
from .table_rows import list_rows
from .tables import active_fields

EXPORT_FORMATS = {'xlsx', 'csv'}
# 内部翻页批大小：**不是**用户可见上限，导出会循环翻页直到取全
EXPORT_PAGE_SIZE = 200

# 防呆上限（B6，2026-12-06 拍板）：默认 20 万行，0 表示不限制。
# 目的是挡住误操作（如误点导出百万行表），而不是限制正常使用，
# 因此提示语必须给出"如何调大"。
DEFAULT_MAX_EXPORT_ROWS = 200_000

# 超过该行数时在响应头提示前端"请稍候"
DEFAULT_EXPORT_HINT_ROWS = 50_000


def max_export_rows():
    """
    返回导出防呆上限。

    Returns:
        int: 行数上限；0 表示不限制。
    """
    raw = os.getenv('MAX_EXPORT_ROWS')
    if raw is None or str(raw).strip() == '':
        return DEFAULT_MAX_EXPORT_ROWS
    try:
        return max(int(str(raw).strip()), 0)
    except (TypeError, ValueError):
        return DEFAULT_MAX_EXPORT_ROWS


def export_hint_rows():
    """
    返回"提示请稍候"的行数阈值。

    Returns:
        int: 阈值；0 表示不提示。
    """
    raw = os.getenv('EXPORT_HINT_ROWS')
    if raw is None or str(raw).strip() == '':
        return DEFAULT_EXPORT_HINT_ROWS
    try:
        return max(int(str(raw).strip()), 0)
    except (TypeError, ValueError):
        return DEFAULT_EXPORT_HINT_ROWS


def export_filename(meta, fmt):
    """
    生成导出文件名。

    Args:
        meta: 表元数据。
        fmt: xlsx 或 csv。

    Returns:
        str: 形如 人员表_20261203.xlsx 的文件名。
    """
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


def _collect_rows(meta, filters, sort_by, sort_dir, row_ids=None):
    """
    读取全部导出数据（不分页）。

    Args:
        meta: 表元数据。
        filters: 筛选条件。
        sort_by: 排序列。
        sort_dir: 排序方向。
        row_ids: 选中行主键；非 None 时只读取这些行。

    Returns:
        list[dict]: 全部命中行。
    """
    items = []
    page = 1
    while True:
        rows, total = list_rows(
            meta, page=page, page_size=EXPORT_PAGE_SIZE,
            sort_by=sort_by, sort_dir=sort_dir, filters=filters,
            row_ids=row_ids,
        )
        items.extend(rows)
        if page * EXPORT_PAGE_SIZE >= total:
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
    has_attachment_field = any(
        field['field_type'] == 'attachment' for field in fields
    )
    if not has_attachment_field:
        # 没有附件字段时补一列“附件”，让默认槽位也能导出文件名
        headers.append('附件')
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
        if not has_attachment_field:
            items = attachments.get(row['id'], {}).get(None, [])
            values.append('\n'.join(item.filename for item in items) or None)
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
    return os.path.join(get_upload_folder(), attachment.stored_name)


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


# 导入模板里各类型的示例值，同时也是「这一列怎么填」的最短说明
TEMPLATE_SAMPLES = {
    'text': '示例文本',
    'textarea': '示例多行文本',
    'int': 1,
    'decimal': 12.5,
    'date': '2026-01-01',
    'datetime': '2026-01-01 09:00:00',
    'bool': '是',
    'select': None,          # 用该字段的第一个选项
    'attachment': '',        # 附件不能靠导入上传，留空
}


def build_template(meta, fmt='xlsx', sample=False):
    """
    生成「按当前表字段」的导入模板（表头与字段显示名完全一致）。

    为什么要模板（阶段十二 Task9）：用户导入时报「服务器内部错误」，
    根因之一是拿别的文件直接导入，表头对不上。提供模板把"该填什么列"
    变成可下载的事实，比文案提示更可靠。

    Args:
        meta: 表元数据。
        fmt: xlsx 或 csv。
        sample: 是否附带一行示例值。

    Returns:
        tuple[bytes, str, str]: 内容、文件名与 MIME。

    Raises:
        ApiError: 导出格式不支持时返回 400。
    """
    fmt = (fmt or 'xlsx').lower()
    if fmt not in EXPORT_FORMATS:
        raise ApiError('仅支持 xlsx 与 csv 模板')

    fields = active_fields(meta)
    if not fields:
        raise ApiError('该表没有可用字段，无法生成模板')
    headers = [field['display_name'] for field in fields]
    matrix = []
    if sample:
        matrix.append([
            _template_sample(field) for field in fields
        ])

    if fmt == 'xlsx':
        content = _to_xlsx(headers, matrix)
        mime = (
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    else:
        content = _to_csv(headers, matrix)
        mime = 'text/csv; charset=utf-8'
    node_name = meta.node.name if getattr(meta, 'node', None) else str(meta.id)
    unsafe = set(r'\/:*?"<>|')
    safe = ''.join(char for char in node_name if char not in unsafe).strip()
    filename = f'{safe or f"table_{meta.id}"}_导入模板.{fmt}'
    return content, filename, mime


def _template_sample(field):
    """
    按字段类型给出示例值。

    Args:
        field: 字段定义字典。

    Returns:
        object: 可直接写入单元格的示例值。
    """
    field_type = field['field_type']
    if field_type == 'select':
        options = field.get('options') or []
        return options[0] if options else ''
    return TEMPLATE_SAMPLES.get(field_type, '')


def count_export_rows(meta, filters=None, row_ids=None):
    """
    统计导出会涉及的行数（用于上限校验与响应头提示）。

    Args:
        meta: 表元数据。
        filters: 筛选条件。
        row_ids: 选中行主键；非 None 时只统计这些行并忽略 filters。

    Returns:
        int: 命中行数。
    """
    _, total = list_rows(
        meta, page=1, page_size=1, filters=filters, row_ids=row_ids
    )
    return int(total or 0)


def export_table(meta, user, fmt='xlsx', filters=None, sort_by=None,
                 sort_dir='asc', include_attachments=False, row_ids=None):
    """
    导出整表、筛选结果或选中行。

    Args:
        meta: 表元数据。
        user: 操作人，用于审计上下文。
        fmt: xlsx 或 csv。
        filters: 筛选条件。
        sort_by: 排序列。
        sort_dir: 排序方向。
        include_attachments: 是否打包附件。
        row_ids: 选中行主键；非 None 时只导出这些行并忽略 filters。

    Returns:
        tuple[bytes, str, str]: 内容、文件名与 MIME。
    """
    fmt = (fmt or 'xlsx').lower()
    if fmt not in EXPORT_FORMATS:
        raise ApiError('仅支持 xlsx 与 csv 导出')

    limit = max_export_rows()
    if limit:
        total = count_export_rows(meta, filters, row_ids)
        if total > limit:
            raise ApiError(
                f'本次导出 {total} 行，超过上限 {limit} 行；'
                '请先筛选范围，或由管理员调整环境变量 MAX_EXPORT_ROWS'
                '（设为 0 表示不限制）'
            )

    rows = _collect_rows(meta, filters, sort_by, sort_dir, row_ids)
    headers, matrix = _export_matrix(meta, rows)
    if fmt == 'xlsx':
        content = _to_xlsx(headers, matrix)
        mime = (
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    else:
        content = _to_csv(headers, matrix)
        mime = 'text/csv'

    base_name = export_filename(meta, fmt)
    if not include_attachments:
        return content, base_name, mime

    archive = _with_attachments(meta, rows, content, base_name)
    return (
        archive,
        base_name.rsplit('.', 1)[0] + '.zip',
        'application/zip',
    )
