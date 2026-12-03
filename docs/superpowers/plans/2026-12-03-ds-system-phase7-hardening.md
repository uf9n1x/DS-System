# DS-System 知识库 第七阶段实施计划：稳定化与契约硬化

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在进入二期功能前，清掉一期遗留的旧路由、旧模型与死代码，修复迁移自相矛盾，补齐前后端契约测试、权限矩阵回归、强制改密、统一反馈层与 E2E 冒烟，保证后续重构有稳定地基。

**Architecture:** 后端只保留节点树 + 资料表 + 文档 + 授权 + 通知 + 备份这一套主链路；旧 `/api/data`、`/api/files`、`/api/users` 与旧模型全部删除，不做兼容层。前端只保留路由实际挂载的页面，API 调用统一走 `src/api/client.js`，所有交互反馈统一走 toast / modal，不再使用原生 `window.alert`。

**Tech Stack:** Python 3.11.14、Flask 3.0.0、Flask-JWT-Extended 4.6.0、Flask-SQLAlchemy 3.1.1、MySQL 8.0.45、pytest 8.3.4；Vue 3.5、Vite 7、Pinia 3、Tailwind CSS 3.4、Vitest、Playwright。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** 第一至第六阶段计划（当前基线 239 passed）

## Global Constraints

- 所有命令在 `D:\Mytools\Code_editor\All_code_project\other\DS-System` 执行；Python 统一用 `.venv\Scripts\python.exe`，装包先 `.\.venv\Scripts\Activate.ps1` 再 `uv pip install`。
- 终端必须用 PowerShell 7（`pwsh`），禁止 bash、Windows PowerShell 5.1、cmd。
- 测试库固定 `ds_system_test` / `ds_data_test`，串行执行，禁止污染 `ds_system` / `ds_data`。
- 每个 Task 严格 TDD：先写失败测试 → 确认失败原因符合预期 → 实现 → 跑该 Task pytest → 跑全量 pytest → 回写复选框 → 分两次提交（代码、计划）。
- 所有新增 Python 函数必须有中文 docstring；所有新增 Vue 组件使用 `<script setup>`，函数写中文注释。
- 不再新增旧系统兼容代码；旧表数据不自动删除，只删除旧代码与旧表结构，真实业务库清理必须单独确认。
- 前端每个 Task 结束必须 `npm run build` 通过；阶段七结束时 Playwright 冒烟通过。
- 阶段七完成前，不启动二期业务功能开发。

---

## 文件结构（第七阶段）

```text
backend/
├── app.py                     # 只注册主链路蓝图
├── models/
│   └── __init__.py            # 只导出当前主链路模型
├── routes/
│   ├── data.py                # 删除
│   ├── files.py               # 删除
│   └── users.py               # 删除
├── utils/
│   ├── data_utils.py          # 删除
│   └── file.py                # 删除
└── scripts/
    ├── migrate_phase2.py      # 修复“删完又建”
    ├── cleanup_legacy.py      # 新：显式清理旧表
    └── check_env.py           # 新：启动自检

frontend/src/
├── api/client.js              # 唯一 axios 入口
├── store/ui.js                # 新：toast / confirm / prompt
├── components/
│   ├── AppToaster.vue         # 新
│   ├── ConfirmDialog.vue      # 新
│   └── PromptDialog.vue       # 新
├── views/ChangePasswordView.vue # 新
└── router/index.js            # 增加 /change-password 与强制改密守卫

tests/
├── test_legacy_cleanup.py     # 新
├── test_schema_cleanup.py     # 新
├── test_api_contract.py       # 新
├── test_permission_matrix.py  # 新
├── test_force_password_change.py # 新
├── test_frontend_hygiene.py   # 新
└── test_health.py             # 新

frontend/e2e/
├── playwright.config.js       # 新
└── smoke.spec.js              # 新
```

---

### Task 1: 删除旧路由与旧模型

