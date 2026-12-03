"""统一节点树模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
)

from ..extensions import db

NODE_CATEGORY = 'category'
NODE_TABLE = 'table'
NODE_DOCUMENT = 'document'


class Node(db.Model):
    """统一树节点：分类、资料表、文档共用一张表。"""

    __tablename__ = 'nodes'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='节点主键')
    parent_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=True,
        index=True,
        comment='父节点 ID，根节点为空',
    )
    node_type = Column(
        Enum(NODE_CATEGORY, NODE_TABLE, NODE_DOCUMENT, name='node_type'),
        nullable=False,
        comment='节点类型：category 分类 / table 资料表 / document 文档',
    )
    name = Column(String(255), nullable=False, comment='显示名称')
    path = Column(
        String(512), nullable=False, default='', comment='物化路径，如 /1/5/9/'
    )
    depth = Column(SmallInteger, nullable=False, default=1, comment='层级，根节点为 1')
    sort_order = Column(Integer, nullable=False, default=0, comment='同级排序号')
    is_confidential = Column(
        Boolean, nullable=False, default=False, comment='是否保密节点'
    )
    deleted_at = Column(DateTime, nullable=True, comment='软删除时间')
    delete_batch_id = Column(String(32), nullable=True, comment='同批删除批次号')
    created_by = Column(BigInteger, nullable=True, comment='创建人用户 ID')
    updated_by = Column(BigInteger, nullable=True, comment='最后修改人用户 ID')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        Index('ix_nodes_parent_sort', 'parent_id', 'sort_order'),
        Index('ix_nodes_path', 'path'),
        Index('ix_nodes_deleted_batch', 'deleted_at', 'delete_batch_id'),
        {'comment': '统一节点树（分类/资料表/文档）'},
    )

    def __repr__(self):
        """返回便于调试的节点摘要。"""
        return f"<Node {self.id} {self.node_type} {self.name}>"
