"""用户组与成员模型。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
)

from ..extensions import db


class UserGroup(db.Model):
    """用户组，仅用于授权，不承载管理角色。"""

    __tablename__ = 'user_groups'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='用户组主键')
    name = Column(String(50), unique=True, nullable=False, comment='组名，全库唯一')
    description = Column(String(255), nullable=True, comment='组说明')
    created_at = Column(DateTime, default=datetime.now, nullable=False, comment='创建时间')

    __table_args__ = ({'comment': '用户组表'},)


class UserGroupMember(db.Model):
    """用户组成员关系。"""

    __tablename__ = 'user_group_members'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='成员关系主键')
    group_id = Column(
        BigInteger,
        ForeignKey('user_groups.id', ondelete='CASCADE'),
        nullable=False,
        comment='用户组 ID',
    )
    user_id = Column(
        BigInteger,
        ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False,
        comment='用户 ID',
    )

    __table_args__ = (
        UniqueConstraint('group_id', 'user_id', name='uq_group_member'),
        {'comment': '用户组成员关系表'},
    )
