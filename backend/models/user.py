"""
用户模型
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Enum, String

from ..extensions import db


class User(db.Model):
    """用户表模型。"""

    __tablename__ = 'users'
    __table_args__ = {'comment': '用户表'}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='用户主键')
    username = Column(String(50), unique=True, nullable=False, comment='登录用户名，唯一')
    password_hash = Column(String(255), nullable=False, comment='密码哈希（werkzeug）')
    email = Column(String(100), unique=True, comment='邮箱，唯一，可空')
    role = Column(
        Enum('admin', 'user'), default='user', nullable=False,
        comment='全局角色：admin 管理员 / user 普通用户',
    )
    status = Column(
        Enum('pending', 'active', 'disabled', name='user_status'),
        default='pending',
        nullable=False,
        comment='账号状态：pending 待审核 / active 正常 / disabled 停用',
    )
    must_change_password = Column(
        Boolean, default=False, nullable=False, comment='是否强制首次登录改密'
    )
    jwt_token_identifier = Column(
        String(255), nullable=True, comment='当前有效令牌标识，用于单点登录校验'
    )
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    files = db.relationship('File', backref='user', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        """返回便于调试的用户摘要。"""
        return f"<User {self.username} ({self.role})>"
