"""HTTP 响应头工具测试。"""

from backend.utils.http import content_disposition


def test_content_disposition_encodes_chinese_filename():
    """中文文件名同时给出 ASCII 回退与 UTF-8 编码，响应头可安全编码。"""
    header = content_disposition('人员信息表_20261204.xlsx')

    assert header.encode('latin-1')
    assert header.startswith('attachment; filename="')
    assert "filename*=UTF-8''" in header
    assert '%E4%BA%BA%E5%91%98' in header


def test_content_disposition_supports_inline_preview():
    """在线预览使用 inline，并保留中文编码。"""
    header = content_disposition('说明.md', inline=True)

    assert header.startswith('inline;')
    assert '%E8%AF%B4%E6%98%8E' in header