**Files:**
- Modify: `backend/app.py`
- Modify: `backend/models/__init__.py`
- Modify: `backend/utils/auth.py`
- Delete: `backend/routes/data.py`
- Delete: `backend/routes/files.py`
- Delete: `backend/routes/users.py`
- Delete: `backend/models/file.py`
- Delete: `backend/models/data_share.py`
- Delete: `backend/utils/data_utils.py`
- Delete: `backend/utils/file.py`
- Create: `tests/test_legacy_cleanup.py`

**Interfaces:**
- 保留：`/api/auth/*`、`/api/nodes/*`、`/api/tables/*`、`/api/documents/*`、`/api/search`、`/api/notifications/*`、`/api/recycle-bin/*`、`/api/admin/*`、`/api/access-requests/*`
- 删除：`/api/data/*`、`/api/files/*`、`/api/users/*`

- [x] **Step 1: 写失败的清理测试**

`tests/test_legacy_cleanup.py`：

```python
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
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_legacy_cleanup.py -v
```

预期：旧路由返回 200/403，旧模型仍存在，测试失败。

- [x] **Step 3: 删除旧实现**

执行顺序：

1. 从 `backend/app.py` 移除 `data_bp`、`files_bp`、`users_bp` 的 import 与 `register_blueprint`。
2. 从 `backend/models/__init__.py` 移除 `File`、`TableMetadata`、`TableAccess` 的 import 与 `__all__` 条目。
3. 从 `backend/utils/auth.py` 移除 `check_table_access` 与旧模型 import；保留密码、`get_current_user` 等主链路函数。
4. 删除 `backend/routes/data.py`、`files.py`、`users.py`。
5. 删除 `backend/models/file.py`、`data_share.py`。
6. 删除 `backend/utils/data_utils.py`、`file.py`。
7. 全仓库搜索 `TableMetadata`、`TableAccess`、`backend.routes.data`、`backend.utils.file`，清掉残留引用。

- [x] **Step 4: 运行清理测试**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_legacy_cleanup.py -v
```

预期：3 passed。

- [x] **Step 5: 跑全量测试**

```powershell
.venv\Scripts\python.exe -m pytest -q
```

预期：旧测试无引用后全量通过。

- [x] **Step 6: 提交**

```powershell
git add backend/app.py backend/models/__init__.py backend/utils/auth.py tests/test_legacy_cleanup.py
git add -u backend/routes backend/models backend/utils
git commit -m "refactor(core): 阶段七 Task1 删除一期旧路由与旧模型"
```

---

### Task 2: 修复迁移脚本与 schema 自检

**Files:**
- Modify: `backend/scripts/migrate_phase2.py`
- Modify: `backend/scripts/init_db.py`
- Create: `backend/scripts/cleanup_legacy.py`
- Create: `tests/test_schema_cleanup.py`

**Interfaces:**
- Produces: `cleanup_legacy.py --yes`，只删除 `files`、`table_access`、`table_metadata` 三张已知旧表。
- Produces: `init_db.py --check`，打印当前表清单与旧表残留。

- [x] **Step 1: 写失败的 schema 测试**

`tests/test_schema_cleanup.py`：

```python
"""测试库建表后不能出现一期旧表。"""

from sqlalchemy import inspect

from backend.extensions import db


LEGACY_TABLES = {'files', 'table_access', 'table_metadata'}


def test_create_all_does_not_create_legacy_tables(app):
    """模型导出清理后，create_all 不应再建旧表。"""
    with app.app_context():
        existing = set(inspect(db.engine).get_table_names())
    assert not (existing & LEGACY_TABLES)


def test_cleanup_script_only_targets_known_tables():
    """清理脚本的目标表必须写死，不能接受任意表名。"""
    from backend.scripts.cleanup_legacy import LEGACY_TABLES as targets

    assert targets == {'files', 'table_access', 'table_metadata'}
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_schema_cleanup.py -v
```

预期：测试库仍存在旧表或模块不存在。

- [x] **Step 3: 修复迁移与初始化**

要求：

1. `migrate_phase2.py` 删除 `db.create_all()` 前先确认旧模型已不再注册；只创建当前模型。
2. `init_db.py` 增加 `--check`，输出：
   - 两个库是否存在；
   - 当前表数量；
   - 是否存在旧表；
   - 管理员账号数量。
3. 新增 `cleanup_legacy.py`：
   - 常量 `LEGACY_TABLES = {'files', 'table_access', 'table_metadata'}`；
   - 必须 `--yes` 才执行；
   - 删除前打印表名与行数；
   - 只对 `ds_system` 执行。
4. 生产库清理前必须先执行一次备份，脚本提示 `backup_cli` 命令。

- [x] **Step 4: 在测试库验证**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_schema_cleanup.py -v
```

