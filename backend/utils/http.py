"""HTTP 响应头工具。"""

import re
from urllib.parse import quote


def _ascii_fallback(filename):
    """
    生成只含 ASCII 的回退文件名。

    Args:
        filename (str): 原始文件名，可能含中文。

    Returns:
        str: 可安全写入 HTTP 头的 ASCII 文件名。
    """
    cleaned = re.sub(r'[^\x20-\x7e]', '_', filename)
    cleaned = cleaned.replace('"', '').replace('\\', '')
    if not cleaned:
        return 'download'
    if cleaned.strip('._- ') == '':
        _, dot, extension = cleaned.rpartition('.')
        if dot and extension:
            return f'download.{extension}'
        return 'download'
    return cleaned


def content_disposition(filename, inline=False):
    """
    生成兼容中文文件名的 Content-Disposition。

    HTTP 头按 latin-1 编码，直接放中文会让 WSGI 写响应时抛
    UnicodeEncodeError。这里同时给出 ASCII 回退名与 RFC 5987 的
    UTF-8 文件名，浏览器优先使用后者。

    Args:
        filename (str): 原始文件名。
        inline (bool): 是否在线预览而非下载。

    Returns:
        str: 可直接放入响应头的 Content-Disposition 值。
    """
    mode = 'inline' if inline else 'attachment'
    return (
        f"{mode}; filename=\"{_ascii_fallback(filename)}\"; "
        f"filename*=UTF-8''{quote(filename)}"
    )
