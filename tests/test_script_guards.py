"""脚本护栏测试：禁止对业务库重建/清理，清理脚本默认只预览。"""

import pytest

from backend.models.user import User
from backend.scripts._guard import UnsafeDatabaseError, assert_throwaway_db


def test_assert_throwaway_db_accepts_suffixed_names():
    """以 _e2e/_probe/_test 结尾的库名允许执行。"""
    for name in ('ds_system_e2e', 'ds_data_e2e', 'ds_system_probe',
                 'ds_data_test', 'DS_SYSTEM_E2E'):
        assert assert_throwaway_db(name) == name


@pytest.mark.parametrize('name', ['ds_system', 'ds_data', 'DS_SYSTEM', 'ds_system_prod_dump', ''])
def test_assert_throwaway_db_rejects_business_and_unknown(name):
    """业务库与未加一次性后缀的库名一律拒绝。"""
    with pytest.raises(UnsafeDatabaseError) as exc:
        assert_throwaway_db(name)
    message = str(exc.value)
    assert '拒绝' in message


def test_assert_throwaway_db_rejects_empty_name():
    """空库名单独给中文提示，不放行。"""
    with pytest.raises(UnsafeDatabaseError):
        assert_throwaway_db(None)


def test_e2e_server_refuses_business_db_without_connecting(monkeypatch):
    """E2E 后端在指向业务库时必须拒绝，且不建立任何数据库连接。"""
    from backend.scripts import run_e2e_server

    monkeypatch.setattr(run_e2e_server, 'E2E_SYSTEM_DB', 'ds_system')
    monkeypatch.setattr(run_e2e_server, 'E2E_DATA_DB', 'ds_data')

    def _boom(*args, **kwargs):
        raise AssertionError('不允许在护栏拦截前建立数据库连接')

    monkeypatch.setattr(run_e2e_server, 'ensure_database', _boom)

    with pytest.raises(UnsafeDatabaseError):
        run_e2e_server.reset_databases()


def test_e2e_server_refuses_missing_suffix(monkeypatch):
    """未加一次性后缀的库名同样拒绝（防手滑填成 prod 快照库）。"""
    from backend.scripts import run_e2e_server

    monkeypatch.setattr(run_e2e_server, 'E2E_SYSTEM_DB', 'ds_system_copy')
    monkeypatch.setattr(run_e2e_server, 'E2E_DATA_DB', 'ds_data_e2e')

    # 铁律：护栏用例必须先把建库/删库这个危险原语换成间谍，
    # 否则“红灯阶段”（护栏尚未实现时）用例会真的执行 DROP DATABASE。
    calls = []

    def _spy(config, **kwargs):
        calls.append((config.get('database'), kwargs))
        raise AssertionError('护栏未生效：禁止调用 ensure_database')

    monkeypatch.setattr(run_e2e_server, 'ensure_database', _spy)

    with pytest.raises(UnsafeDatabaseError):
        run_e2e_server.reset_databases()
    assert calls == []


def test_e2e_server_main_returns_two_on_business_db(monkeypatch):
    """命令行入口对业务库返回退出码 2，且不会建库、不会进入 serve。"""
    from backend.scripts import run_e2e_server

    monkeypatch.setattr(run_e2e_server, 'E2E_SYSTEM_DB', 'ds_system')
    monkeypatch.setattr(run_e2e_server, 'E2E_DATA_DB', 'ds_data')

    calls = []

    def _spy(config, **kwargs):
        calls.append((config.get('database'), kwargs))
        raise AssertionError('护栏未生效：禁止调用 ensure_database')

    def _serve(*args, **kwargs):
        raise AssertionError('不允许启动服务')

    monkeypatch.setattr(run_e2e_server, 'ensure_database', _spy)
    monkeypatch.setattr(run_e2e_server, 'serve', _serve)

    assert run_e2e_server.main() == 2
    assert calls == []


