"""B2 通知已读时间（规格 2026-12-06-phase2-notification-read-at-spec.md）。"""

from datetime import datetime, timedelta

import pytest

from backend.errors import ApiError
from backend.models.notification import Notification
from backend.services.notifications import (
    list_notifications,
    mark_all_read,
    mark_read,
    notify,
    read_stats,
)


def test_new_notification_has_null_read_at(db_session, make_user):
    """新通知 read_at 为 NULL、is_read 为 false。"""
    user = make_user('alice')
    item = notify(user.id, 'test', '标题', '正文')
    db_session.flush()

    assert item.is_read is False or item.is_read == 0
    assert item.read_at is None
    assert item.to_dict()['read_at'] is None


def test_mark_read_sets_read_at(db_session, make_user):
    """标记已读会写入 read_at 并同步 is_read。"""
    user = make_user('alice')
    item = notify(user.id, 'test', '标题', '正文')
    db_session.flush()

    mark_read(user, item.id)
    db_session.flush()
    db_session.refresh(item)

    assert item.is_read is True or item.is_read == 1
    assert item.read_at is not None
    assert item.to_dict()['read_at']


def test_mark_read_is_idempotent_and_keeps_first_time(db_session, make_user):
    """重复标记已读不覆盖首次阅读时间。"""
    user = make_user('alice')
    item = notify(user.id, 'test', '标题', '正文')
    db_session.flush()
    mark_read(user, item.id)
    db_session.flush()
    first = item.read_at

    mark_read(user, item.id)
    db_session.flush()
    db_session.refresh(item)

    assert item.read_at == first


def test_mark_all_read_sets_same_timestamp(db_session, make_user):
    """批量已读把未读记录设为同一批次时间，已读记录不变。"""
    user = make_user('alice')
    already = notify(user.id, 'test', '已读', 'x')
    db_session.flush()
    mark_read(user, already.id)
    db_session.flush()
    # 手工回拨到很久以前，避免"同一秒内两次操作导致时间相同"掩盖问题
    already.read_at = datetime.now() - timedelta(days=3)
    db_session.flush()
    db_session.refresh(already)
    kept = already.read_at

    for index in range(3):
        notify(user.id, 'test', f'未读{index}', 'x')
    db_session.flush()

    updated = mark_all_read(user)
    db_session.flush()

    assert updated == 3
    db_session.refresh(already)
    assert already.read_at == kept
    unread = Notification.query.filter_by(user_id=user.id, is_read=False).all()
    assert unread == []
    times = {
        row.read_at for row in Notification.query.filter_by(
            user_id=user.id
        ).all() if row.read_at and row.read_at != kept
    }
    assert len(times) == 1, '批量已读应使用同一时间戳'


def test_is_read_stays_consistent_with_read_at(db_session, make_user):
    """is_read 与 read_at 必须始终一致（防止只改一个）。"""
    user = make_user('alice')
    item = notify(user.id, 'test', '标题', 'x')
    db_session.flush()
    mark_read(user, item.id)
    db_session.flush()
    db_session.refresh(item)

    assert bool(item.is_read) == (item.read_at is not None)

    second = notify(user.id, 'test', '标题2', 'x')
    db_session.flush()
    assert bool(second.is_read) == (second.read_at is not None)


def test_mark_read_rejects_other_users_notification(db_session, make_user):
    """不能标记别人的通知。"""
    alice = make_user('alice')
    bob = make_user('bob')
    item = notify(alice.id, 'test', '标题', 'x')
    db_session.flush()

    with pytest.raises(ApiError) as exc:
        mark_read(bob, item.id)
    assert exc.value.status_code == 404


def test_unread_filter_uses_is_read(db_session, make_user):
    """未读筛选仍按 is_read 走（保留派生布尔的价值）。"""
    user = make_user('alice')
    for index in range(3):
        notify(user.id, 'test', f'通知{index}', 'x')
    db_session.flush()
    read_one = Notification.query.filter_by(user_id=user.id).first()
    mark_read(user, read_one.id)
    db_session.flush()

    items, total, unread = list_notifications(user, unread_only=True)

    assert total == 2
    assert unread == 2
    assert all(not item.is_read for item in items)


def test_read_stats_without_read_records(db_session, make_user):
    """没有已读记录时 avg 为 None，不抛异常。"""
    user = make_user('alice')
    notify(user.id, 'test', '未读', 'x')
    db_session.flush()

    stats = read_stats(user)

    assert stats['total'] == 1
    assert stats['read'] == 0
    assert stats['avg_read_seconds'] is None
    assert stats['p90_read_seconds'] is None


