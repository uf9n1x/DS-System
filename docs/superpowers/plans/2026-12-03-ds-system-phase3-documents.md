# DS-System 知识库 第三阶段实施计划：文档

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现文档节点：上传、版本保留与回滚、PDF 只读约束、txt/md 内置编辑、docx/pdf 正文抽取与预览接口。

**Architecture:** 文档元数据存 `documents`，每次上传生成 `document_versions`；文件本体存 `uploads/documents/<document_id>/`。正文抽取在请求内同步执行，失败只记 `extract_status='failed'`，不阻断上传。PDF 由服务层硬性拒绝新版本与内容替换。

**Tech Stack:** Python 3.11、Flask 3.0、SQLAlchemy 2.1、python-docx 1.1.2、pdfplumber 0.11.4、pytest 8.3.4。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** `docs/superpowers/plans/2026-12-02-ds-system-phase1-foundation.md`、`docs/superpowers/plans/2026-12-03-ds-system-phase2-tables.md`

## Global Constraints

- 所有命令在项目根目录执行，Python 统一用 `.venv\Scripts\python.exe`；安装依赖先 `.\.venv\Scripts\Activate.ps1` 再 `uv pip install`。
- 白名单：可预览 `docx`、`pdf`、`txt`、`md`、`jpg`、`jpeg`、`png`；仅下载 `xlsx`、`csv`、`pptx`、`ppt`、`zip`、`rar`、`7z`、`tar`、`gz`；`.doc` 及其余扩展名一律拒收。
- 仅下载类文件只支持上传、下载、版本管理与删除，不提供在线预览，不做正文抽取。
- 文档权限：预览/下载 `view`；上传新版本、改名、内置编辑 `edit`；删除文档、回滚 `manage`。
- PDF：不可上传新版本、不可替换正文；服务端必须拒绝，不能只靠前端隐藏按钮。
- 每个文档保留最近 10 个版本，超出清理最旧版本的文件与记录。
- 版本号从 1 开始连续递增，回滚本身生成新版本，不修改历史版本。
- 正文抽取：docx 用 `python-docx`，pdf 用 `pdfplumber`，txt/md 直接读取；xlsx/csv/图片/PPT/压缩包标记 `skipped`。
- 单文件上限 100MB；抽取失败不阻断上传，但要记录告警。
- 所有新增 Python 函数必须有中文 docstring。
- 每个任务结束运行对应 pytest；通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。

---

## 文件结构（第三阶段）

```text
backend/
├── models/
│   └── document.py             # documents / document_versions
├── services/
│   ├── document_files.py       # 白名单、存储路径、版本文件清理
│   ├── extractors.py           # 正文抽取
│   ├── documents.py            # 文档与版本领域逻辑
│   └── search.py               # 全局搜索（本阶段先做文档部分）
├── routes/
│   ├── documents.py            # /api/documents
│   └── search.py               # /api/search
└── scripts/
    └── migrate_phase3.py       # 建文档表

tests/
├── test_extractors.py
├── test_document_files.py
├── test_documents.py
├── test_documents_api.py
└── test_search_documents.py
```

---

### Task 1: 文档模型与文件白名单

**Files:**
- Create: `backend/models/document.py`
- Create: `backend/services/document_files.py`
- Create: `tests/test_document_files.py`
- Modify: `backend/models/__init__.py`

**Interfaces:**
- Produces: `Document`、`DocumentVersion`
- Produces: `ALLOWED_EXTENSIONS: dict[str, str]`
- Produces: `is_allowed(filename) -> bool`、`extension_of(filename) -> str`
- Produces: `document_dir(document_id) -> str`、`version_path(version) -> str`
- Produces: `save_version_file(document_id, stream, filename) -> tuple[str, int]`
- Produces: `remove_version_file(version) -> bool`

- [x] **Step 1: 写失败的白名单与模型测试**

`tests/test_document_files.py`：

```python
"""文档白名单、存储路径与版本文件测试。"""

import os

import pytest

from backend.errors import ApiError
from backend.models.document import Document, DocumentVersion
from backend.services.document_files import (
    ALLOWED_EXTENSIONS,
    document_dir,
    extension_of,
    is_allowed,
    remove_version_file,
    save_version_file,
    version_path,
)


def test_whitelist_matches_spec():
    """白名单与规格 6.1 完全一致。"""
    assert set(ALLOWED_EXTENSIONS) == {
        'docx', 'pdf', 'txt', 'md', 'jpg', 'jpeg', 'png',
        'xlsx', 'csv', 'pptx', 'ppt', 'zip', 'rar', '7z', 'tar', 'gz',
    }
    assert is_allowed('报告.docx')
    assert is_allowed('说明.PDF')
    assert is_allowed('汇报.pptx')
    assert is_allowed('归档.zip')
    assert is_allowed('素材.7z')
    assert not is_allowed('旧格式.doc')
    assert not is_allowed('可执行.exe')
    assert not is_allowed('无扩展名')


def test_extension_of_normalizes_case():
    """扩展名统一小写，无扩展名返回空串。"""
    assert extension_of('A.DOCX') == 'docx'
    assert extension_of('README') == ''


def test_document_dir_is_created(app):
    """文档目录按 document_id 创建。"""
    path = document_dir(42)
    assert path.replace('\\', '/').endswith('documents/42')
    assert os.path.isdir(path)


def test_save_version_file_returns_relative_name(app):
    """保存版本文件返回相对路径与大小。"""
    stored, size = save_version_file(7, b'hello', '说明.txt')
    assert size == 5
    assert stored.startswith('documents/7/')
    assert stored.endswith('_说明.txt')
    assert os.path.exists(version_path(DocumentVersion(stored_name=stored)))


def test_save_rejects_unsupported_extension(app):
    """不在白名单的文件必须拒绝。"""
    with pytest.raises(ApiError) as exc:
        save_version_file(7, b'x', 'old.doc')
    assert exc.value.status_code == 400
    assert '白名单' in exc.value.message


def test_remove_version_file_is_idempotent(app, db_session):
    """删除不存在的版本文件不报错。"""
    from tests.helpers import create_node

    node = create_node(db_session, '说明', 'document')
    document = Document(node_id=node.id, description=None, current_version_id=None)
    db_session.add(document)
    db_session.flush()
    version = DocumentVersion(
        document_id=document.id,
        version_no=1,
        filename='a.txt',
        stored_name='documents/999/missing.txt',
        size=1,
        mime='text/plain',
        extract_status='ok',
    )
    db_session.add(version)
    db_session.flush()

    assert remove_version_file(version) is False
    assert version_path(version).endswith('missing.txt')
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_document_files.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.models.document'`。

- [x] **Step 3: 实现文档模型**

`backend/models/document.py`：