预期：2 passed。

- [x] **Step 5: 手动验证 `--check`**

```powershell
.venv\Scripts\python.exe -m backend.scripts.init_db --check
```

预期：输出当前表清单，并明确提示旧表是否存在。

- [x] **Step 6: 提交**

```powershell
git add backend/scripts/migrate_phase2.py backend/scripts/init_db.py backend/scripts/cleanup_legacy.py tests/test_schema_cleanup.py
git commit -m "fix(db): 阶段七 Task2 修复迁移并增加旧表自检"
```

---

### Task 3: API 契约测试

**Files:**
- Create: `tests/test_api_contract.py`

**Interfaces:**
- 覆盖：公开路由白名单、鉴权要求、统一错误结构、树/搜索/表行/文档字段契约。

- [x] **Step 1: 写契约测试**

`tests/test_api_contract.py` 至少包含：

```python
"""主链路 API 契约：鉴权、错误结构与关键字段。"""

import pytest


PUBLIC_ENDPOINTS = {
    ('GET', '/api/auth/health'),
    ('POST', '/api/auth/login'),
    ('POST', '/api/auth/register'),
}


def test_unknown_api_returns_json_404(client):
    """未知 API 统一返回 JSON 404。"""
    response = client.get('/api/not-exist')
    assert response.status_code == 404
    assert response.get_json()['error'] == '接口不存在'


def test_tree_node_contains_detail_ids(client, login, make_user):
    """树节点必须带真实表/文档主键。"""
    # 复用节点、资料表、文档创建辅助，断言 table_id / document_id
    ...


def test_table_rows_are_flat_field_payload(client, login, make_user):
    """表行返回 f_1 扁平字段，不嵌套 values。"""
    ...


def test_document_detail_contract(client, login, make_user):
    """文档详情包含 permission、current_version、versions。"""
    ...
```

- [x] **Step 2: 运行测试确认失败或暴露契约问题**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_api_contract.py -v
```

- [x] **Step 3: 修复契约问题**

契约测试暴露的问题必须在本 Task 修复；不允许改测试绕过。

- [x] **Step 4: 跑该 Task 与全量**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_api_contract.py -v
.venv\Scripts\python.exe -m pytest -q
```

- [x] **Step 5: 提交**

```powershell
git add tests/test_api_contract.py
git commit -m "test(api): 阶段七 Task3 增加主链路契约测试"
```

---

### Task 4: 权限矩阵回归

**Files:**
- Modify: `backend/services/acl_view.py`（如需要）
- Modify: `backend/services/access_requests.py`（如需要）
- Modify: `backend/services/documents.py`（如需要）
- Modify: `backend/services/tables.py`（如需要）
- Modify: `backend/services/recycle_bin.py`（如需要）
- Create: `tests/test_permission_matrix.py`

**口径：**
- 管理员对所有节点始终 `manage`，不受受保护节点影响。
- 普通用户无权限的受保护节点按“不存在”处理。
- 无权限但非受保护的节点作为受限叶子，只返回名称与类型。
- 用户组授权与用户授权取最高档。

- [x] **Step 1: 写权限矩阵测试**

覆盖矩阵：

