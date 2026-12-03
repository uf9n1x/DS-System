"""访问申请表模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
)

from ..extensions import db


class AccessRequest(db.Model):
    """用户对某个节点的访问申请。"""

    __tablename__ = 'access_requests'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='申请主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='申请访问的节点 ID',
    )
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='申请人用户 ID',
    )
    reason = Column(Text, nullable=False, comment='申请理由')
    status = Column(
        Enum('pending', 'approved', 'rejected', name='request_status'),
        nullable=False,
        default='pending',
        comment='审批状态：pending 待审 / approved 通过 / rejected 驳回',
    )
    reviewed_by = Column(BigInteger, nullable=True, comment='审批人用户 ID')
    reviewed_at = Column(DateTime, nullable=True, comment='审批时间')
    review_comment = Column(String(255), nullable=True, comment='审批意见')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='提交时间')

    __table_args__ = (
        Index('ix_access_requests_status', 'status', 'created_at'),
        {'comment': '访问申请表'},
    )

    def to_dict(self):
        """返回申请接口结构。"""
        return {
            'id': self.id,
            'node_id': self.node_id,
            'user_id': self.user_id,
            'reason': self.reason,
            'status': self.status,
            'reviewed_by': self.reviewed_by,
            'reviewed_at': (
                self.reviewed_at.isoformat() if self.reviewed_at else None
            ),
            'review_comment': self.review_comment,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
