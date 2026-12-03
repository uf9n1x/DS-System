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
        """返回便于调试的文档摘要。"""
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
