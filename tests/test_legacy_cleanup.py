"""旧路由与旧模型必须彻底移除。"""

import pytest


LEGACY_ENDPOINTS = (
    ('get', '/api/data/tables'),
    ('get', '/api/data/test-table/users'),
    ('get', '/api/files/'),
    ('get', '/api/users/'),
)


@pytest.mark.parametrize('method,path', LEGACY_ENDPOINTS)
def test_legacy_routes_are_gone(client, method, path):
    """旧路由访问应返回统一 JSON 404。"""
    response = getattr(client, method)(path)
    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'


def test_legacy_models_are_not_registered():
    """旧模型不能继续参与 create_all。"""
    import backend.models as models

    for name in ('File', 'TableMetadata', 'TableAccess'):
        assert not hasattr(models, name)


def test_url_map_has_no_legacy_prefix(app):
    """路由表不能出现旧前缀。"""
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert not any(rule.startswith('/api/data') for rule in rules)
    assert not any(rule.startswith('/api/files') for rule in rules)
    assert not any(rule.startswith('/api/users') for rule in rules)