| 主体 | 节点 | 期望 |
| --- | --- | --- |
| 管理员 | 受保护分类 | 树可见、详情 200、子节点 200、ACL 面板 200 |
| 普通用户 | 受保护分类 | 树不可见、详情 404、搜索不返回 |
| 普通用户 | 非受保护无权限节点 | 受限叶子，详情只返回名称/类型 |
| 用户组 | 授权 `view` | 树可见、可读、不可编辑 |
| 用户组 | 授权 `edit` | 可编辑行，不可删除节点 |
| 用户组 | 授权 `manage` | 可授权、可删除 |
| 回收站 | 管理员 | 可看所有批次 |
| 回收站 | 普通用户 | 只看自己可管理的批次 |

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_permission_matrix.py -v
```

- [x] **Step 3: 修复权限实现**

原则：先判断 `permission is None`，再判断受保护祖先；管理员跳过受保护隐藏逻辑。所有入口复用同一套 `effective_permission`。

- [x] **Step 4: 跑该 Task 与全量**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_permission_matrix.py -v
.venv\Scripts\python.exe -m pytest -q
```

- [x] **Step 5: 提交**

```powershell
git add backend/services tests/test_permission_matrix.py
git commit -m "fix(acl): 阶段七 Task4 统一权限矩阵与受保护节点口径"
```

---

### Task 5: 强制改密与修改密码页

**Files:**
- Modify: `backend/app.py`
- Modify: `backend/utils/auth.py`
- Create: `frontend/src/views/ChangePasswordView.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/TopBar.vue`
- Create: `tests/test_force_password_change.py`

**Interfaces:**
- 后端：`must_change_password=True` 时，除白名单外所有 `/api/*` 返回 403：

```json
{"error": "请先修改初始密码", "code": "password_change_required"}
```

- 白名单：`/api/auth/login`、`/api/auth/logout`、`/api/auth/me`、`/api/auth/change-password`、`/api/auth/health`
- 前端：`/change-password` 页面，登录后若 `must_change_password` 自动跳转。

- [x] **Step 1: 写失败测试**

`tests/test_force_password_change.py`：

```python
"""强制改密：未改密前只能访问认证白名单。"""

from tests.conftest import TEST_PASSWORD


def test_must_change_password_blocks_content(client, login, make_user):
    """未改密用户访问节点树返回 403 与专用 code。"""
    user = make_user('newbie', must_change_password=True)
    headers = login(user)

    response = client.get('/api/nodes/tree', headers=headers)

    assert response.status_code == 403
    assert response.get_json()['code'] == 'password_change_required'


def test_change_password_unblocks_content(client, login, make_user):
    """改密后恢复正常访问。"""
    user = make_user('newbie', must_change_password=True)
    headers = login(user)
    response = client.post('/api/auth/change-password', json={
        'old_password': TEST_PASSWORD,
        'new_password': 'NewPass#456',
    }, headers=headers)
    assert response.status_code == 200
    assert client.get('/api/nodes/tree', headers=headers).status_code == 200
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_force_password_change.py -v
```

- [x] **Step 3: 实现后端拦截**

在 `create_app` 注册 `before_request`：

- 只处理 `/api/` 路径；
- 白名单直接放行；
- 未登录交给 JWT 原有逻辑；
- 已登录且 `must_change_password` 为真时返回 403 + `code`。

- [x] **Step 4: 实现前端改密页与守卫**

- `ChangePasswordView.vue`：原密码、新密码、确认新密码、强度提示、提交后清理登录态并回登录页。
- 路由守卫：已登录且 `user.must_change_password` 时强制跳 `/change-password`。
- TopBar 用户菜单增加“修改密码”。

- [x] **Step 5: 验证**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_force_password_change.py -v
cd frontend
npm run build
cd ..
```

- [x] **Step 6: 提交**

```powershell
git add backend/app.py backend/utils/auth.py frontend/src/views/ChangePasswordView.vue frontend/src/router/index.js frontend/src/components/TopBar.vue tests/test_force_password_change.py
git commit -m "feat(auth): 阶段七 Task5 强制改密与修改密码页"
```

---

### Task 6: 前端 API 统一与死代码清理

**Files:**
- Delete: `frontend/src/views/DashboardView.vue`
- Delete: `frontend/src/views/DataShareView.vue`
- Delete: `frontend/src/views/FileManagerView.vue`
- Delete: `frontend/src/views/HomeView.vue`
- Delete: `frontend/src/views/TableDetailView.vue`
- Delete: `frontend/src/views/UserManagerView.vue`
- Delete: `frontend/src/views/HelloWorld.vue`
- Delete: `frontend/src/components/FileList.vue`
- Delete: `frontend/src/components/FileItem.vue`
- Delete: `frontend/src/components/FileUpload.vue`
- Delete: `frontend/src/store/users.js`
- Delete: `frontend/src/store/files.js`
- Delete: `frontend/src/store/data.js`
- Create: `tests/test_frontend_hygiene.py`

- [x] **Step 1: 写前端卫生测试**

`tests/test_frontend_hygiene.py` 扫描 `frontend/src`：

- 除 `api/client.js` 外，不允许 `import axios from 'axios'`；
- 不允许引用已删除页面/组件/store；
- 不允许出现旧路由字符串 `/data/`、`/files/`、`/users/`。

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_frontend_hygiene.py -v
```

