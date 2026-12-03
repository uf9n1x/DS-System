"""
数据共享模块模型
"""

from datetime import datetime
from sqlalchemy import BigInteger, Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from ..extensions import db

class TableMetadata(db.Model):
    """数据表元数据模型"""
    __tablename__ = 'table_metadata'
    __table_args__ = {'comment': '旧版资料表元数据（第二阶段迁移）'}

    id = Column(Integer, primary_key=True, autoincrement=True, comment='元数据主键')
    table_name = Column(String(100), unique=True, nullable=False, comment='物理表名，唯一')
    display_name = Column(String(255), nullable=False, comment='显示名称')
    description = Column(Text, comment='表说明')
    is_active = Column(Boolean, default=True, nullable=False, comment='是否启用')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )
    
    def __repr__(self):
        """返回便于调试的元数据摘要。"""
        return f"<TableMetadata {self.table_name} ({self.display_name})>"

class TableAccess(db.Model):
    """用户数据表访问权限模型"""
    __tablename__ = 'table_access'
    __table_args__ = {'comment': '旧版单表授权（由节点 ACL 取代）'}

    id = Column(Integer, primary_key=True, autoincrement=True, comment='授权主键')
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        comment='用户 ID',
    )
    table_name = Column(String(100), nullable=False, comment='被授权的物理表名')
    can_view = Column(Boolean, default=True, nullable=False, comment='是否可查看')
    can_edit = Column(Boolean, default=False, nullable=False, comment='是否可编辑')
    can_export = Column(Boolean, default=True, nullable=False, comment='是否可导出')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )
    
    # 关系
    user = db.relationship('User', backref=db.backref('table_accesses', lazy=True, cascade='all, delete-orphan'))
    
    def __repr__(self):
        """返回便于调试的单表授权摘要。"""
        return f"<TableAccess User:{self.user_id} Table:{self.table_name} View:{self.can_view} Edit:{self.can_edit} Export:{self.can_export}>"