```python
"""文档与版本模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from ..extensions import db


class Document(db.Model):
    """文档元数据，与 document 类型节点一一对应。"""

    __tablename__ = 'documents'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='文档主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,
        comment='对应的 document 类型节点 ID',
    )
    description = Column(Text, nullable=True, comment='文档说明')
    current_version_id = Column(BigInteger, nullable=True, comment='当前版本 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    node = db.relationship('Node', lazy='joined', foreign_keys=[node_id])
    versions = db.relationship(
        'DocumentVersion',
        backref='document',
        lazy='select',
        cascade='all, delete-orphan',
        order_by='DocumentVersion.version_no.desc()',
    )

    __table_args__ = ({'comment': '文档元数据表'},)

    def __repr__(self):
        return f"<Document {self.id} node={self.node_id}>"


class DocumentVersion(db.Model):
    """文档版本，一次上传一条。"""

    __tablename__ = 'document_versions'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='版本主键')
    document_id = Column(
        BigInteger,
        ForeignKey('documents.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='所属文档 ID',
    )
    version_no = Column(Integer, nullable=False, comment='版本号，从 1 递增')
    filename = Column(String(255), nullable=False, comment='原始文件名')
    stored_name = Column(
        String(255), nullable=False, comment='相对 UPLOAD_FOLDER 的存储路径'
    )
    size = Column(BigInteger, nullable=False, default=0, comment='文件字节数')
    mime = Column(String(100), nullable=True, comment='MIME 类型')
    content_text = Column(Text, nullable=True, comment='抽取的正文，用于全文检索')
    extract_status = Column(
        Enum('ok', 'failed', 'skipped', name='extract_status'),
        nullable=False,
        default='skipped',
        comment='正文抽取状态：ok 成功 / failed 失败 / skipped 跳过',
    )
    uploaded_by = Column(BigInteger, nullable=True, comment='上传人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='上传时间')

    __table_args__ = (
        UniqueConstraint('document_id', 'version_no', name='uq_document_version'),
        Index('ix_document_versions_doc_no', 'document_id', 'version_no'),
        {'comment': '文档版本表'},
    )

    def to_dict(self, include_content=False):
        """返回版本接口结构。"""
        payload = {
            'id': self.id,
            'version_no': self.version_no,
            'filename': self.filename,
            'size': self.size,
            'mime': self.mime,
            'extract_status': self.extract_status,
            'uploaded_by': self.uploaded_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_content:
            payload['content_text'] = self.content_text
        return payload
```

`backend/models/__init__.py` 追加：

```python
from .document import Document, DocumentVersion

__all__ += ['Document', 'DocumentVersion']
```

- [x] **Step 4: 实现文件服务**

`backend/services/document_files.py`：

```python
"""文档文件：白名单、存储路径与版本文件读写。"""

import os
import uuid

from werkzeug.utils import secure_filename

from ..config import UPLOAD_FOLDER
from ..errors import ApiError

MAX_DOCUMENT_SIZE = 100 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    'docx': 'preview',
    'pdf': 'preview',
    'txt': 'preview',
    'md': 'preview',
    'jpg': 'image',
    'jpeg': 'image',
    'png': 'image',
    'xlsx': 'attachment',
    'csv': 'attachment',
    'pptx': 'attachment',
    'ppt': 'attachment',
    'zip': 'attachment',
    'rar': 'attachment',
    '7z': 'attachment',
    'tar': 'attachment',
    'gz': 'attachment',
}

PREVIEWABLE = {'docx', 'pdf', 'txt', 'md', 'jpg', 'jpeg', 'png'}
PDF_EXTENSION = 'pdf'


def extension_of(filename):
    """
    返回小写扩展名。

    Args:
        filename: 原始文件名。

    Returns:
        str: 不含点的扩展名，无扩展名返回空串。
    """
    if not filename or '.' not in filename:
        return ''
    return filename.rsplit('.', 1)[1].strip().lower()


def is_allowed(filename):
    """
    判断扩展名是否在白名单内。

    Args:
        filename: 原始文件名。

    Returns:
        bool: 是否允许上传。
    """
    return extension_of(filename) in ALLOWED_EXTENSIONS


def is_pdf(filename):
    """判断是否为 PDF 文件。"""
    return extension_of(filename) == PDF_EXTENSION


def document_dir(document_id):
    """
    返回并创建文档存储目录。

    Args:
        document_id: 文档主键。

    Returns:
        str: 绝对目录路径。
    """
    path = os.path.join(UPLOAD_FOLDER, 'documents', str(document_id))
    os.makedirs(path, exist_ok=True)
    return path


def version_path(version):
    """
    返回版本文件的绝对路径。

    Args:
        version: DocumentVersion 对象。

    Returns:
        str: 绝对路径。
    """
    return os.path.join(UPLOAD_FOLDER, version.stored_name)


def save_version_file(document_id, stream, filename):
    """
    保存一个版本文件。

    Args:
        document_id: 文档主键。
        stream: 文件字节或文件对象。
        filename: 原始文件名。

    Returns:
        tuple[str, int]: 相对 stored_name 与字节大小。
    """
    if not is_allowed(filename):
        raise ApiError(
            '文件类型不在白名单内'
            '（docx/pdf/txt/md/jpg/jpeg/png/xlsx/csv/pptx/ppt/zip/rar/7z/tar/gz）',
            400,
        )
    data = stream.read() if hasattr(stream, 'read') else stream
    if not data:
        raise ApiError('不能上传空文件')
    if len(data) > MAX_DOCUMENT_SIZE:
        raise ApiError('单个文件不能超过 100MB', 413)

    original = (filename or '').strip() or 'unnamed'
    safe = secure_filename(original) or 'unnamed'
    stored = f'{uuid.uuid4().hex}_{safe}'
    path = os.path.join(document_dir(document_id), stored)
    with open(path, 'wb') as handle:
        handle.write(data)
    relative = os.path.join('documents', str(document_id), stored)
    return relative, len(data)


def remove_version_file(version):
    """
    删除版本文件。

    Args:
        version: DocumentVersion 对象。

    Returns:
        bool: 是否实际删除了文件。
    """
    path = version_path(version)
    if os.path.exists(path):
        os.remove(path)
        return True
    return False
```

- [x] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_document_files.py -v
```

预期：6 passed。

- [x] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 2: 正文抽取器

**Files:**
- Create: `backend/services/extractors.py`
- Create: `tests/test_extractors.py`
- Modify: `requirements.txt`

**Interfaces:**
- Produces: `ExtractResult(status, text, message)`
- Produces: `extract_text(file_bytes, filename) -> ExtractResult`
- Produces: `normalize_text(raw) -> str`

- [x] **Step 1: 安装依赖**

```powershell
.\.venv\Scripts\Activate.ps1
uv pip install "python-docx==1.1.2" "pdfplumber==0.11.4"
```

`requirements.txt` 追加：

```text

# 文档正文抽取
python-docx==1.1.2
pdfplumber==0.11.4
```

- [x] **Step 2: 写失败的抽取测试**

`tests/test_extractors.py`：

```python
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
```

- [x] **Step 3: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_extractors.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.extractors'`。

- [x] **Step 4: 实现抽取器**

`backend/services/extractors.py`：

```python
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
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _decode_bytes(data):
    """按 UTF-8、GBK、Latin-1 顺序尝试解码。"""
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
        return ExtractResult('ok', normalize_text(_decode_bytes(file_bytes))[:MAX_TEXT_LENGTH])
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
```