- [x] **Step 3: 删除死代码并修引用**

删除后运行：

```powershell
cd frontend
npm run build
cd ..
```

- [x] **Step 4: 验证**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_frontend_hygiene.py -v
.venv\Scripts\python.exe -m pytest -q
```

- [x] **Step 5: 提交**

```powershell
git add tests/test_frontend_hygiene.py
git add -u frontend/src
git commit -m "refactor(frontend): 阶段七 Task6 清理死代码并统一 API 客户端"
```

---

### Task 7: 统一反馈层（Toast / Confirm / Prompt）

**Files:**
- Create: `frontend/src/store/ui.js`
- Create: `frontend/src/components/AppToaster.vue`
- Create: `frontend/src/components/ConfirmDialog.vue`
- Create: `frontend/src/components/PromptDialog.vue`
- Modify: `frontend/src/App.vue`
- Modify: 所有使用 `window.alert/confirm/prompt` 的视图
- Modify: `frontend/package.json`

**Interfaces:**
- `ui.toast(message, type)`：`success / error / info`
- `ui.confirm({ title, message, danger })`：返回 `Promise<boolean>`
- `ui.prompt({ title, label, defaultValue })`：返回 `Promise<string|null>`

- [x] **Step 1: 安装测试依赖**

```powershell
cd frontend
npm install -D vitest @vue/test-utils jsdom
```

`package.json` 增加：

```json
"test:unit": "vitest run"
```

- [x] **Step 2: 实现 UI store 与三个组件**

要求：

- Toast 右下角堆叠，最多 4 条，自动消失；
- Confirm 默认焦点在取消按钮，危险操作焦点在取消；
- Prompt 支持回车提交、ESC 取消；
- 所有弹层 `role="dialog"`、`aria-modal="true"`、焦点圈可见；
- 支持 `prefers-reduced-motion`。

- [x] **Step 3: 替换原生弹窗**

全仓库清理 `window.alert/confirm/prompt`，按语义替换：

- 成功提示 → `ui.toast(..., 'success')`
- 错误提示 → `ui.toast(errorMessage(error), 'error')`
- 删除确认 → `ui.confirm({ danger: true })`
- 命名输入 → `ui.prompt(...)`

- [x] **Step 4: 写组件测试**

至少覆盖：

- toast 自动消失与手动关闭；
- confirm 返回 true/false；
- prompt 返回输入值/null；
- ESC 关闭。

- [x] **Step 5: 验证**

```powershell
cd frontend
npm run test:unit
npm run build
cd ..
```

预期：测试通过，构建通过，源码中无原生弹窗。

- [x] **Step 6: 提交**

```powershell
git add frontend/src/store/ui.js frontend/src/components/AppToaster.vue frontend/src/components/ConfirmDialog.vue frontend/src/components/PromptDialog.vue frontend/src/App.vue frontend/package.json frontend/package-lock.json
git add -u frontend/src/views frontend/src/components
git commit -m "feat(ui): 阶段七 Task7 统一 toast 与确认弹层"
```

---

### Task 8: Playwright E2E 冒烟

**Files:**
- Create: `frontend/playwright.config.js`
- Create: `frontend/e2e/smoke.spec.js`
- Modify: `frontend/package.json`

**场景：**

1. 登录成功进入分类页，分类树可见；
2. 管理员打开受保护分类与文档成功；
3. 打开资料表，4 行示例数据可见；
4. 新建分类成功；
5. 普通用户看不到受保护分类；
6. 错误密码显示 toast，不跳页；
7. 回收站页面可打开。

- [x] **Step 1: 安装 Playwright**

```powershell
cd frontend
npm install -D @playwright/test
npx playwright install chromium
```

`package.json` 增加：

```json
"test:e2e": "playwright test"
```

- [x] **Step 2: 配置**

`playwright.config.js`：

- `baseURL: 'http://127.0.0.1:5173'`；
- `webServer` 不自动启动，要求用户先启动前后端；
- 失败截图与 trace 保留。

- [x] **Step 3: 写冒烟用例**

使用环境变量读取管理员密码，不写死：

```javascript
const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD
```

- [x] **Step 4: 运行**

```powershell
cd frontend
$env:DS_ADMIN_PASSWORD = "<管理员密码>"
npm run test:e2e
```

预期：7 个场景通过。

- [x] **Step 5: 提交**

```powershell
git add frontend/playwright.config.js frontend/e2e frontend/package.json frontend/package-lock.json
git commit -m "test(e2e): 阶段七 Task8 增加主链路冒烟"
```

---

### Task 9: 启动自检与健康检查

**Files:**
- Create: `backend/scripts/check_env.py`
- Modify: `backend/routes/auth.py`
- Create: `tests/test_health.py`
- Modify: `deploy/README.md`

**Interfaces:**
- `GET /api/auth/health` 返回：

```json
{
  "service": "ds-system",
  "status": "healthy",
  "checks": {
    "db": "ok",
    "uploads": "ok",
    "backups": "ok",
    "legacy_tables": []
  }
}
```

- [ ] **Step 1: 写失败测试**

覆盖：

- 健康检查包含 `checks`；
- 旧表存在时 `legacy_tables` 非空；
- `check_env.py` 在缺 mysqldump 时返回非 0。

- [ ] **Step 2: 实现 `check_env.py`**

检查项：

- MySQL 连接；
- 必要表是否存在；
- 旧表是否残留；
- `backend/uploads` 可写；
- `backups` 可写；
- `MYSQLDUMP` 路径存在；
- `nssm` 路径仅提示，不阻断开发环境。

- [ ] **Step 3: 接入健康检查**

`/api/auth/health` 每次请求做轻量检查，不执行重查询。

- [ ] **Step 4: 验证**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_health.py -v
.venv\Scripts\python.exe -m backend.scripts.check_env
```