def test_read_stats_computes_average_and_p90(db_session, make_user):
    """已读耗时统计正确。"""
    user = make_user('alice')
    now = datetime.now()
    for seconds in (10, 20, 30, 40, 100):
        item = Notification(
            user_id=user.id, type='test', title='t', content='x',
            is_read=True, created_at=now - timedelta(seconds=seconds + 5),
            read_at=now - timedelta(seconds=5),
        )
        db_session.add(item)
    db_session.commit()

    stats = read_stats(user, days=30)

    assert stats['total'] == 5
    assert stats['read'] == 5
    assert stats['avg_read_seconds'] == 40.0
    assert stats['p90_read_seconds'] >= 40


def test_read_stats_respects_days_window(db_session, make_user):
    """超出时间窗口的记录不计入。"""
    user = make_user('alice')
    old = datetime.now() - timedelta(days=90)
    db_session.add(Notification(
        user_id=user.id, type='test', title='旧', content='x',
        is_read=True, created_at=old, read_at=old + timedelta(seconds=10),
    ))
    db_session.commit()

    stats = read_stats(user, days=30)

    assert stats['total'] == 0


# ── B2 迁移脚本（幂等 + 回填策略）────────────────────────────────────────────────
#
# 迁移脚本用独立连接执行 DDL/UPDATE，必须能看到已提交的数据；
# 而 `db_session` 夹具是 savepoint 模式（不真正提交），会让迁移的 UPDATE
# 撞上锁等待超时。因此这三个用例改用 app 上下文里的真实 session，
# 并在 finally 里清理自己写入的行。

def _real_session(app):
    """进入 app 上下文并返回真实 session（调用方负责退出上下文）。"""
    from backend.extensions import db

    context = app.app_context()
    context.push()
    return db, context


def test_migration_is_idempotent(app):
    """迁移二次执行不报错，也不重复回填。"""
    from backend.scripts import migrate_b2_read_at as migration

    db, context = _real_session(app)
    try:
        first = migration.run(dry_run=False)
        assert first['column_present'] is True
        second = migration.run(dry_run=False)
        assert second['column_created'] is False
        assert second['backfilled'] == 0
    finally:
        context.pop()


def test_migration_backfills_with_created_at(app):
    """回填策略：read_at = created_at。"""
    from datetime import datetime as _dt

    from backend.models.user import User
    from backend.scripts import migrate_b2_read_at as migration
    from backend.utils.auth import hash_password

    db, context = _real_session(app)
    try:
        user = User(
            username='b2_migrate_probe',
            password_hash=hash_password('x'),
            role='user',
            status='active',
        )
        db.session.add(user)
        db.session.commit()
        created = _dt(2026, 1, 2, 3, 4, 5)
        item = Notification(
            user_id=user.id, type='test', title='存量', content='x',
            is_read=True, created_at=created, read_at=None,
        )
        db.session.add(item)
        db.session.commit()

        result = migration.run(dry_run=False)

        db.session.expire_all()
        fresh = db.session.get(Notification, item.id)
        assert result['backfilled'] >= 1
        assert fresh.read_at == created
    finally:
        from sqlalchemy import text
        db.session.execute(text(
            "DELETE FROM notifications WHERE user_id IN "
            "(SELECT id FROM users WHERE username = 'b2_migrate_probe')"
        ))
        db.session.execute(text(
            "DELETE FROM users WHERE username = 'b2_migrate_probe'"
        ))
        db.session.commit()
        context.pop()


def test_migration_dry_run_does_not_write(app):
    """dry-run 不建列、不回填。"""
    from backend.models.user import User
    from backend.scripts import migrate_b2_read_at as migration
    from backend.utils.auth import hash_password

    db, context = _real_session(app)
    try:
        user = User(
            username='b2_dry_probe',
            password_hash=hash_password('x'),
            role='user',
            status='active',
        )
        db.session.add(user)
        db.session.commit()
        item = Notification(
            user_id=user.id, type='test', title='存量', content='x',
            is_read=True, read_at=None,
        )
        db.session.add(item)
        db.session.commit()

        result = migration.run(dry_run=True)

        db.session.expire_all()
        assert result['dry_run'] is True
        assert result['backfilled'] == 0
        assert db.session.get(Notification, item.id).read_at is None
    finally:
        from sqlalchemy import text
        db.session.execute(text(
            "DELETE FROM notifications WHERE user_id IN "
            "(SELECT id FROM users WHERE username = 'b2_dry_probe')"
        ))
        db.session.execute(text(
            "DELETE FROM users WHERE username = 'b2_dry_probe'"
        ))
        db.session.commit()
        context.pop()
