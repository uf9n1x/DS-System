"""应用工厂与测试隔离的冒烟测试。"""


def test_health_endpoint(client):
    """健康检查接口应返回 200 与 healthy。"""
    response = client.get('/api/auth/health')

    assert response.status_code == 200
    assert response.get_json()['status'] == 'healthy'


def test_testing_config_uses_isolated_database(app):
    """测试应用必须连接独立的 ds_system_test 库。"""
    assert '/ds_system_test' in app.config['SQLALCHEMY_DATABASE_URI']


def test_unknown_api_returns_json_404(client):
    """未知 API 路径应返回 JSON 404，而不是前端 HTML。"""
    response = client.get('/api/not-exist')

    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'
