"""站内通知模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)

from ..extensions import db


class Notification(db.Model):
    """发给单个用户的一条站内通知。"""

    __tablename__ = 'notifications'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='通知主键')
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='接收人用户 ID',
    )
    type = Column(String(32), nullable=False, comment='通知类型标识')
    title = Column(String(200), nullable=False, comment='通知标题')
    content = Column(Text, nullable=True, comment='通知正文')
    link = Column(String(255), nullable=True, comment='前端跳转链接')
    is_read = Column(
        Boolean, nullable=False, default=False,
        comment='是否已读（派生布尔，始终与 read_at 一致）',
    )
    read_at = Column(
        DateTime, nullable=True,
        comment='首次标记已读的时间；未读为 NULL',
    )
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')

    __table_args__ = (
        Index('ix_notifications_user_read', 'user_id', 'is_read', 'created_at'),
        {'comment': '站内通知表'},
    )

    def to_dict(self):
        """返回通知接口结构。"""
        return {
            'id': self.id,
            'type': self.type,
            'title': self.title,
            'content': self.content,
            'link': self.link,
            'is_read': bool(self.is_read),
            'read_at': self.read_at.isoformat() if self.read_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
