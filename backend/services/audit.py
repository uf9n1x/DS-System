"""审计日志写入与查询服务。"""

from datetime import datetime

from flask import current_app, has_request_context, request

from ..extensions import db
from ..models.audit import AuditLog
from ..utils.params import parse_positive_int


def _request_ip():
    """从请求头或连接信息中取客户端 IP。"""
    if not has_request_context():
        return None
    forwarded = request.headers.get('X-Forwarded-For')
    if forwarded:
        return forwarded.split(',')[0].strip()[:45]
    return (request.remote_addr or '')[:45] or None


def record_audit(action, target_type=None, target_id=None, target_name=None,
                 detail=None, user=None, ip=None):
    """
    写入一条审计日志。

    Args:
        action: 动作标识，如 node.create。
        target_type: 对象类型，如 node、user。
        target_id: 对象主键。
        target_name: 对象名称快照。
        detail: 额外 JSON 信息。
        user: 操作人 User 对象，可为空（登录失败场景）。
        ip: 客户端 IP，缺省时从请求读取。

    Returns:
        AuditLog | None: 成功返回日志对象，失败返回 None。
    """
    try:
        log = AuditLog(
            user_id=user.id if user else None,
            username=user.username if user else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_name=target_name,
            detail=detail,
            ip=ip or _request_ip(),
        )
        with db.session.begin_nested():
            db.session.add(log)
        return log
    except Exception:
        current_app.logger.exception('审计日志写入失败: %s', action)
        return None


def query_audit_logs(page=1, page_size=20, action=None, target_type=None,
                     user_id=None, start=None, end=None):
    """
    分页查询审计日志。

    Args:
        page: 页码，从 1 开始。
        page_size: 每页条数，最大 100。
        action: 动作过滤。
        target_type: 对象类型过滤。
        user_id: 操作人过滤。
        start: 起始时间（datetime）。
        end: 结束时间（datetime）。

    Returns:
        tuple[list[AuditLog], int]: 当前页数据与总条数。
    """
    page = parse_positive_int(page, 'page')
    page_size = parse_positive_int(
        page_size, 'page_size', 20, 100, strict_max=True
    )
    query = AuditLog.query
    if action:
        query = query.filter(AuditLog.action == action)
    if target_type:
        query = query.filter(AuditLog.target_type == target_type)
    if user_id:
        query = query.filter(AuditLog.user_id == int(user_id))
    if start:
        query = query.filter(AuditLog.created_at >= start)
    if end:
        query = query.filter(AuditLog.created_at <= end)

    total = query.count()
    items = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def parse_datetime(value):
    """把 ISO 日期或日期时间字符串解析为 datetime。"""
    if not value:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None