- [x] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_extractors.py -v
```

预期：7 passed。若本机缺 `reportlab`，执行 `uv pip install "reportlab==4.2.5"` 后重跑（仅测试依赖）。

- [x] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---
### Task 3: 文档领域服务（创建、版本、回滚、PDF 只读）

**Files:**
- Create: `backend/services/documents.py`
- Create: `tests/test_documents.py`

**Interfaces:**
- Consumes: `create_node`、`effective_permission`、`save_version_file`、`remove_version_file`、`extract_text`
- Produces: `MAX_VERSIONS = 10`
- Produces: `create_document(user, parent_id, title, stream, filename, description='') -> Document`
- Produces: `get_document(document_id, user, required='view') -> Document`
- Produces: `add_version(user, document, stream, filename, mime=None) -> DocumentVersion`
- Produces: `rollback_to(user, document, version_id) -> DocumentVersion`
- Produces: `save_text_content(user, document, content) -> DocumentVersion`
- Produces: `rename_document(user, document, title) -> str`
- Produces: `document_payload(document, user) -> dict`

- [x] **Step 1: 写失败的文档服务测试**

`tests/test_documents.py`：

```python
"""文档创建、版本保留、回滚、PDF 只读与内置编辑测试。"""

import pytest

from backend.errors import ApiError
from backend.extensions import db
from backend.models.document import Document, DocumentVersion
from backend.services.documents import (
    MAX_VERSIONS,
    add_version,
    create_document,
    document_payload,
    get_document,
    rename_document,
    rollback_to,
    save_text_content,
)
from tests.helpers import create_node, grant


@pytest.fixture()
def parent(db_session, make_user):
    """返回一个可写分类。"""
    admin = make_user('admin', role='admin')
    return create_node(db_session, '项目')


def test_create_document_makes_node_and_first_version(
    app, db_session, make_user, parent
):
    """新建文档同时产生 document 节点与版本 1。"""
    admin = make_user('admin', role='admin')

    document = create_document(
        admin, parent.id, '说明', b'hello', '说明.txt', '初始版本'
    )
    db_session.commit()

    assert document.node.node_type == 'document'
    assert document.node.name == '说明'
    assert document.versions[0].version_no == 1
    assert document.versions[0].extract_status == 'ok'
    assert document.current_version_id == document.versions[0].id


def test_create_document_rejects_unsupported_type(app, db_session, make_user, parent):
    """白名单外扩展名拒绝。"""
    admin = make_user('admin', role='admin')
    with pytest.raises(ApiError) as exc:
        create_document(admin, parent.id, '旧文档', b'x', 'a.doc')
    assert exc.value.status_code == 400


def test_create_document_requires_manage(app, db_session, make_user, parent):
    """无 manage 权限不能上传文档。"""
    user = make_user('bob')
    grant(db_session, parent, user.id, 'edit')
    with pytest.raises(ApiError) as exc:
        create_document(user, parent.id, '说明', b'x', 'a.txt')
    assert exc.value.status_code == 403


def test_add_version_increments_and_switches_current(
    app, db_session, make_user, parent
):
    """上传新版本后版本号递增，current 指向新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    version = add_version(admin, document, b'v2', 'a.txt')
    db_session.commit()

    assert version.version_no == 2
    assert document.current_version_id == version.id
    assert len(document.versions) == 2


def test_add_version_requires_edit(app, db_session, make_user, parent):
    """view 权限用户不能上传新版本。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        add_version(user, document, b'v2', 'a.txt')
    assert exc.value.status_code == 403


def test_pdf_rejects_new_version(app, db_session, make_user, parent):
    """PDF 不允许上传新版本，服务端硬性拒绝。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        add_version(admin, document, b'%PDF-1.4 new', 'a.pdf')

    assert exc.value.status_code == 400
    assert 'PDF' in exc.value.message


def test_pdf_rejects_text_content_edit(app, db_session, make_user, parent):
    """PDF 不允许用内置编辑器替换正文。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError):
        save_text_content(admin, document, '替换正文')


def test_versions_are_pruned_to_ten(app, db_session, make_user, parent):
    """超过 10 个版本时清理最旧版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()
    for index in range(2, MAX_VERSIONS + 4):
        add_version(admin, document, f'v{index}'.encode(), 'a.txt')
        db_session.commit()

    db_session.expire_all()
    fresh = db_session.get(Document, document.id)
    numbers = sorted(item.version_no for item in fresh.versions)

    assert len(numbers) == MAX_VERSIONS
    assert numbers[0] == 4
    assert numbers[-1] == 13


def test_rollback_creates_new_version_with_old_content(
    app, db_session, make_user, parent
):
    """回滚复制旧版本内容，生成新版本号。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'first', 'a.txt')
    db_session.commit()
    second = add_version(admin, document, b'second', 'a.txt')
    db_session.commit()
    first = document.versions[-1]

    rolled = rollback_to(admin, document, first.id)
    db_session.commit()

    assert rolled.version_no == 3
    assert rolled.content_text == 'first'
    assert document.current_version_id == rolled.id


def test_rollback_requires_manage(app, db_session, make_user, parent):
    """回滚需要 manage 权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'first', 'a.txt')
    grant(db_session, parent, user.id, 'edit')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        rollback_to(user, document, document.versions[0].id)
    assert exc.value.status_code == 403


def test_rollback_rejects_pdf(app, db_session, make_user, parent):
    """PDF 不可回滚，避免变相生成新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '报告', b'%PDF-1.4', 'a.pdf')
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        rollback_to(admin, document, document.versions[0].id)
    assert exc.value.status_code == 400


def test_save_text_content_creates_version(app, db_session, make_user, parent):
    """txt/md 内置编辑保存生成新版本。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    version = save_text_content(admin, document, '  网页编辑后的内容  ')
    db_session.commit()

    assert version.version_no == 2
    assert version.content_text == '网页编辑后的内容'
    assert version.filename == '说明.txt'


def test_rename_document_keeps_same_title(app, db_session, make_user, parent):
    """同名重命名不报冲突，文档允许重名。"""
    admin = make_user('admin', role='admin')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    db_session.commit()

    old = rename_document(admin, document, '说明')
    assert old == '说明'


def test_document_payload_includes_versions_and_permission(
    app, db_session, make_user, parent
):
    """详情结构包含版本列表与当前用户权限。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    payload = document_payload(document, user)

    assert payload['permission'] == 'view'
    assert payload['versions'][0]['version_no'] == 1
    assert payload['is_pdf'] is False


