# DS-System 开发规范

> 本项目为**私有单人项目**，不对外开源。以下规则对所有参与开发的 AI/人类协作者强制生效，
> 优先级高于 `docs/superpowers/plans/` 下的任何描述。开工前必须先读完本文件。

## 一、项目性质

- 私有项目，单人维护。**不引入** PR 流程、CI、CHANGELOG、CONTRIBUTING、Issue 模板。
- 版本管理唯一目的：**防止长线开发失控，保证任何时候都能回退到可运行状态**。

## 二、铁律：一个任务一次提交

这是本规范最重要的一条。过去曾因"攒着最后一起提交"导致 39 个文件长期滞留工作区，
一次误操作即全部丢失。

- **每完成一个 Task，必须立刻提交**，禁止攒批。
- 完成定义（DoD）三步，缺一不算完成：
  1. 该 Task 的 pytest 通过（并在提交信息中注明结果）；
  2. 计划文档中对应 `- [ ]` 改为 `- [x]`；
  3. 执行 `git commit`。
- 阶段验收通过后，打里程碑 tag（见第五节）。

## 三、提交信息格式

```text
<type>(<scope>): <阶段/任务号> <简述>
```

- `type` 取值：`feat` / `fix` / `refactor` / `test` / `docs` / `chore`
- `scope` 取模块名：`node` / `table` / `acl` / `auth` / `doc` / `frontend` / `ops`
- 示例：
  - `feat(node): 阶段一 节点树与 ACL 内核`
  - `feat(table): Task3 建表服务与结构演进`
  - `test(table): Task3 补充有损类型转换用例`
  - `docs(plan): 回写阶段一 Task1-9 完成状态`

**目的**：`git log --oneline` 本身就是一份可读的开发进度表。

## 四、分支策略

- `main` 常驻，**始终可运行**（测试全绿）。
- 开发一个 Task 时开短分支：`feat/phase2-task3`、`fix/phase1-login`。
- 测试通过后合回 `main` 并**立即删除**该分支。
- **禁止**长期挂 `dev` / `develop` 分支——单人开发下它只会变成第二个 main。
- 单人开发允许直接在 `main` 上小步提交；涉及跨多个文件的改动仍建议走短分支。

## 五、里程碑 tag

每阶段验收通过后打 tag，这是唯一的"后悔药"：

```powershell
git tag -a v0.1-phase1 -m "阶段一通过，全量 93 tests 绿"
git tag -a v0.2-phase2 -m "阶段二通过，全量 N tests 绿"
```

回退/对比用法：

```powershell
git diff v0.1-phase1 -- backend/     # 看阶段一之后改了什么
git checkout v0.1-phase1 -- backend/ # 精准捞回某个阶段的实现
```

## 六、提交前自检清单

- [ ] 显式 `git add <具体文件>`，**禁止 `git add .` / `git add -A`**
- [ ] 确认暂存区无 `.env`、`backups/`、`backend/uploads/`、`*.log`、`__pycache__`
- [ ] `git status` 中不残留本 Task 相关的未跟踪文件
- [ ] 提交信息符合第三节格式
- [ ] 计划文档复选框已同步更新

## 七、绝对不要提交的内容

| 内容 | 原因 |
| --- | --- |
| `.env` | 含数据库密码等真实配置，仓库里只保留 `.env.example` |
| `backups/*.sql` | 旧库真实业务数据导出 |
| `backend/uploads/` | 用户上传的实体文件 |
| `*.log`、`app.log` | 运行日志 |
| `.venv/`、`node_modules/` | 依赖目录 |

## 八、开发环境约定

- 所有命令在项目根目录执行，Python 统一用 `.venv\Scripts\python.exe`。
- 装包先 `.\.venv\Scripts\Activate.ps1`，再用 `uv pip install`。
- **测试串行执行**：测试库固定为 `ds_system_test` / `ds_data_test`，
  并行跑多个 pytest 会因 DDL 冲突产生假失败。禁止并行。
- 前端命令在 `frontend` 目录执行，使用 `npm`。

## 九、与计划文档的关系

- 实施计划位于 `docs/superpowers/plans/`，索引见其 `README.md`。
- **本文件优先**：若计划文档与本文冲突，以本文为准。
- 每完成一个 Task 必须回写计划中的复选框，保持文档与代码一致。

## 十、破坏性脚本与测试铁律（2026-12-06 事故后新增）

> 背景：阶段十二 Task2 在“护栏尚未实现”的红灯阶段直接跑真实 `reset_databases()`，
> 于 16:20:01 对业务库 `ds_system` / `ds_data` 执行了 `DROP DATABASE`（已从备份恢复）。
> 复盘：`docs/superpowers/reviews/2026-12-06-task2-business-db-incident.md`。

1. **先装间谍，再跑红灯**：任何会进入 `DROP` / `DELETE` / `drop_physical_table` /
   `reset_databases` / `cleanup(apply=True)` 的测试，第一次运行前必须先把危险原语
   （`ensure_database`、`create_app`、`serve`、`pymysql.connect`）换成间谍，
   并断言“从未被调用”（`assert calls == []`）。禁止对真实破坏函数做红灯确认。
2. **库名白名单**：一次性脚本只允许以 `_e2e` / `_probe` / `_test` 结尾的库；
   `ds_system` / `ds_data` 在脚本层直接拒绝，守卫必须放在**建立连接之前**
   （统一入口 `backend/scripts/_guard.py`）。
3. **环境层兜底**：pytest 启动时若发现 `DB_CONFIG['database']` 是业务库，直接 fail
   （见 `tests/conftest.py` 的 `_assert_safe_test_databases`）。
4. **每次 Task 收尾做一次只读统计**：对业务库执行
   `SELECT COUNT(*) FROM users / nodes / table_meta`，与上一轮基线比对；
   异常立刻停手定位，不继续下一步。
5. **恢复路径必须先验证再执行**：恢复前把备份导入临时库（如 `ds_system_rcheck`）
   核对行数，确认无误再动业务库；只恢复数据库，不覆盖 `backend/uploads`。