def test_e2e_cleanup_refuses_business_db(monkeypatch):
    """清理脚本对业务库直接拒绝，不创建应用、不连库。"""
    from backend.scripts import e2e_cleanup

    monkeypatch.setattr(e2e_cleanup, 'E2E_SYSTEM_DB', 'ds_system')
    monkeypatch.setattr(e2e_cleanup, 'E2E_DATA_DB', 'ds_data')

    def _boom(*args, **kwargs):
        raise AssertionError('不允许在护栏拦截前创建应用')

    monkeypatch.setattr(e2e_cleanup, 'create_app', _boom)

    with pytest.raises(UnsafeDatabaseError):
        e2e_cleanup._create_app()


def test_e2e_cleanup_main_returns_two_on_business_db(monkeypatch):
    """清理脚本命令行入口对业务库返回退出码 2，且不创建应用。"""
    from backend.scripts import e2e_cleanup

    monkeypatch.setattr(e2e_cleanup, 'E2E_SYSTEM_DB', 'ds_system')
    monkeypatch.setattr(e2e_cleanup, 'E2E_DATA_DB', 'ds_data')
    monkeypatch.setattr('sys.argv', ['e2e_cleanup', '--apply'])

    def _forbidden(*args, **kwargs):
        raise AssertionError('护栏未生效：禁止创建应用（会走删节点路径）')

    monkeypatch.setattr(e2e_cleanup, 'create_app', _forbidden)

    assert e2e_cleanup.main() == 2


def test_ensure_database_requires_allow_reset(monkeypatch):
    """`ensure_database(reset=True)` 必须显式 allow_reset，否则不连库直接拒绝。"""
    from backend.scripts import init_db

    calls = []

    def _connect(**kwargs):
        calls.append(kwargs)
        raise AssertionError('不允许建立数据库连接')

    monkeypatch.setattr(init_db.pymysql, 'connect', _connect)

    with pytest.raises(UnsafeDatabaseError):
        init_db.ensure_database(
            {'host': 'h', 'port': 1, 'user': 'u', 'password': 'p',
             'database': 'ds_system'},
            reset=True,
        )
    assert calls == []


def test_cleanup_defaults_to_dry_run(db_session, make_user):
    """默认 dry_run：只统计不删除，E2E 用户与组仍然存在。"""
    from backend.models.user_group import UserGroup
    from backend.scripts.e2e_cleanup import cleanup

    e2e_user = make_user('e2euser_dryrun')
    group = UserGroup(name='E2E组-dryrun')
    db_session.add(group)
    db_session.flush()

    result = cleanup()
    db_session.expire_all()

    assert result['applied'] is False
    assert result['users'] == 1
    assert result['groups'] == 1
    assert db_session.get(User, e2e_user.id) is not None
    assert db_session.get(UserGroup, group.id) is not None


def test_cleanup_apply_deletes(db_session, make_user):
    """显式 apply=True 时才真正删除。"""
    from backend.scripts.e2e_cleanup import cleanup

    e2e_user = make_user('e2euser_apply')
    result = cleanup(apply=True)
    db_session.expire_all()

    assert result['applied'] is True
    assert result['users'] == 1
    assert db_session.get(User, e2e_user.id) is None


def test_e2e_scripts_disable_scheduler():
    """E2E 后端与清理脚本不启动定时任务，避免运行期意外触发备份。"""
    from backend.scripts import e2e_cleanup, run_e2e_server

    assert e2e_cleanup._create_app().config['DISABLE_SCHEDULER'] is True
    assert run_e2e_server._create_app().config['DISABLE_SCHEDULER'] is True


def test_e2e_scripts_use_isolated_upload_folder():
    """E2E 后端与清理脚本必须使用独立上传目录，不能指向业务 uploads。"""
    import os

    from backend.scripts import e2e_cleanup, run_e2e_server

    business = os.path.realpath(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'backend',
            'uploads',
        )
    )
    for module in (e2e_cleanup, run_e2e_server):
        configured = module._create_app().config['UPLOAD_FOLDER']
        assert os.path.realpath(configured) != business
        assert os.path.realpath(configured).endswith('uploads_e2e')


