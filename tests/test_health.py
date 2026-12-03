"""健康检查与启动自检测试。"""

from backend.services.health import collect_health
from backend.services.schema import REQUIRED_TABLES


def test_health_endpoint_reports_checks(client):
    """健康检查返回数据库、目录、备份工具与旧表状态。"""
    response = client.get('/api/auth/health')

    assert response.status_code == 200, response.get_json()
    payload = response.get_json()
    assert payload['service'] == 'ds-system'
    assert payload['status'] == 'healthy'
    for key in ('db', 'tables', 'uploads', 'backups', 'mysqldump', 'legacy_tables'):
        assert key in payload['checks']
    assert payload['checks']['legacy_tables'] == []


def test_health_reports_legacy_tables(app, monkeypatch):
    """存在旧表时健康状态降级并列出旧表名。"""
    from backend.services import health

    with app.app_context():
        existing = health._table_names()
        monkeypatch.setattr(
            health, '_table_names', lambda: existing | {'files'}
        )
        report = collect_health()

    assert report['status'] == 'degraded'
    assert report['checks']['legacy_tables'] == ['files']


def test_required_tables_cover_main_models():
    """必要表清单覆盖主链路模型表。"""
    for name in (
        'users', 'nodes', 'node_acl', 'audit_logs', 'table_meta',
        'table_fields', 'documents', 'document_versions', 'attachments',
        'notifications', 'access_requests', 'user_groups',
        'user_group_members',
    ):
        assert name in REQUIRED_TABLES
