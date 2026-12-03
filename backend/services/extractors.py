"""文档正文抽取：docx、pdf、txt、md。"""

import logging
import re
from dataclasses import dataclass
from io import BytesIO

from .document_files import extension_of

LOGGER = logging.getLogger(__name__)
MAX_TEXT_LENGTH = 5_000_000


@dataclass
class ExtractResult:
    """抽取结果。"""

    status: str
    text: str
    message: str = ''


def normalize_text(raw):
    """
    归一化正文：统一换行、压缩空白、去掉首尾空白。

    Args:
        raw: 原始文本。

    Returns:
        str: 归一化文本。
    """
    text = (raw or '').replace('\r\n', '\n').replace('\r', '\n')
    text = '\n'.join(line.strip() for line in text.split('\n'))
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _decode_bytes(data):
    """按 UTF-8、GBK、GB18030 顺序尝试解码。"""
    for encoding in ('utf-8-sig', 'utf-8', 'gbk', 'gb18030'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode('latin-1', errors='ignore')


def _extract_docx(data):
    """用 python-docx 抽取段落与表格文本。"""
    from docx import Document as DocxDocument

    document = DocxDocument(BytesIO(data))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append('\t'.join(cell.text for cell in row.cells))
    return '\n'.join(parts)


def _extract_pdf(data):
    """用 pdfplumber 抽取每页文本。"""
    import pdfplumber

    parts = []
    with pdfplumber.open(BytesIO(data)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or '')
    return '\n'.join(parts)


def extract_text(file_bytes, filename):
    """
    抽取文件正文。

    Args:
        file_bytes: 文件字节。
        filename: 原始文件名。

    Returns:
        ExtractResult: 状态为 ok/failed/skipped。
    """
    extension = extension_of(filename)
    if extension in ('txt', 'md'):
        text = normalize_text(_decode_bytes(file_bytes))
        return ExtractResult('ok', text[:MAX_TEXT_LENGTH])
    if extension == 'docx':
        try:
            text = _extract_docx(file_bytes)
        except Exception as exc:
            LOGGER.warning('docx 正文抽取失败：%s', exc)
            return ExtractResult('failed', '', f'docx 抽取失败：{exc}')
        return ExtractResult('ok', normalize_text(text)[:MAX_TEXT_LENGTH])
    if extension == 'pdf':
        try:
            text = _extract_pdf(file_bytes)
        except Exception as exc:
            LOGGER.warning('pdf 正文抽取失败：%s', exc)
            return ExtractResult('failed', '', f'pdf 抽取失败：{exc}')
        return ExtractResult('ok', normalize_text(text)[:MAX_TEXT_LENGTH])
    return ExtractResult('skipped', '', '该类型不参与正文索引')
