"""一次性库护栏：禁止测试/清理脚本对业务库执行重建或删除。

为什么需要它：`run_e2e_server` 会 `DROP DATABASE`、`e2e_cleanup` 会物理删除
用户/节点/物理表，两者都靠环境变量决定目标库。一旦环境变量残留或被误填为
`ds_system` / `ds_data`，就是不可逆的数据事故（阶段十一复核 P11-002）。
"""

SAFE_SUFFIXES = ('_e2e', '_probe', '_test', '_bench')
BUSINESS_DATABASES = frozenset({'ds_system', 'ds_data'})


class UnsafeDatabaseError(RuntimeError):
    """目标库不是一次性库时抛出，调用方应终止进程（退出码 2）。"""


def assert_throwaway_db(name, action='执行'):
    """
    校验库名属于一次性测试库，否则抛 UnsafeDatabaseError。

    Args:
        name: 目标库名。
        action: 动作描述，用于错误文案（如"重建"、"清理"）。

    Returns:
        str: 校验通过的库名。

    Raises:
        UnsafeDatabaseError: 库名为空、属于业务库或以其它后缀结尾。
    """
    cleaned = (name or '').strip()
    if not cleaned:
        raise UnsafeDatabaseError(f'{action}被拒绝：库名不能为空')
    lowered = cleaned.lower()
    if lowered in BUSINESS_DATABASES:
        raise UnsafeDatabaseError(
            f'{action}被拒绝：`{cleaned}` 是业务库，禁止对其重建或清理'
        )
    if not lowered.endswith(SAFE_SUFFIXES):
        raise UnsafeDatabaseError(
            f'{action}被拒绝：`{cleaned}` 不是一次性库；只允许以 '
            f'{"、".join(SAFE_SUFFIXES)} 结尾（如 ds_system_e2e）'
        )
    return cleaned


def assert_throwaway_pair(system_db, data_db, action='执行'):
    """
    同时校验系统库与数据共享库。

    Args:
        system_db: 系统库名。
        data_db: 数据共享库名。
        action: 动作描述。

    Returns:
        tuple[str, str]: 两个已校验的库名。
    """
    return (
        assert_throwaway_db(system_db, action),
        assert_throwaway_db(data_db, action),
    )
