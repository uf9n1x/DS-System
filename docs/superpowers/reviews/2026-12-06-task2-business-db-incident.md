# 事故复盘：Task2 护栏测试红灯阶段误执行 DROP DATABASE

- 日期：2026-12-06
- 阶段/任务：阶段十二 Task2（P11-002 E2E 工具业务库护栏）
- 严重级别：**P0 数据事故（已恢复）**
- 影响对象：业务库 `ds_system`（13 张表内容清空）、`ds_data`（3 张物理表被删）
- 当前状态：**已恢复**（users 5 / nodes 10 / table_meta 3 / ds_data 3 张物理表），业务库可用

---

## 一、时间线（MySQL binlog 为权威证据）

| 时间 | 事件 |
| --- | --- |
| 16:16 前后 | 按计划 Task2 先写护栏测试 `tests/test_script_guards.py`（TDD 红灯阶段），此时 `run_e2e_server.reset_databases()` / `e2e_cleanup._create_app()` **尚未加入守卫** |
| **16:20:01** | 红灯阶段执行 `pytest tests/test_script_guards.py tests/test_e2e_cleanup.py`，用例调用真实 `reset_databases()`，binlog 记录同一秒内连续执行：`DROP/CREATE ds_system_copy`、`DROP/CREATE ds_data_e2e`、**`DROP DATABASE IF EXISTS ds_system` + `CREATE DATABASE ds_system`**、**`DROP DATABASE IF EXISTS ds_data` + `CREATE DATABASE ds_data`** |
| 16:20:02 | `ds_system` 重建出 13 张空表（`db.create_all()`），`ds_data` 0 表 |
| 16:20–16:30 | 我继续实现守卫、跑绿灯、手工验证、跑全量 pytest（**未察觉业务库已被清空**，因为 pytest 用 `ds_system_test`，E2E 用 `ds_system_e2e`，都不报错） |
| 16:30 左右 | 复核 E2E 残留时例行查询业务库，发现 `users_total=0` |
| 16:31–16:40 | 拉 binlog 定位到 16:20:01 的四组 DROP/CREATE；确认 `ds_data` 亦为空 |
| 16:41–16:43 | 校验备份 `backups/ds_backup_20261204_145342.zip`：导入临时库 `ds_system_rcheck`/`ds_data_rcheck` 体检，行数与我们记录的 16:00 基线完全一致（users 5 / nodes 10 / table_meta 3 / 3 张物理表） |
| 16:44 | 从该备份恢复 `ds_system` / `ds_data`（只恢复数据库，**未覆盖** `backend/uploads`），删除临时库 |
| 16:45 | 恢复后校验：users 5（admin/zhangsan/lisi/wangwu/test）、nodes 10、table_meta 3、documents 3、document_versions 4、node_acl 2、audit_logs 1293、user_groups 1、ds_data 3 张表 |

## 二、根因

1. **直接原因**：护栏测试在**护栏尚未实现**时就调用了被护栏保护的破坏性函数。
   - `test_e2e_server_main_returns_two_on_business_db` 里 `serve` 被替换成 spy，于是 `main()` 顺利走到 `reset_databases()`，后者当时还是“裸”的 → `ensure_database(reset=True)` → `DROP DATABASE IF EXISTS ds_system` / `ds_data`。
   - `test_e2e_server_refuses_missing_suffix` 用 `ds_system_copy` 复现了同一条路径（DROP/CREATE 快照库名）。
2. **为什么没被任何环节挡住**：
   - 当时 `run_e2e_server.__main__` 还是 `main()`（丢弃退出码），但这不是关键；
   - 关键是没有“测试禁止触碰业务库”的**环境级隔离**：pytest 进程默认加载 `.env` 的 `DB_CONFIG`（业务库），脚本接受 `E2E_SYSTEM_DB` 直接覆盖库名；
   - 我此前把“红灯确认”当成纯安全动作，忽略了“红灯也可能是执行危险路径”。
3. **为什么 30 分钟内没发现**：三套库（`_test` / `_e2e` / 业务）互不干扰，pytest 与 E2E 全绿，唯一的信号是“例行只读统计”。

## 三、影响面

| 对象 | 影响 | 是否可恢复 |
| --- | --- | --- |
| `ds_system` 13 张表数据 | 全部清空 | 已从 14:53 备份恢复 |
| `ds_data` 3 张物理表 | 整库被删 | 已从 14:53 备份恢复 |
| `backend/uploads` | **未受影响**（未执行 restore.ps1 的上传目录覆盖） | — |
| 业务库 14:53–16:20 之间的写入 | 无（本会话对业务库只做过 SELECT） | 不适用 |