def test_get_document_hides_confidential(app, db_session, make_user, parent):
    """保密文档对无权限用户返回 404。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    document = create_document(admin, parent.id, '说明', b'v1', 'a.txt')
    parent.is_confidential = True
    db_session.commit()

    with pytest.raises(ApiError) as exc:
        get_document(document.id, user, 'view')
    assert exc.value.status_code == 404
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_documents.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.documents'`。

- [x] **Step 3: 实现文档服务**

`backend/services/documents.py`：

```python
"""文档领域服务：创建、版本、回滚、内置编辑。"""

from datetime import datetime

from ..errors import ApiError
from ..extensions import db
from ..models.document import Document, DocumentVersion
from ..models.node import NODE_DOCUMENT, Node
from .acl import effective_permission, is_hidden_by_confidential, permission_at_least
from .document_files import (
    PREVIEWABLE,
    extension_of,
    is_pdf,
    remove_version_file,
    save_version_file,
    version_path,
)
from .extractors import extract_text
from .nodes import create_node, get_node, rename_node

MAX_VERSIONS = 10


def _node_of(document):
    """返回文档对应节点。"""
    return db.session.get(Node, document.node_id)


def _require(document, user, required):
    """校验用户对文档节点的权限。"""
    node = _node_of(document)
    if node is None or node.deleted_at is not None:
        raise ApiError('文档不存在', 404)
    permission = effective_permission(user, node)
    if permission is None:
        if is_hidden_by_confidential(node):
            raise ApiError('文档不存在', 404)
        raise ApiError('没有访问该文档的权限', 403)
    if not permission_at_least(permission, required):
        raise ApiError('没有执行该操作的权限', 403)
    return node, permission


def _next_version_no(document):
    """返回下一个版本号。"""
    current = max((item.version_no for item in document.versions), default=0)
    return current + 1


def _store_version(document, user, data, filename, mime, status, text):
    """
    落盘并写入一条版本记录。

    Args:
        document: Document 对象。
        user: 操作人。
        data: 文件字节。
        filename: 展示文件名。
        mime: MIME 类型。
        status: 抽取状态。
        text: 抽取正文。

    Returns:
        DocumentVersion: 新版本。
    """
    stored, size = save_version_file(document.id, data, filename)
    version = DocumentVersion(
        version_no=_next_version_no(document),
        filename=filename,
        stored_name=stored,
        size=size,
        mime=mime,
        content_text=text or None,
        extract_status=status,
        uploaded_by=user.id,
    )
    document.versions.append(version)
    db.session.flush()
    document.current_version_id = version.id
    return version


def _prune_versions(document):
    """只保留最近 MAX_VERSIONS 个版本。"""
    ordered = sorted(document.versions, key=lambda item: item.version_no, reverse=True)
    for old in ordered[MAX_VERSIONS:]:
        remove_version_file(old)
        db.session.delete(old)
    db.session.flush()


def create_document(user, parent_id, title, stream, filename, description=''):
    """
    新建文档条目并写入首个版本。

    Args:
        user: 操作人。
        parent_id: 父分类节点 ID。
        title: 文档标题。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        description: 文档说明。

    Returns:
        Document: 新建的文档。
    """
    data = stream.read() if hasattr(stream, 'read') else stream
    extension = extension_of(filename)
    if not extension:
        raise ApiError('文件必须带扩展名')

    node = create_node(user, parent_id, NODE_DOCUMENT, title)
    document = Document(
        node_id=node.id,
        description=(description or '').strip() or None,
    )
    db.session.add(document)
    db.session.flush()

    result = extract_text(data, filename)
    _store_version(document, user, data, filename, None, result.status, result.text)
    db.session.flush()
    return document


def get_document(document_id, user, required='view'):
    """
    读取文档并校验权限。

    Args:
        document_id: 文档主键。
        user: 当前用户。
        required: 要求的最低权限。

    Returns:
        Document: 文档对象。
    """
    document = db.session.get(Document, document_id)
    if document is None:
        raise ApiError('文档不存在', 404)
    _require(document, user, required)
    return document


def _current_extension(document):
    """返回当前版本的扩展名。"""
    if not document.current_version_id:
        return ''
    version = db.session.get(DocumentVersion, document.current_version_id)
    return extension_of(version.filename) if version else ''


def add_version(user, document, stream, filename, mime=None):
    """
    上传新版本。

    Args:
        user: 操作人。
        document: Document 对象。
        stream: 文件字节或文件对象。
        filename: 原始文件名。
        mime: MIME 类型。

    Returns:
        DocumentVersion: 新版本。
    """
    node, _ = _require(document, user, 'edit')
    if is_pdf(filename) or _current_extension(document) == 'pdf':
        raise ApiError('PDF 文档不可上传新版本', 400)

    data = stream.read() if hasattr(stream, 'read') else stream
    result = extract_text(data, filename)
    version = _store_version(
        document, user, data, filename, mime, result.status, result.text
    )
    _prune_versions(document)
    node.updated_by = user.id
    db.session.flush()
    return version


def rollback_to(user, document, version_id):
    """
    回滚到指定版本，回滚本身生成新版本。

    Args:
        user: 操作人。
        document: Document 对象。
        version_id: 目标版本主键。

    Returns:
        DocumentVersion: 新生成的版本。
    """
    _require(document, user, 'manage')
    target = db.session.get(DocumentVersion, version_id)
    if target is None or target.document_id != document.id:
        raise ApiError('版本不存在', 404)
    if is_pdf(target.filename):
        raise ApiError('PDF 文档不可回滚生成新版本', 400)
    with open(version_path(target), 'rb') as handle:
        data = handle.read()

    version = _store_version(
        document, user, data, target.filename, target.mime,
        target.extract_status, target.content_text,
    )
    _prune_versions(document)
    db.session.flush()
    return version


def save_text_content(user, document, content):
    """
    txt/md 内置编辑器保存，生成新版本。

    Args:
        user: 操作人.
        document: Document 对象。
        content: 新正文。

    Returns:
        DocumentVersion: 新版本。
    """
    _require(document, user, 'edit')
    extension = _current_extension(document)
    if extension not in ('txt', 'md'):
        raise ApiError('只有 txt/md 支持网页内编辑', 400)
    if content is None or not str(content).strip():
        raise ApiError('内容不能为空')

    text = str(content).strip()
    node = _node_of(document)
    filename = f'{node.name}.{extension}'
    version = _store_version(
        document, user, text.encode('utf-8'), filename,
        'text/markdown' if extension == 'md' else 'text/plain',
        'ok', text,
    )
    _prune_versions(document)
    db.session.flush()
    return version


def rename_document(user, document, title):
    """
    重命名文档标题。

    Args:
        user: 操作人。
        document: Document 对象。
        title: 新标题。

    Returns:
        str: 旧标题。
    """
    node, _ = _require(document, user, 'edit')
    return rename_node(user, node, title)


def document_payload(document, user):
    """
    序列化文档详情。

    Args:
        document: Document 对象。
        user: 当前用户。

    Returns:
        dict: 含节点、权限、版本与 PDF 标记。
    """
    node = _node_of(document)
    permission = effective_permission(user, node)
    current = (
        db.session.get(DocumentVersion, document.current_version_id)
        if document.current_version_id else None
    )
    return {
        'id': document.id,
        'node_id': document.node_id,
        'title': node.name,
        'description': document.description,
        'filename': current.filename if current else None,
        'extract_status': current.extract_status if current else None,
        'permission': permission,
        'is_pdf': bool(current and is_pdf(current.filename)),
        'can_preview': bool(
            current and extension_of(current.filename) in PREVIEWABLE
        ),
        'can_edit_text': bool(
            current and extension_of(current.filename) in ('txt', 'md')
            and permission_at_least(permission, 'edit')
        ),
        'current_version': current.to_dict(include_content=True) if current else None,
        'versions': [item.to_dict() for item in document.versions],
        'created_at': document.created_at.isoformat() if document.created_at else None,
        'updated_at': document.updated_at.isoformat() if document.updated_at else None,
    }
```

- [x] **Step 4: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_documents.py -v
```

预期：15 passed。

- [x] **Step 5: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 4: 文档 API 与回收站清理

**Files:**
- Create: `backend/routes/documents.py`
- Create: `tests/test_documents_api.py`
- Modify: `backend/app.py`（注册 `documents` 蓝图）
- Modify: `backend/services/recycle_bin.py`（注册 document 清理处理器）

**Interfaces:**
- Consumes: `create_document`、`get_document`、`add_version`、`rollback_to`、`save_text_content`、`rename_document`、`document_payload`、`version_path`
- Produces: `/api/documents` 下全部端点（规格 13.4）
- Produces: `purge_document_nodes(nodes)`

- [x] **Step 1: 写失败的文档 API 测试**

`tests/test_documents_api.py`：

```python
"""文档接口端到端测试。"""

from io import BytesIO

from backend.models.document import Document, DocumentVersion


def _category(client, headers, name='项目'):
    """通过接口建分类。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']


