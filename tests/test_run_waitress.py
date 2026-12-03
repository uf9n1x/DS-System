"""waitress 生产启动入口测试。"""

import backend.scripts.run_waitress as run_waitress


def test_waitress_entry_imports_without_starting():
    """导入入口只注册 main，不应启动服务器。"""
    assert callable(run_waitress.main)