- [ ] **Step 5: 提交**

```powershell
git add backend/scripts/check_env.py backend/routes/auth.py tests/test_health.py deploy/README.md
git commit -m "feat(ops): 阶段七 Task9 增加启动自检与健康检查"
```

---

## 阶段七验收

- [ ] 旧路由与旧模型全部删除，`app.url_map` 无 `/api/data`、`/api/files`、`/api/users`
- [ ] 旧表不再被 `create_all` 重建，`cleanup_legacy.py` 可显式清理
- [ ] 契约测试、权限矩阵、强制改密、前端卫生、健康检查全部通过
- [ ] 前端无全局 axios、无死页面、无原生弹窗
- [ ] Playwright 冒烟通过
- [ ] 清空测试库后全量 `pytest` 通过
- [ ] 打 tag：`v0.7-phase7`

---

## 自查：阶段七覆盖的审查问题

| 审查问题 | 对应任务 |
| --- | --- |
| 32 条旧路由仍注册 | Task 1 |
| `/api/data/test-table` 无鉴权 | Task 1 |
| 旧模型导致旧表重建 | Task 1、Task 2 |
| 旧 SQL 拼接与 traceback | Task 1 |
| 表/文档 ID 契约缺失 | Task 3 |
| 管理员被受保护节点挡住 | Task 4 |
| `must_change_password` 未落地 | Task 5 |
| 前端死代码与全局 axios | Task 6 |
| 83 处原生弹窗 | Task 7 |
| 无 E2E、无启动自检 | Task 8、Task 9 |
