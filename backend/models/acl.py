"""节点 ACL 模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    UniqueConstraint,
)

from ..extensions import db


class NodeAcl(db.Model):
    """节点上的直接授权记录，继承关系由服务层沿父链计算。"""

    __tablename__ = 'node_acl'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='授权主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='被授权节点 ID',
    )
    principal_type = Column(
        Enum('user', 'group', name='principal_type'),
        nullable=False,
        comment='授权主体类型：user 用户 / group 用户组',
    )
    principal_id = Column(BigInteger, nullable=False, comment='授权主体 ID')
    permission = Column(
        Enum('view', 'edit', 'manage', name='permission_level'),
        nullable=False,
        comment='权限档位：view 只读 / edit 可编辑 / manage 可管理',
    )
    granted_by = Column(BigInteger, nullable=True, comment='授权人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        UniqueConstraint(
            'node_id', 'principal_type', 'principal_id',
            name='uq_node_acl_principal',
        ),
        Index('ix_node_acl_lookup', 'node_id', 'principal_type', 'principal_id'),
        {'comment': '节点直接授权表'},
    )

    def __repr__(self):
        """返回便于调试的授权摘要。"""
        return (
            f"<NodeAcl node={self.node_id} "
            f"{self.principal_type}:{self.principal_id}={self.permission}>"
        )
