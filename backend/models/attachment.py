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
