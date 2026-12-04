"""站内通知写入与读取。"""

from datetime import datetime, timedelta

from ..errors import ApiError
from ..extensions import db
from ..models.notification import Notification
from ..utils.params import parse_positive_int


def _now_seconds():
    """
    返回截断到秒的当前时间，与 MySQL DATETIME 精度对齐。

    Returns:
        datetime: 无微秒的当前时间。
    """
    return datetime.now().replace(microsecond=0)


def notify(user_id, type, title, content, link=None):
    """
    给单个用户写通知。

    Args:
        user_id: 接收人主键。
        type: 通知类型标识。
        title: 标题。
        content: 正文。
        link: 前端跳转链接。

    Returns:
        Notification: 新通知。
    """
    item = Notification(
        user_id=int(user_id),
        type=type,
        title=title[:200],
        content=content,
        link=link,
        is_read=False,
        read_at=None,
    )
    db.session.add(item)
    db.session.flush()
    return item


def notify_many(user_ids, type, title, content, link=None):
    """
    给多个用户写通知，自动去重。

    Args:
        user_ids: 接收人主键列表。
        type: 通知类型。
        title: 标题。
        content: 正文。
        link: 跳转链接。

    Returns:
        int: 实际写入条数。
    """
    seen = []
    for user_id in user_ids or []:
        value = int(user_id)
        if value not in seen:
            seen.append(value)
    for user_id in seen:
        notify(user_id, type, title, content, link)
    return len(seen)


def list_notifications(user, unread_only=False, page=1, page_size=20):
    """
    分页列出当前用户通知。

    Args:
        user: 当前用户。
        unread_only: 只看未读。
        page: 页码。
        page_size: 每页条数。

    Returns:
        tuple[list[Notification], int, int]: 通知、总数、未读数。
    """
    page = parse_positive_int(page, 'page')
    page_size = parse_positive_int(
        page_size, 'page_size', 20, 100, strict_max=True
    )
    query = Notification.query.filter_by(user_id=user.id)
    if unread_only:
        query = query.filter_by(is_read=False)
    total = query.count()
    items = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    unread = Notification.query.filter_by(
        user_id=user.id, is_read=False
    ).count()
    return items, total, unread


def mark_read(user, notification_id):
    """
    标记单条通知已读。

    Args:
        user: 当前用户。
        notification_id: 通知主键。

    Returns:
        Notification: 已读通知。
    """
    item = db.session.get(Notification, int(notification_id))
    if item is None or item.user_id != user.id:
        raise ApiError('通知不存在', 404)
    # 幂等：已经读过就不覆盖首次阅读时间（二期 B2 契约 2.2）。
    # 截断微秒：MySQL DATETIME 默认秒精度会把 .78s 四舍五入成下一秒，
    # 导致"内存值与库里值不一致"，重复标记时误判为新时间。
    if item.read_at is None:
        item.read_at = _now_seconds()
    item.is_read = True
    db.session.flush()
    return item


def mark_all_read(user):
    """
    标记当前用户全部通知已读。

    Args:
        user: 当前用户。

    Returns:
        int: 更新条数。
    """
    moment = _now_seconds()
    updated = Notification.query.filter_by(
        user_id=user.id, is_read=False
    ).update(
        {'is_read': True, 'read_at': moment},
        synchronize_session=False,
    )
    db.session.flush()
    return updated


def read_stats(user, days=30):
    """
    统计当前用户的已读时效（二期 B2 契约 2.3）。

    Args:
        user: 当前用户。
        days: 统计窗口天数（按 created_at 过滤）。

    Returns:
        dict: total / read / avg_read_seconds / p90_read_seconds。
    """
    cutoff = datetime.now() - timedelta(days=int(days))
    rows = Notification.query.filter(
        Notification.user_id == user.id,
        Notification.created_at >= cutoff,
    ).all()
    durations = sorted(
        (row.read_at - row.created_at).total_seconds()
        for row in rows
        if row.read_at is not None and row.read_at >= row.created_at
    )
    if not durations:
        return {
            'total': len(rows),
            'read': 0,
            'avg_read_seconds': None,
            'p90_read_seconds': None,
        }
    average = round(sum(durations) / len(durations), 1)
    position = max(int(len(durations) * 0.9) - 1, 0)
    return {
        'total': len(rows),
        'read': len(durations),
        'avg_read_seconds': average,
        'p90_read_seconds': round(durations[position], 1),
    }