def _document(client, headers, parent_id, title='说明', content=b'hello'):
    """通过接口上传文档。"""
    response = client.post('/api/documents', data={
        'parent_id': str(parent_id),
        'title': title,
        'file': (BytesIO(content), f'{title}.txt'),
    }, headers=headers, content_type='multipart/form-data')
    assert response.status_code == 201, response.get_json()
    return response.get_json()['document']


def test_document_upload_and_detail(client, login, make_user):
    """上传后详情包含版本与权限。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    detail = client.get(f"/api/documents/{document['id']}", headers=headers)

    assert detail.status_code == 200
    payload = detail.get_json()['document']
    assert payload['permission'] == 'manage'
    assert payload['versions'][0]['version_no'] == 1
    assert payload['is_pdf'] is False
    assert payload['can_edit_text'] is True


def test_upload_new_version_endpoint(client, login, make_user):
    """上传新版本后版本号递增。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    response = client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'v2'), '说明.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert response.status_code == 201
    assert response.get_json()['version']['version_no'] == 2


def test_pdf_new_version_rejected_by_api(client, login, make_user):
    """PDF 上传新版本返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    response = client.post('/api/documents', data={
        'parent_id': str(category['id']),
        'title': '报告',
        'file': (BytesIO(b'%PDF-1.4'), '报告.pdf'),
    }, headers=headers, content_type='multipart/form-data')
    document = response.get_json()['document']

    denied = client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'%PDF-1.4 new'), '报告.pdf')},
        headers=headers,
        content_type='multipart/form-data',
    )

    assert denied.status_code == 400
    assert 'PDF' in denied.get_json()['error']


def test_download_specific_version(client, login, make_user):
    """按版本下载返回原始内容。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'], content=b'first')
    version = document['versions'][0]

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/download",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.data == b'first'
    assert 'attachment' in response.headers['Content-Disposition']


def test_preview_requires_view_permission(client, login, make_user):
    """无 view 权限预览返回 403。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    version = document['versions'][0]

    headers = login(user)
    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 403


def test_preview_streams_inline(client, login, make_user):
    """有权限时预览返回 inline 响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    version = document['versions'][0]

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 200
    assert 'inline' in response.headers['Content-Disposition']


