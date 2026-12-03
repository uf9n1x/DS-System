"""资料表元数据与字段模型。"""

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
    JSON,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)

from ..extensions import db


class TableMeta(db.Model):
    """一张资料表的元数据，与 nodes 一一对应。"""

    __tablename__ = 'table_meta'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='资料表元数据主键')
    node_id = Column(
        BigInteger,
        ForeignKey('nodes.id', ondelete='CASCADE'),
        nullable=False,
        unique=True,
        comment='对应的 table 类型节点 ID',
    )
    physical_name = Column(
        String(32), nullable=False, unique=True,
        comment='物理表名，t_ 加 8 位十六进制，建后不变',
    )
    description = Column(Text, nullable=True, comment='表说明')
    row_count = Column(Integer, nullable=False, default=0, comment='冗余行数统计')
    version = Column(Integer, nullable=False, default=0, comment='结构版本号，用于结构并发控制')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    fields = db.relationship(
        'TableField',
        backref='table_meta',
        lazy='select',
        cascade='all, delete-orphan',
        order_by='TableField.sort_order',
    )
    node = db.relationship('Node', lazy='joined', foreign_keys=[node_id])

    __table_args__ = ({'comment': '资料表元数据表'},)

    def __repr__(self):
        """返回便于调试的资料表元数据摘要。"""
        return f"<TableMeta {self.id} {self.physical_name}>"


class TableField(db.Model):
    """资料表字段定义。"""

    __tablename__ = 'table_fields'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='字段主键')
    table_meta_id = Column(
        BigInteger,
        ForeignKey('table_meta.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
        comment='所属资料表元数据 ID',
    )
    name = Column(String(16), nullable=False, comment='物理列名，f_ 加序号，不复用')
    display_name = Column(String(100), nullable=False, comment='字段显示名')
    field_type = Column(
        Enum(
            'text', 'textarea', 'int', 'decimal', 'date',
            'datetime', 'bool', 'select', 'attachment',
            name='field_type',
        ),
        nullable=False,
        comment='字段类型，共 9 种',
    )
    is_required = Column(Boolean, nullable=False, default=False, comment='是否必填')
    default_value = Column(String(255), nullable=True, comment='默认值')
    options = Column(JSON, nullable=True, comment='下拉选项 JSON 数组')
    sort_order = Column(SmallInteger, nullable=False, default=0, comment='显示顺序')
    is_deleted = Column(Boolean, nullable=False, default=False, comment='是否软删除')
    deleted_at = Column(DateTime, nullable=True, comment='软删除时间')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')
    updated_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False,
        comment='更新时间',
    )

    __table_args__ = (
        UniqueConstraint('table_meta_id', 'name', name='uq_table_field_name'),
        Index('ix_table_fields_meta_sort', 'table_meta_id', 'sort_order'),
        {'comment': '资料表字段定义表'},
    )

    def to_dict(self):
        """转为服务层与接口层通用的字段定义字典。"""
        return {
            'id': self.id,
            'name': self.name,
            'display_name': self.display_name,
            'field_type': self.field_type,
            'is_required': self.is_required,
            'default_value': self.default_value,
            'options': self.options or [],
            'sort_order': self.sort_order,
            'is_deleted': self.is_deleted,
        }
