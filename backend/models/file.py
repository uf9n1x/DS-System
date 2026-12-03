"""
文件模型
"""

from datetime import datetime
from sqlalchemy import BigInteger, Column, Integer, String, Boolean, DateTime, ForeignKey
from ..extensions import db

class File(db.Model):
    """文件表模型"""
    __tablename__ = 'files'
    __table_args__ = {'comment': '上传文件表'}
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='文件主键')
    filename = Column(String(255), nullable=False, comment='原始文件名')
    filepath = Column(String(255), nullable=False, comment='存储路径（相对或绝对）')
    size = Column(Integer, nullable=False, comment='文件大小（字节）')
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        comment='上传人用户 ID',
    )
    is_shared = Column(Boolean, default=False, nullable=False, comment='是否共享给全员')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    
    def __repr__(self):
        """返回便于调试的文件摘要。"""
        return f"<File {self.filename} ({self.size} bytes)>"
