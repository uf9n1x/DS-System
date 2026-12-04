"""Task8 `X-Request-Id` 全链路与前端日志收敛（P11-014 / P11-015）。"""

import os

from backend.app import create_app


def test_success_response_has_request_id(client, login, make_user):
    """成功响应也必须带 X-Request-Id（此前只有 500 才带）。"""
    user = make_user('alice')
    response = client.get('/api/auth/me', headers=login(user))

    assert response.status_code == 200
    request_id = response.headers.get('X-Request-Id')
    assert request_id
    assert len(request_id) == 32


def test_request_id_echoes_incoming_header(client, login, make_user):
    """客户端传入的 X-Request-Id 必须被沿用，便于前后端串联日志。"""
    user = make_user('alice')
    headers = dict(login(user))
    headers['X-Request-Id'] = 'trace-me-1234'

    response = client.get('/api/auth/me', headers=headers)

    assert response.headers['X-Request-Id'] == 'trace-me-1234'


def test_error_response_has_same_request_id(client, login, make_user):
    """错误响应与成功响应使用同一套 request_id 生成逻辑。"""
    user = make_user('alice')
    headers = dict(login(user))
    headers['X-Request-Id'] = 'trace-err-5678'

    response = client.get('/api/nodes/999999', headers=headers)

    assert response.status_code == 404
    assert response.headers['X-Request-Id'] == 'trace-err-5678'


def test_cors_exposes_request_id():
    """CORS 必须暴露 X-Request-Id，否则浏览器端读不到（跨域场景）。"""
    # flask-cors 不把 expose_headers 写回 app.config，直接检查初始化参数来源
    import inspect

    from backend import app as app_module

    create_app({'TESTING': True, 'DISABLE_SCHEDULER': True})
    source = inspect.getsource(app_module._init_extensions)
    assert 'X-Request-Id' in source, 'CORS expose_headers 缺少 X-Request-Id'



def test_frontend_has_no_raw_console_error():
    """前端不得直接 console.error（避免把响应体打进入用户控制台）。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    offenders = []
    for base, _, files in os.walk(os.path.join(root, 'frontend', 'src')):
        for name in files:
            if not name.endswith(('.js', '.vue')):
                continue
            path = os.path.join(base, name)
            with open(path, encoding='utf-8') as handle:
                for number, line in enumerate(handle, start=1):
                    stripped = line.strip()
                    # 跳过注释：本文件的文档注释会提到 console.error
                    if stripped.startswith(('*', '//', '/*')):
                        continue
                    if 'console.error' in line:
                        offenders.append(f'{name}:{number}')

    assert offenders == [], f'仍有裸 console.error：{offenders}'


def test_frontend_log_error_omits_response_body():
    """统一日志函数不得输出响应体（只留状态码与 request_id）。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, 'frontend', 'src', 'utils', 'log.js')
    assert os.path.exists(path), '缺少统一日志模块 frontend/src/utils/log.js'
    with open(path, encoding='utf-8') as handle:
        text = handle.read()

    assert 'export function logError' in text
    assert 'request_id' in text
    # 不得把完整响应体打进控制台
    assert 'JSON.stringify' not in text
