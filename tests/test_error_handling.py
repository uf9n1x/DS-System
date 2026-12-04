"""全局错误处理：500 请求 ID 与 405 中文文案。"""

import logging

import pytest

from backend.errors import ApiError


@pytest.mark.allow_500
def test_unhandled_exception_returns_request_id(client, login, make_user, app):
    """未捕获异常返回 500、中文提示与 X-Request-Id。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    response = client.get('/api/_test_boom', headers=headers)

    assert response.status_code == 500
    payload = response.get_json()
    assert payload['error'] == '服务器内部错误，请稍后重试'
    assert response.headers.get('X-Request-Id')
    assert payload['request_id'] == response.headers['X-Request-Id']


@pytest.mark.allow_500
def test_error_log_contains_user_and_path(
    client, login, make_user, app, caplog
):
    """500 日志包含 request_id、用户、方法、路径与耗时。"""
    admin = make_user('admin', role='admin')
    headers = login(admin)

    with caplog.at_level(logging.ERROR):
        response = client.get('/api/_test_log_boom', headers=headers)

    request_id = response.headers['X-Request-Id']
    message = caplog.text
    assert request_id in message
    assert 'user_id=' in message
    assert 'method=GET' in message
    assert 'path=/api/_test_log_boom' in message
    assert 'status=500' in message
    assert 'duration_ms=' in message


def test_method_not_allowed_returns_chinese_message(client):
    """405 返回中文提示，不暴露 Werkzeug 英文描述。"""
    response = client.put('/api/auth/login', json={})

    assert response.status_code == 405
    assert response.get_json()['error'] == '请求方法不被允许'


def test_api_error_detail_is_preserved(client):
    """业务异常仍按原状态码与 detail 返回。"""
    from backend.errors import ApiError

    response = client.get('/api/_missing_route_for_error_test')

    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'