def test_preview_rejects_download_only_types(client, login, make_user):
    """PPT 与压缩包不支持在线预览，返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)

    for filename in ('汇报.pptx', '归档.zip'):
        response = client.post('/api/documents', data={
            'parent_id': str(category['id']),
            'title': filename,
            'file': (BytesIO(b'payload'), filename),
        }, headers=headers, content_type='multipart/form-data')
        assert response.status_code == 201, response.get_json()
        document = response.get_json()['document']
        version = document['versions'][0]

        preview = client.get(
            f"/api/documents/{document['id']}/versions/{version['id']}/preview",
            headers=headers,
        )
        assert preview.status_code == 400
        assert '不支持在线预览' in preview.get_json()['error']

        download = client.get(
            f"/api/documents/{document['id']}/versions/{version['id']}/download",
            headers=headers,
        )
        assert download.status_code == 200
        assert download.data == b'payload'


def test_preview_serves_image_inline(client, login, make_user):
    """图片走浏览器原生预览，返回 image/* 的 inline 响应。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    png = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
        b'\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
    )

    created = client.post('/api/documents', data={
        'parent_id': str(category['id']),
        'title': '现场照片',
        'file': (BytesIO(png), '现场照片.png'),
    }, headers=headers, content_type='multipart/form-data')
    assert created.status_code == 201, created.get_json()
    document = created.get_json()['document']
    version = document['versions'][0]
    assert document['can_preview'] is True

    response = client.get(
        f"/api/documents/{document['id']}/versions/{version['id']}/preview",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.mimetype.startswith('image/')
    assert response.data == png


def test_save_text_content_endpoint(client, login, make_user):
    """内置编辑保存生成新版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    response = client.put(
        f"/api/documents/{document['id']}/content",
        json={'content': '网页编辑'},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.get_json()['version']['version_no'] == 2
    assert response.get_json()['version']['content_text'] == '网页编辑'


def test_rollback_endpoint(client, login, make_user):
    """回滚生成新版本。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'], content=b'first')
    client.post(
        f"/api/documents/{document['id']}/versions",
        data={'file': (BytesIO(b'second'), '说明.txt')},
        headers=headers,
        content_type='multipart/form-data',
    )
    first = document['versions'][0]

    response = client.post(
        f"/api/documents/{document['id']}/versions/{first['id']}/rollback",
        headers=headers,
    )

    assert response.status_code == 201
    assert response.get_json()['version']['version_no'] == 3


def test_rename_and_delete_document(client, login, make_user, db_session):
    """改名生效，删除进入回收站。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])

    renamed = client.put(
        f"/api/documents/{document['id']}",
        json={'title': '新标题', 'description': '新说明'},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.get_json()['document']['title'] == '新标题'

    deleted = client.delete(f"/api/documents/{document['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.get_json()['batch_id']
    db_session.expire_all()
    assert db_session.get(Document, document['id']).node.deleted_at is not None


def test_delete_document_requires_manage(client, login, make_user):
    """edit 权限用户不能删除文档。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    admin_headers = login(admin)
    category = _category(client, admin_headers)
    document = _document(client, admin_headers, category['id'])
    client.post(f"/api/nodes/{category['id']}/acl", json={
        'principal_type': 'user', 'principal_id': user.id, 'permission': 'edit',
    }, headers=admin_headers)

    headers = login(user)
    response = client.delete(f"/api/documents/{document['id']}", headers=headers)

    assert response.status_code == 403


def test_purge_document_removes_versions_and_files(
    client, login, make_user, db_session
):
    """彻底删除文档时版本文件与记录一起清理。"""
    from backend.services.recycle_bin import purge_batch
    from backend.services.document_files import version_path

    admin = make_user('admin', role='admin')
    headers = login(admin)
    category = _category(client, headers)
    document = _document(client, headers, category['id'])
    version_id = document['versions'][0]['id']
    version = db_session.get(DocumentVersion, version_id)
    path = version_path(version)

    deleted = client.delete(f"/api/documents/{document['id']}", headers=headers)
    purge_batch(admin, deleted.get_json()['batch_id'], '说明')
    db_session.commit()

    assert db_session.get(Document, document['id']) is None
    assert not __import__('os').path.exists(path)
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_documents_api.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.routes.documents'`。

- [x] **Step 3: 实现文档路由**

`backend/routes/documents.py`：

```python
"""文档接口。"""

import os

from flask import Blueprint, Response, jsonify, request, send_file

from ..errors import ApiError
from ..extensions import db
from ..models.document import DocumentVersion
from ..services.audit import record_audit
from ..services.document_files import (
    PREVIEWABLE,
    extension_of,
    is_pdf,
    version_path,
)
from ..services.documents import (
    add_version,
    create_document,
    document_payload,
    get_document,
    rename_document,
    rollback_to,
    save_text_content,
)
from ..services.nodes import get_node, soft_delete_subtree
from ..utils.auth import get_current_user

bp = Blueprint('documents', __name__, url_prefix='/api/documents')


def _read_upload():
    """读取必填的上传文件。"""
    upload = request.files.get('file')
    if upload is None or not upload.filename:
        raise ApiError('请选择要上传的文件')
    return upload, upload.filename


def _content_disposition(filename, inline=False):
    """生成兼容中文文件名的 Content-Disposition。"""
    from urllib.parse import quote

    mode = 'inline' if inline else 'attachment'
    return f"{mode}; filename*=UTF-8''{quote(filename)}"


@bp.route('', methods=['POST'], strict_slashes=False)
def create_document_endpoint():
    """新建文档并上传首个版本。"""
    user = get_current_user()
    upload, filename = _read_upload()
    parent_id = request.form.get('parent_id', type=int)
    title = (request.form.get('title') or '').strip()
    if not title:
        title = os.path.splitext(filename)[0]

    document = create_document(
        user, parent_id, title, upload, filename,
        request.form.get('description', ''),
    )
    record_audit(
        'document.create',
        target_type='document',
        target_id=document.id,
        target_name=title,
        detail={'filename': filename},
        user=user,
    )
    db.session.commit()
    return jsonify({'document': document_payload(document, user)}), 201


@bp.route('/<int:document_id>', methods=['GET'], strict_slashes=False)
def document_detail(document_id):
    """返回文档元数据、版本列表与权限。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    return jsonify({'document': document_payload(document, user)}), 200


@bp.route('/<int:document_id>', methods=['PUT'], strict_slashes=False)
def update_document(document_id):
    """修改标题与说明。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    old_title = None
    if 'title' in data:
        old_title = rename_document(user, document, data['title'])
    if 'description' in data:
        document.description = (data['description'] or '').strip() or None
    record_audit(
        'document.update',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'old_title': old_title},
        user=user,
    )
    db.session.commit()
    return jsonify({'document': document_payload(document, user)}), 200


@bp.route('/<int:document_id>', methods=['DELETE'], strict_slashes=False)
def delete_document(document_id):
    """软删除文档节点。"""
    user = get_current_user()
    document = get_document(document_id, user, 'manage')
    node = get_node(document.node_id)
    batch_id, deleted_count = soft_delete_subtree(user, node)
    record_audit(
        'document.delete',
        target_type='document',
        target_id=document.id,
        target_name=node.name,
        detail={'batch_id': batch_id},
        user=user,
    )
    db.session.commit()
    return jsonify({'batch_id': batch_id, 'deleted_count': deleted_count}), 200


@bp.route('/<int:document_id>/versions', methods=['POST'], strict_slashes=False)
def upload_version(document_id):
    """上传新版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    upload, filename = _read_upload()
    version = add_version(user, document, upload, filename, upload.mimetype)
    record_audit(
        'document.version.upload',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no, 'filename': filename},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict()}), 201


def _version_of(document, version_id):
    """取属于该文档的版本。"""
    version = db.session.get(DocumentVersion, version_id)
    if version is None or version.document_id != document.id:
        raise ApiError('版本不存在', 404)
    return version


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/download',
    methods=['GET'],
    strict_slashes=False,
)
def download_version(document_id, version_id):
    """下载指定版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    version = _version_of(document, version_id)
    record_audit(
        'document.download',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()
    return send_file(
        version_path(version),
        mimetype=version.mime or 'application/octet-stream',
        as_attachment=True,
        download_name=version.filename,
    )


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/preview',
    methods=['GET'],
    strict_slashes=False,
)
def preview_version(document_id, version_id):
    """预览指定版本；仅下载类文件拒绝预览。"""
    user = get_current_user()
    document = get_document(document_id, user, 'view')
    version = _version_of(document, version_id)
    extension = extension_of(version.filename)
    if extension not in PREVIEWABLE:
        raise ApiError('该文件类型不支持在线预览，请下载查看', 400)
    record_audit(
        'document.preview',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()

    if extension in ('txt', 'md'):
        return Response(
            version.content_text or '',
            mimetype='text/plain; charset=utf-8',
            headers={
                'Content-Disposition': _content_disposition(version.filename, True)
            },
        )
    if extension in ('jpg', 'jpeg', 'png'):
        return send_file(
            version_path(version),
            mimetype=version.mime or f'image/{extension}',
            as_attachment=False,
            download_name=version.filename,
        )
    return send_file(
        version_path(version),
        mimetype=version.mime or (
            'application/pdf' if is_pdf(version.filename) else None
        ),
        as_attachment=False,
        download_name=version.filename,
    )


@bp.route(
    '/<int:document_id>/versions/<int:version_id>/rollback',
    methods=['POST'],
    strict_slashes=False,
)
def rollback_version(document_id, version_id):
    """回滚到指定版本。"""
    user = get_current_user()
    document = get_document(document_id, user, 'manage')
    _version_of(document, version_id)
    version = rollback_to(user, document, version_id)
    record_audit(
        'document.rollback',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'from_version': version_id, 'new_version': version.version_no},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict()}), 201


@bp.route('/<int:document_id>/content', methods=['PUT'], strict_slashes=False)
def save_content(document_id):
    """txt/md 内置编辑器保存。"""
    user = get_current_user()
    document = get_document(document_id, user, 'edit')
    data = request.get_json(silent=True) or {}
    version = save_text_content(user, document, data.get('content'))
    record_audit(
        'document.content.save',
        target_type='document',
        target_id=document.id,
        target_name=document.node.name,
        detail={'version_no': version.version_no},
        user=user,
    )
    db.session.commit()
    return jsonify({'version': version.to_dict(include_content=True)}), 200
```

在 `backend/app.py` 的 `_register_blueprints` 中注册：

```python
from .routes.documents import bp as documents_bp

app.register_blueprint(documents_bp)
```

- [x] **Step 4: 接入回收站清理**

在 `backend/services/recycle_bin.py` 末尾追加：

```python
def purge_document_nodes(nodes):
    """
    彻底删除文档：先删版本文件，再删文档与版本记录。

    Args:
        nodes: 属于 document 类型的节点列表。
    """
    from ..models.document import Document, DocumentVersion
    from .document_files import remove_version_file

    documents = Document.query.filter(
        Document.node_id.in_([node.id for node in nodes])
    ).all()
    for document in documents:
        versions = DocumentVersion.query.filter_by(document_id=document.id).all()
        for version in versions:
            remove_version_file(version)
            db.session.delete(version)
        db.session.delete(document)
    db.session.flush()


register_purge_handler('document', purge_document_nodes)
```

- [x] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_documents_api.py -v
```

预期：13 passed。

- [x] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

### Task 5: 文档检索与全局搜索

**Files:**
- Create: `backend/services/search.py`
- Create: `backend/routes/search.py`
- Create: `tests/test_search_documents.py`
- Modify: `backend/app.py`（注册 `search` 蓝图）

**Interfaces:**
- Consumes: `effective_permission_map`、`active_fields`、`Node`、`Document`、`TableMeta`
- Produces: `SNIPPET_RADIUS = 30`
- Produces: `build_snippet(text, keyword, radius=30) -> str`
- Produces: `search_documents(user, keyword, limit=20) -> list[dict]`
- Produces: `search_categories(user, keyword, limit=20) -> list[dict]`
- Produces: `search_tables(user, keyword, limit=20) -> list[dict]`
- Produces: `global_search(user, keyword, limit=20) -> dict`
- Produces: `GET /api/search?q=`

- [x] **Step 1: 写失败的搜索测试**

`tests/test_search_documents.py`：

```python
"""全局搜索：分类、表、文档正文与权限裁剪。"""

import pytest

from backend.models.document import Document, DocumentVersion
from backend.services.documents import create_document
from backend.services.search import (
    build_snippet,
    global_search,
    search_categories,
    search_documents,
)
from backend.services.tables import create_table
from tests.helpers import create_node, grant


def test_build_snippet_centers_keyword():
    """摘要保留关键词前后 30 字。"""
    text = '前' * 50 + '关键词' + '后' * 50
    snippet = build_snippet(text, '关键词')
    assert '关键词' in snippet
    assert len(snippet) <= 30 * 2 + len('关键词') + 4
    assert snippet.startswith('…')
    assert snippet.endswith('…')


def test_build_snippet_handles_short_text():
    """短文本不添加省略号。"""
    assert build_snippet('关键词', '关键词') == '关键词'


def test_search_categories_only_returns_visible(app, db_session, make_user):
    """分类搜索只返回有 view 权限的节点。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    visible = create_node(db_session, '重点人库')
    create_node(db_session, '重点人库内部', parent=visible)
    hidden = create_node(db_session, '重点人库密档', is_confidential=True)
    grant(db_session, visible, user.id, 'view')
    db_session.commit()

    results = search_categories(user, '重点人库')

    ids = [item['id'] for item in results]
    assert visible.id in ids
    assert hidden.id not in ids


def test_search_documents_hits_title_and_content(app, db_session, make_user):
    """文档标题与正文都能命中。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目')
    create_document(admin, parent.id, '研判报告', '这里是现场照片说明'.encode(), 'a.txt')
    grant(db_session, parent, user.id, 'view')
    db_session.commit()

    by_title = search_documents(user, '研判')
    by_content = search_documents(user, '现场照片')

    assert by_title and by_title[0]['title'] == '研判报告'
    assert by_content and '现场照片' in by_content[0]['snippet']


def test_search_documents_hides_confidential(app, db_session, make_user):
    """保密文档对无权限用户不参与搜索。"""
    admin = make_user('admin', role='admin')
    user = make_user('bob')
    parent = create_node(db_session, '项目', is_confidential=True)
    create_document(admin, parent.id, '受保护报告', '受保护正文'.encode(), 'a.txt')
    db_session.commit()

    assert search_documents(user, '受保护') == []


def test_global_search_groups_by_type(app, db_session, make_user):
    """全局搜索按分类、表、文档分组。"""
    admin = make_user('admin', role='admin')
    parent = create_node(db_session, '项目')
    create_table(admin, parent.id, '人员表', '', [
        {'display_name': '姓名', 'field_type': 'text'},
    ])
    create_document(admin, parent.id, '说明', b'人员表使用说明', 'a.txt')
    db_session.commit()

    result = global_search(admin, '人员表')

    assert result['tables'][0]['title'] == '人员表'
    assert result['documents'][0]['title'] == '说明'
    assert 'categories' in result


def test_search_api_requires_query(client, login, make_user):
    """空关键词返回 400。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/search?q=', headers=headers)

    assert response.status_code == 400


def test_search_api_returns_grouped_result(client, login, make_user):
    """接口返回三组结果与总数。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)
    parent = create_node_from_api(client, headers, '项目')
    client.post('/api/documents', data={
        'parent_id': str(parent['id']),
        'title': '项目说明',
        'file': (__import__('io').BytesIO(b'项目说明正文'), 'a.txt'),
    }, headers=headers, content_type='multipart/form-data')

    response = client.get('/api/search?q=项目', headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['total'] >= 2
    assert payload['categories']


def create_node_from_api(client, headers, name):
    """通过接口建根分类，供搜索用例使用。"""
    response = client.post('/api/nodes', json={
        'parent_id': None, 'node_type': 'category', 'name': name,
    }, headers=headers)
    assert response.status_code == 201
    return response.get_json()['node']
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_search_documents.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.search'`。

- [x] **Step 3: 实现搜索服务**

`backend/services/search.py`：

```python
"""全局搜索：分类、表显示名、表数据、文档标题与正文。"""

from sqlalchemy import or_, text

from ..extensions import db
from ..models.document import Document, DocumentVersion
from ..models.node import NODE_CATEGORY, NODE_DOCUMENT, NODE_TABLE, Node
from ..models.table_meta import TableMeta
from .acl import effective_permission_map
from .tables import active_fields

SNIPPET_RADIUS = 30


def build_snippet(content, keyword, radius=SNIPPET_RADIUS):
    """
    截取关键词前后固定长度的摘要。

    Args:
        content: 原文。
        keyword: 关键词。
        radius: 前后保留字数。

    Returns:
        str: 带省略号的摘要。
    """
    if not content or not keyword:
        return ''
    position = content.find(keyword)
    if position < 0:
        return content[:radius * 2] + ('…' if len(content) > radius * 2 else '')
    start = max(position - radius, 0)
    end = min(position + len(keyword) + radius, len(content))
    prefix = '…' if start > 0 else ''
    suffix = '…' if end < len(content) else ''
    return f'{prefix}{content[start:end]}{suffix}'


def _visible_nodes(user, node_types):
    """返回指定类型且当前用户可见的节点。"""
    nodes = Node.query.filter(
        Node.deleted_at.is_(None),
        Node.node_type.in_(node_types),
    ).order_by(Node.depth.asc(), Node.sort_order.asc()).all()
    permissions = effective_permission_map(user, nodes)
    visible = [
        node for node in nodes
        if permissions.get(node.id) is not None
    ]
    return visible, permissions


def search_categories(user, keyword, limit=20):
    """
    搜索分类名。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的分类。
    """
    nodes, permissions = _visible_nodes(user, [NODE_CATEGORY])
    matched = [node for node in nodes if keyword in node.name]
    return [{
        'id': node.id,
        'title': node.name,
        'node_type': node.node_type,
        'snippet': build_snippet(node.name, keyword),
        'permission': permissions.get(node.id),
    } for node in matched[:limit]]


def search_tables(user, keyword, limit=20):
    """
    搜索表显示名与文本字段内容。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的表或行。
    """
    nodes, permissions = _visible_nodes(user, [NODE_TABLE])
    results = []
    for node in nodes:
        if keyword in node.name:
            results.append({
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(node.name, keyword),
                'permission': permissions.get(node.id),
                'match': 'name',
            })
        meta = TableMeta.query.filter_by(node_id=node.id).first()
        if meta is None:
            continue
        fields = [
            field for field in active_fields(meta)
            if field['field_type'] in ('text', 'textarea', 'select')
        ]
        if not fields:
            continue
        clauses = ' OR '.join(f'`{field["name"]}` LIKE :kw' for field in fields)
        with db.get_engine(bind='data').connect() as connection:
            rows = connection.execute(
                text(
                    'SELECT id, '
                    + ', '.join(f'`{field["name"]}`' for field in fields)
                    + f' FROM `{meta.physical_name}` WHERE {clauses} LIMIT :limit'
                ),
                {'kw': f'%{keyword}%', 'limit': 5},
            ).mappings().all()
        for row in rows:
            hit = next(
                (field for field in fields if keyword in str(row[field['name']] or '')),
                None,
            )
            if hit is None:
                continue
            results.append({
                'id': node.id,
                'title': node.name,
                'node_type': node.node_type,
                'snippet': build_snippet(str(row[hit['name']]), keyword),
                'permission': permissions.get(node.id),
                'match': 'row',
                'row_id': row['id'],
                'field': hit['display_name'],
            })
    return results[:limit]


def search_documents(user, keyword, limit=20):
    """
    搜索文档标题、说明与正文。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 最大条数。

    Returns:
        list[dict]: 命中的文档。
    """
    nodes, permissions = _visible_nodes(user, [NODE_DOCUMENT])
    results = []
    for node in nodes:
        document = Document.query.filter_by(node_id=node.id).first()
        if document is None:
            continue
        snippet = ''
        if keyword in node.name:
            snippet = build_snippet(node.name, keyword)
        elif document.description and keyword in document.description:
            snippet = build_snippet(document.description, keyword)
        else:
            versions = DocumentVersion.query.filter(
                DocumentVersion.document_id == document.id,
                DocumentVersion.content_text.like(f'%{keyword}%'),
            ).order_by(DocumentVersion.version_no.desc()).all()
            if not versions:
                continue
            snippet = build_snippet(versions[0].content_text, keyword)
        results.append({
            'id': document.id,
            'node_id': node.id,
            'title': node.name,
            'node_type': node.node_type,
            'snippet': snippet,
            'permission': permissions.get(node.id),
        })
    return results[:limit]


def global_search(user, keyword, limit=20):
    """
    执行全局搜索并按类型分组。

    Args:
        user: 当前用户。
        keyword: 关键词。
        limit: 每组最大条数。

    Returns:
        dict: categories/tables/documents 与总数。
    """
    categories = search_categories(user, keyword, limit)
    tables = search_tables(user, keyword, limit)
    documents = search_documents(user, keyword, limit)
    return {
        'keyword': keyword,
        'categories': categories,
        'tables': tables,
        'documents': documents,
        'total': len(categories) + len(tables) + len(documents),
    }
```

- [x] **Step 4: 实现搜索路由**

`backend/routes/search.py`：

```python
"""全局搜索接口。"""

from flask import Blueprint, jsonify, request

from ..errors import ApiError
from ..services.search import global_search
from ..utils.auth import get_current_user

bp = Blueprint('search', __name__, url_prefix='/api/search')


@bp.route('', methods=['GET'], strict_slashes=False)
def search():
    """按关键词搜索分类、表与文档。"""
    keyword = (request.args.get('q') or '').strip()
    if not keyword:
        raise ApiError('请输入搜索关键词')
    if len(keyword) > 50:
        raise ApiError('关键词不能超过 50 个字符')
    user = get_current_user()
    limit = min(max(request.args.get('limit', 20, type=int), 1), 50)
    return jsonify(global_search(user, keyword, limit)), 200
```

在 `backend/app.py` 的 `_register_blueprints` 中注册：

```python
from .routes.search import bp as search_bp

app.register_blueprint(search_bp)
```

- [x] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_search_documents.py -v
```

预期：8 passed。

- [x] **Step 6: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过。

---

## 自查：规格覆盖与阶段边界

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 6.1 白名单（含 PPT/压缩包）、图片可预览、拒收 .doc | Task 1、Task 4 |
| 6.2 下载编辑回传、txt/md 内置编辑、拖拽覆盖（前端阶段） | Task 3、Task 4 |
| 6.3 最近 10 个版本、历史下载、回滚生成新版本 | Task 3 |
| 6.4 PDF 只读、服务端拒绝新版本、删除整条 | Task 3、Task 4 |
| 6.5 预览接口、权限校验 | Task 4 |
| 6.6 正文抽取、失败不阻断、索引失败标记 | Task 2、Task 3 |
| 7.1 覆盖分类名、表名、表文本字段、文档标题/说明/正文 | Task 5 |
| 7.2 分组、30 字上下文、只返回 view 权限、保密不参与 | Task 5 |
| 12.1 documents / document_versions | Task 1 |
| 13.4 文档全部端点 | Task 4 |
| 13.5 GET /api/search | Task 5 |
| 9.1 文档软删除、版本文件保留 | Task 4 |
| 9.2 彻底删除时版本文件清理 | Task 4 |
| 8.2 上传/回滚/删除/预览/下载审计 | Task 4 |

### 明确留给后续计划

| 内容 | 计划 |
| --- | --- |
| 授权面板、用户组管理、访问申请、通知中心 | 第四阶段 |
| 前端主框架、分类树、文档预览 UI | 第五阶段 |
| 备份、定时清理、Windows 服务 | 第六阶段 |

### 本计划采用的实现口径（需评审确认）

1. **PDF 判定**：以“当前版本扩展名为 pdf”或“新上传文件名扩展名为 pdf”任一成立即拒绝，避免把 pdf 内容改名后绕过。
2. **回滚权限**：按规格“删除/回滚属于 manage”，回滚要求 `manage`；PDF 同样拒绝回滚，避免变相生成新版本。
3. **内置编辑文件名**：保存时用“节点标题 + 当前扩展名”，不保留旧版本文件名中的额外后缀。
4. **版本清理**：按 `version_no` 降序保留 10 个，删除时同步删文件；`current_version_id` 始终指向最新版本。
5. **搜索表数据**：只搜 `text/textarea/select` 三类字段，命中行返回 `row_id` 与字段显示名，便于前端跳转。
6. **正文长度**：单版本正文最多保留 500 万字符，超出截断，避免 `LONGTEXT` 与内存压力。
7. **新增文件类型**：`pptx/ppt/zip/rar/7z/tar/gz` 只做上传、下载、版本、删除，不做预览、不做正文抽取、不解压；图片 `jpg/jpeg/png` 走浏览器原生预览。

### 类型与命名一致性检查

- 抽取状态统一为 `ok`/`failed`/`skipped`。
- 文档接口统一用 `document`、`version` 两个包裹键。
- 预览与下载都通过 `version_path(version)` 取文件，避免路径拼接分散。
- 搜索结果的文档项使用 `document.id`，表与分类项使用 `node.id`，前端按 `node_type` 区分跳转。