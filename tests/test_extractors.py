"""正文抽取：txt/md/docx/pdf 与失败降级。"""

from io import BytesIO

import pytest
from docx import Document as DocxDocument

from backend.services.extractors import ExtractResult, extract_text, normalize_text


def _docx_bytes(paragraphs):
    """生成含段落的 docx 字节。"""
    document = DocxDocument()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_txt_extracts_utf8_and_gbk():
    """txt 同时兼容 UTF-8 与 GBK。"""
    assert extract_text('你好'.encode('utf-8'), 'a.txt').text == '你好'
    assert extract_text('你好'.encode('gbk'), 'a.txt').text == '你好'


def test_md_is_treated_as_plain_text():
    """md 按纯文本读取，保留 Markdown 标记。"""
    result = extract_text('# 标题\n\n正文'.encode('utf-8'), 'a.md')
    assert result.status == 'ok'
    assert '# 标题' in result.text


def test_docx_extracts_paragraphs():
    """docx 抽取全部段落文本。"""
    data = _docx_bytes(['第一段', '第二段'])
    result = extract_text(data, 'a.docx')
    assert result.status == 'ok'
    assert '第一段' in result.text
    assert '第二段' in result.text


def test_pdf_extracts_text():
    """pdf 抽取正文。"""
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, 'Hello DS System')
    pdf.save()

    result = extract_text(buffer.getvalue(), 'a.pdf')

    assert result.status == 'ok'
    assert 'Hello DS System' in result.text


def test_binary_or_broken_file_fails_without_raising():
    """损坏文件返回 failed，不抛异常。"""
    result = extract_text(b'not a real pdf', 'broken.pdf')
    assert result.status == 'failed'
    assert result.message


def test_unsupported_extension_is_skipped():
    """xlsx/csv/图片/PPT/压缩包标记 skipped。"""
    for name in ('a.xlsx', 'a.csv', 'a.png', 'a.pptx', 'a.zip', 'a.7z'):
        result = extract_text(b'data', name)
        assert result.status == 'skipped'
        assert result.text == ''


def test_normalize_text_collapses_whitespace():
    """正文归一化压缩空行与首尾空白。"""
    raw = '  第一段 \r\n\r\n\r\n 第二段\t '
    assert normalize_text(raw) == '第一段\n\n第二段'
