"""审计日志模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Index, JSON, String

from ..extensions import db


class AuditLog(db.Model):
    """记录写操作与导出/下载行为。"""

    __tablename__ = 'audit_logs'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='日志主键')
    user_id = Column(BigInteger, nullable=True, comment='操作人用户 ID')
    username = Column(String(50), nullable=True, comment='操作人用户名快照')
    action = Column(String(64), nullable=False, comment='动作标识，如 node.create')
    target_type = Column(String(32), nullable=True, comment='对象类型，如 node/user/table')
    target_id = Column(BigInteger, nullable=True, comment='对象主键')
    target_name = Column(String(255), nullable=True, comment='对象名称快照')
    detail = Column(JSON, nullable=True, comment='附加信息 JSON')
    ip = Column(String(45), nullable=True, comment='客户端 IP')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='操作时间')

    __table_args__ = (
        Index('ix_audit_created', 'created_at'),
        Index('ix_audit_user_created', 'user_id', 'created_at'),
        Index('ix_audit_target', 'target_type', 'target_id'),
        {'comment': '审计日志表'},
    )

    def __repr__(self):
        """返回便于调试的审计摘要。"""
        return f"<AuditLog {self.action} {self.target_type}:{self.target_id}>"