def test_e2e_cleanup_refuses_business_upload_folder(monkeypatch):
    """清理动作在业务上传目录上必须直接拒绝，且不触碰任何节点。"""
    import os

    from backend.scripts import e2e_cleanup

    business = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'backend',
        'uploads',
    )
    monkeypatch.setattr(
        e2e_cleanup, 'get_upload_folder', lambda: business,
    )

    class _Node:
        """占位节点：若护栏失效，后续属性访问会立刻暴露问题。"""

        id = 1

    with pytest.raises(UnsafeDatabaseError):
        e2e_cleanup._purge_nodes([_Node()])


def test_e2e_cleanup_refuses_business_upload_subfolder(monkeypatch):
    """业务 uploads 的子目录同样拒绝，防止换名后仍写进业务上传树。"""
    import os

    from backend.scripts import e2e_cleanup

    business = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'backend',
        'uploads',
    )
    monkeypatch.setattr(
        e2e_cleanup, 'get_upload_folder',
        lambda: os.path.join(business, 'e2e_subdir'),
    )

    class _Node:
        """占位节点：若护栏失效，后续属性访问会立刻暴露问题。"""

        id = 1

    with pytest.raises(UnsafeDatabaseError):
        e2e_cleanup._purge_nodes([_Node()])


def test_demo_server_refuses_business_db_without_creating_app(monkeypatch):
    """演示启动器指向业务库时必须拒绝，且不创建应用、不建立连接。"""
    from backend.scripts import demo_server

    monkeypatch.setattr(demo_server, 'SYSTEM_DB', 'ds_system')
    monkeypatch.setattr(demo_server, 'DATA_DB', 'ds_data')

    calls = []

    def _spy(config=None, **kwargs):
        calls.append((config, kwargs))
        raise AssertionError('护栏未生效：禁止创建应用（会建立数据库连接）')

    monkeypatch.setattr(demo_server, 'create_app', _spy)

    with pytest.raises(UnsafeDatabaseError):
        demo_server.create_demo_app()
    assert calls == []


def test_demo_server_defaults_to_lan_binding():
    """演示启动器默认监听全部网卡，便于局域网访问。"""
    from backend.scripts import demo_server

    assert demo_server.HOST == '0.0.0.0'
    assert demo_server.PORT == 5010


def test_conftest_rejects_business_db_as_test_db(monkeypatch):
    """环境层兜底：TEST_DB_NAME 指向业务库时收集阶段就失败。"""
    import importlib
    import sys

    import tests.conftest as conftest

    monkeypatch.setattr(conftest, 'TEST_SYSTEM_DB', 'ds_system')
    with pytest.raises(RuntimeError) as exc:
        conftest._assert_safe_test_databases()
    assert '业务库' in str(exc.value)

    monkeypatch.setattr(conftest, 'TEST_SYSTEM_DB', 'ds_system_test')
    monkeypatch.setattr(conftest, 'TEST_DATA_DB', 'ds_data')
    with pytest.raises(RuntimeError):
        conftest._assert_safe_test_databases()

    monkeypatch.setattr(conftest, 'TEST_DATA_DB', 'ds_data_test')
    conftest._assert_safe_test_databases()   # 正常配置不抛
    assert 'tests.conftest' in sys.modules


def test_assert_throwaway_db_accepts_bench_suffix():
    """基准脚本用 _bench 后缀，同样属于一次性库。"""
    from backend.scripts._guard import assert_throwaway_db

    assert assert_throwaway_db('ds_system_bench') == 'ds_system_bench'
    assert assert_throwaway_db('ds_data_bench') == 'ds_data_bench'


def test_bench_script_uses_guard_and_cleans_up():
    """基准脚本必须接护栏并在结束时删除探针库。"""
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, 'backend', 'scripts', 'search_bench.py')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()

    assert 'assert_throwaway_pair' in text
    assert '_bench' in text
    assert '_drop()' in text