已知残留（**不是本次事故造成**）：`document_versions` 中 id=2、id=3 两条记录对应的磁盘文件缺失。
证据：这两条记录的 `stored_name`（`documents/2/96cf6427…`、`documents/3/7486abf9…`）在 14:53 的备份 zip 里**同样不存在**，而事故发生在 16:20，故属既有数据漂移（与阶段十 P10-012 同类的“记录在、文件丢”），已登记为观察项。

## 四、已落实的防线（防止复发）

1. **代码层**：`backend/scripts/_guard.py` —— 库名必须以 `_e2e`/`_probe`/`_test` 结尾且不是 `ds_system`/`ds_data`，否则 `UnsafeDatabaseError`；`run_e2e_server` / `e2e_cleanup` 在**建立连接之前**调用；CLI 转成退出码 2。
2. **测试层（本次教训的核心）**：所有护栏用例**必须先把破坏性原语换成间谍**，并断言“从未被调用”：
   ```python
   monkeypatch.setattr(run_e2e_server, 'ensure_database', _spy)   # 先装间谍
   ... 断言 pytest.raises(UnsafeDatabaseError) ...
   assert calls == []                                            # 再断言零调用
   ```
   已对 `test_e2e_server_refuses_missing_suffix`、`test_e2e_server_main_returns_two_on_business_db`、`test_e2e_cleanup_main_returns_two_on_business_db` 补齐。
3. **负向验证**（一次性执行，已记录）：把 `assert_throwaway_pair` 临时改成放行、`ensure_database` 换成间谍后调用 `reset_databases()` → 间谍在第一个库名处拦截，`AssertionError`，**未执行任何 DDL**，业务库 users 仍为 5。证明“即使守卫被误删，测试层也不会真的删库”。
4. **脚本层**：`init_db.ensure_database(reset=True)` 需要显式 `allow_reset=True`；`e2e_cleanup` 默认 dry-run，`--apply` 才删除；两个脚本 `DISABLE_SCHEDULER=True`（避免运行期触发备份）。

## 五、行动项

| ID | 行动项 | 负责人 | 截止 | 状态 |
| --- | --- | --- | --- | --- |
| A-1 | 恢复业务库（`ds_system` / `ds_data`）并校验行数 | 主程 | 2026-12-06 | ✅ 已完成 |
| A-2 | 护栏脚本落地（`_guard.py` + 两处接入 + 退出码 2） | 主程 | 2026-12-06 | ✅ 已完成 |
| A-3 | 护栏测试改为“先装间谍再断言” | 主程 | 2026-12-06 | ✅ 已完成 |
| A-4 | 负向验证（守卫失效时间谍仍挡住） | 主程 | 2026-12-06 | ✅ 已完成 |
| A-5 | 复盘文档与计划回写 | 主程 | 2026-12-06 | ✅ 已完成 |
| A-6 | 建议：验收后对业务库补一次 `backup_cli` 全量备份（当前最新备份 14:53，本次恢复即依赖它） | 主程 | Task8 收尾时 | ⬜ 待做 |
| A-7 | 建议：把“护栏/破坏性脚本测试必须先间谍化原语”写入 AGENTS.md 自检清单（需项目所有者同意） | 项目所有者 | — | ⬜ 待确认 |
| A-8 | 建议（可选）：`tests/conftest.py` 增加环境断言——pytest 进程里的 `DB_CONFIG['database']` 若为 `ds_system`/`ds_data` 则直接 fail，从环境层再兜一层 | 主程 | 阶段十二 Task6 | ⬜ 待做 |

## 六、教训（写给自己与后续协作者）

1. **TDD 对“危险动作”要改顺序**：先给危险原语装间谍，再写红灯用例；纯红灯用例只适用于纯函数。
2. **“红灯确认”本身可能是破坏性操作**：任何会进入 `DROP`/`DELETE`/`drop_physical_table` 的测试，都必须在第一次运行前确认“最坏情况下会删什么库”。
3. **三套库隔离不等于安全**：隔离只保护“测试不污染业务”，不保护“误配置把业务当测试”。真正的安全边界是**库名守卫 + 显式开关 + 间谍断言**三层。
4. **例行只读统计要定期做**：本次靠一次顺手 `SELECT COUNT(*)` 才发现事故，应把它固化成 Task 收尾检查项。
