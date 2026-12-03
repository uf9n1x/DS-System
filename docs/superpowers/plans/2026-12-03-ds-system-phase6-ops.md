# DS-System 知识库 第六阶段实施计划：备份、定时任务与部署

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让系统可长期无人值守运行：每日数据库备份、上传目录增量备份、回收站 30 天清理、日志按天轮转、waitress 托管与 Windows 服务注册。

**Architecture:** 用 `waitress` 托管 Flask，`nssm` 注册为 Windows 服务；备份用 `mysqldump` + `zip`，由 Windows 任务计划每日触发；应用内提供“立即备份”按钮复用同一服务层。定时清理用 APScheduler 在应用进程内注册，避免额外服务。

**Tech Stack:** waitress 3.0.2、APScheduler 3.10.4、mysqldump（MySQL 8.0.45）、PowerShell 5.1、nssm 2.24。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** 第一至第五阶段计划

## Global Constraints

- 部署目标：单机 Windows，50 人以内；数据库沿用本机 MySQL 8.0.45。
- 备份目录固定 `D:\Mytools\Code_editor\All_code_project\other\DS-System\backups`，不与系统盘同分区（项目在 D 盘，已满足）。
- 数据库备份保留 30 天；上传目录随每日备份打包；日志保留 30 天按天轮转。
- 备份文件命名 `ds_backup_YYYYMMDD_HHMMSS.zip`，内含 `ds_system.sql`、`ds_data.sql`、`uploads/`。
- 回收站保留 30 天，由定时任务每日 03:00 清理。
- 服务使用专用低权限账号运行，不用 Administrator。
- 不引入 Docker、Celery、Redis。
- 所有新增 Python 函数必须有中文 docstring；PowerShell 脚本每个函数写注释。
- 每个任务结束运行对应测试或脚本校验；通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。

---

## 文件结构（第六阶段）

```text
backend/
├── services/
│   ├── backup.py             # 数据库与上传目录备份
│   └── scheduler.py          # APScheduler 定时任务
├── routes/
│   └── admin_backup.py       # POST /api/admin/backup
├── scripts/
│   ├── run_waitress.py       # 生产启动入口
│   └── backup_cli.py         # 任务计划调用的备份命令
└── logging_config.py         # 按天轮转日志

deploy/
├── install_service.ps1       # nssm 注册服务
├── uninstall_service.ps1     # 卸载服务
├── backup_task.ps1           # 注册每日备份任务计划
├── restore.ps1               # 从备份 zip 恢复
└── README.md                 # 部署与恢复手册

tests/
├── test_backup.py
├── test_scheduler.py
└── test_logging_config.py
```

---

### Task 1: 备份服务

**Files:**
- Create: `backend/services/backup.py`
- Create: `backend/scripts/backup_cli.py`
- Create: `tests/test_backup.py`

- [x] **Step 1: 写失败的备份测试**

`tests/test_backup.py`：

```python
"""备份：文件名、保留策略、zip 结构与失败处理测试。"""

import os
import zipfile
from datetime import datetime, timedelta

import pytest

from backend.errors import ApiError
from backend.services.backup import (
    backup_filename,
    create_backup,
    prune_old_backups,
)


def test_backup_filename_format():
    """备份文件名含日期时间。"""
    name = backup_filename(datetime(2026, 12, 3, 9, 30, 15))
    assert name == 'ds_backup_20261203_093015.zip'


def test_prune_removes_only_expired(tmp_path, monkeypatch):
    """只清理超过 30 天的备份文件。"""
    monkeypatch.setattr('backend.services.backup.BACKUP_DIR', str(tmp_path))
    old = tmp_path / 'ds_backup_20200101_000000.zip'
    fresh = tmp_path / 'ds_backup_20261201_000000.zip'
    old.write_bytes(b'old')
    fresh.write_bytes(b'new')
    old_time = (datetime.now() - timedelta(days=40)).timestamp()
    os.utime(old, (old_time, old_time))

    removed = prune_old_backups(keep_days=30)

    assert removed == 1
    assert not old.exists()
    assert fresh.exists()


def test_create_backup_packages_sql_and_uploads(tmp_path, monkeypatch, app):
    """备份 zip 内含两个库的 SQL 与 uploads 目录。"""
    monkeypatch.setattr('backend.services.backup.BACKUP_DIR', str(tmp_path))
    monkeypatch.setattr(
        'backend.services.backup.dump_database',
        lambda config, target: target.write_text('-- dump', encoding='utf-8'),
    )

    path = create_backup()

    assert os.path.exists(path)
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
    assert 'ds_system.sql' in names
    assert 'ds_data.sql' in names
    assert any(name.startswith('uploads/') for name in names)


def test_create_backup_cleans_partial_file_on_failure(tmp_path, monkeypatch):
    """mysqldump 失败时不留半成品 zip。"""
    monkeypatch.setattr('backend.services.backup.BACKUP_DIR', str(tmp_path))

    def boom(config, target):
        """模拟 mysqldump 失败。"""
        raise RuntimeError('mysqldump failed')

    monkeypatch.setattr('backend.services.backup.dump_database', boom)

    with pytest.raises(ApiError) as exc:
        create_backup()
    assert exc.value.status_code == 500
    assert not list(tmp_path.glob('*.zip'))


def test_dump_database_rejects_missing_mysqldump(monkeypatch, tmp_path):
    """找不到 mysqldump 时给出明确错误。"""
    from backend.services.backup import dump_database

    monkeypatch.setattr('backend.services.backup.MYSQLDUMP', 'not-exist.exe')
    with pytest.raises(ApiError) as exc:
        dump_database(
            {'user': 'root', 'password': 'x', 'host': '127.0.0.1',
             'port': 3306, 'database': 'ds_system'},
            tmp_path / 'a.sql',
        )
    assert exc.value.status_code == 500
    assert 'mysqldump' in exc.value.message
```

- [x] **Step 2: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_backup.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.backup'`。

- [x] **Step 3: 实现备份服务**

`backend/services/backup.py`：

```python
"""数据库与上传目录备份。"""

import os
import subprocess
import zipfile
from datetime import datetime, timedelta

from ..config import DATASHARE_DB_CONFIG, DB_CONFIG, UPLOAD_FOLDER
from ..errors import ApiError

BACKUP_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'backups',
)
MYSQLDUMP = os.getenv(
    'MYSQLDUMP_PATH',
    r'D:\Mytools\Web_tools\App_Databases\mysql8\bin\mysqldump.exe',
)
KEEP_DAYS = 30


def backup_filename(moment=None):
    """
    生成备份文件名。

    Args:
        moment: 时间点，缺省为当前时间。

    Returns:
        str: ds_backup_YYYYMMDD_HHMMSS.zip。
    """
    moment = moment or datetime.now()
    return f'ds_backup_{moment:%Y%m%d_%H%M%S}.zip'


def dump_database(config, target_path):
    """
    用 mysqldump 导出一个库。

    Args:
        config: 数据库配置字典。
        target_path: 输出 SQL 路径。
    """
    if not os.path.exists(MYSQLDUMP):
        raise ApiError(f'找不到 mysqldump：{MYSQLDUMP}', 500)
    command = [
        MYSQLDUMP,
        f"--host={config['host']}",
        f"--port={config['port']}",
        f"--user={config['user']}",
        f"--password={config['password']}",
        '--single-transaction',
        '--routines',
        '--events',
        '--default-character-set=utf8mb4',
        '--result-file',
        str(target_path),
        config['database'],
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=1800
    )
    if result.returncode != 0:
        raise ApiError(f'mysqldump 失败：{result.stderr.strip()[:500]}', 500)


def _add_uploads(archive, upload_root):
    """把上传目录写入 zip。"""
    if not os.path.isdir(upload_root):
        return
    for root, _, files in os.walk(upload_root):
        for name in files:
            absolute = os.path.join(root, name)
            relative = os.path.relpath(absolute, upload_root)
            archive.write(absolute, os.path.join('uploads', relative))


def create_backup():
    """
    生成一份完整备份 zip。

    Returns:
        str: 备份文件绝对路径。
    """
    os.makedirs(BACKUP_DIR, exist_ok=True)
    moment = datetime.now()
    target = os.path.join(BACKUP_DIR, backup_filename(moment))
    system_sql = os.path.join(BACKUP_DIR, f'.{moment:%Y%m%d%H%M%S}_system.sql')
    data_sql = os.path.join(BACKUP_DIR, f'.{moment:%Y%m%d%H%M%S}_data.sql')
    try:
        dump_database(DB_CONFIG, system_sql)
        dump_database(DATASHARE_DB_CONFIG, data_sql)
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.write(system_sql, 'ds_system.sql')
            archive.write(data_sql, 'ds_data.sql')
            _add_uploads(archive, UPLOAD_FOLDER)
    except Exception as exc:
        for path in (target, system_sql, data_sql):
            if os.path.exists(path):
                os.remove(path)
        if isinstance(exc, ApiError):
            raise
        raise ApiError(f'备份失败：{exc}', 500)
    finally:
        for path in (system_sql, data_sql):
            if os.path.exists(path):
                os.remove(path)
    return target


def prune_old_backups(keep_days=KEEP_DAYS):
    """
    清理超过保留期的备份。

    Args:
        keep_days: 保留天数。

    Returns:
        int: 删除的文件数。
    """
    if not os.path.isdir(BACKUP_DIR):
        return 0
    cutoff = (datetime.now() - timedelta(days=keep_days)).timestamp()
    removed = 0
    for name in os.listdir(BACKUP_DIR):
        if not name.endswith('.zip'):
            continue
        path = os.path.join(BACKUP_DIR, name)
        if os.path.getmtime(path) < cutoff:
            os.remove(path)
            removed += 1
    return removed


def list_backups():
    """
    列出全部备份文件，按时间倒序。

    Returns:
        list[dict]: 文件名、大小与时间。
    """
    if not os.path.isdir(BACKUP_DIR):
        return []
    items = []
    for name in os.listdir(BACKUP_DIR):
        if not name.endswith('.zip'):
            continue
        path = os.path.join(BACKUP_DIR, name)
        items.append({
            'name': name,
            'size': os.path.getsize(path),
            'created_at': datetime.fromtimestamp(
                os.path.getmtime(path)
            ).isoformat(),
        })
    return sorted(items, key=lambda item: item['created_at'], reverse=True)
```

- [x] **Step 4: 实现命令行备份入口**

`backend/scripts/backup_cli.py`：

```python
"""任务计划调用的备份命令。"""

import sys

from backend.services.backup import create_backup, prune_old_backups


def main():
    """执行备份与清理，返回进程退出码。"""
    try:
        path = create_backup()
        removed = prune_old_backups()
        print(f'备份完成：{path}')
        print(f'清理旧备份：{removed} 个')
        return 0
    except Exception as exc:
        print(f'备份失败：{exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
```

- [x] **Step 5: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_backup.py -v
```

预期：5 passed。

- [x] **Step 6: 手动执行一次真实备份**

```powershell
.venv\Scripts\python.exe -m backend.scripts.backup_cli
```

预期：打印备份路径；`backups` 下出现 `ds_backup_*.zip`，打开确认内含两个 SQL 与 uploads。

---

### Task 2: 定时任务与日志轮转

**Files:**
- Create: `backend/services/scheduler.py`
- Create: `backend/logging_config.py`
- Create: `tests/test_scheduler.py`
- Create: `tests/test_logging_config.py`
- Modify: `backend/app.py`（初始化日志与调度器）
- Modify: `requirements.txt`

- [ ] **Step 1: 安装 APScheduler**

```powershell
.\.venv\Scripts\Activate.ps1
uv pip install "APScheduler==3.10.4"
```

`requirements.txt` 追加：

```text

# 定时任务
APScheduler==3.10.4
```

- [ ] **Step 2: 写失败的定时与日志测试**

`tests/test_scheduler.py`：

```python
"""定时任务注册与执行测试。"""

from backend.services.scheduler import build_scheduler, run_daily_maintenance


def test_scheduler_registers_three_jobs(app):
    """调度器注册回收站清理、备份、备份清理三个任务。"""
    scheduler = build_scheduler()
    jobs = {job.id for job in scheduler.get_jobs()}

    assert jobs == {'purge_recycle_bin', 'daily_backup', 'prune_backups'}
    scheduler.shutdown(wait=False)


def test_daily_maintenance_runs_all_steps(app, monkeypatch):
    """维护任务依次执行回收站清理、备份与旧备份清理。"""
    calls = []
    monkeypatch.setattr(
        'backend.services.scheduler.purge_expired',
        lambda days: calls.append(('purge', days)) or 2,
    )
    monkeypatch.setattr(
        'backend.services.scheduler.create_backup',
        lambda: calls.append(('backup', None)) or 'x.zip',
    )
    monkeypatch.setattr(
        'backend.services.scheduler.prune_old_backups',
        lambda: calls.append(('prune', None)) or 1,
    )

    result = run_daily_maintenance()

    assert [item[0] for item in calls] == ['purge', 'backup', 'prune']
    assert result == {'purged': 2, 'backup': 'x.zip', 'pruned': 1}


def test_daily_maintenance_continues_after_backup_failure(app, monkeypatch):
    """备份失败不影响后续清理，但结果里标记失败。"""
    monkeypatch.setattr(
        'backend.services.scheduler.purge_expired', lambda days: 0
    )

    def boom():
        """模拟备份失败。"""
        raise RuntimeError('disk full')

    monkeypatch.setattr('backend.services.scheduler.create_backup', boom)
    monkeypatch.setattr(
        'backend.services.scheduler.prune_old_backups', lambda: 3
    )

    result = run_daily_maintenance()

    assert result['backup_error'] == 'disk full'
    assert result['pruned'] == 3
```

`tests/test_logging_config.py`：

```python
"""日志轮转配置测试。"""

import logging
import os

from backend.logging_config import configure_logging


def test_configure_logging_writes_daily_files(tmp_path, monkeypatch):
    """日志写入 app.log，轮转后缀由 TimedRotatingFileHandler 处理。"""
    monkeypatch.setattr('backend.logging_config.LOG_DIR', str(tmp_path))
    logger = configure_logging(force=True)

    logger.info('hello')
    for handler in logger.handlers:
        handler.flush()

    assert 'app.log' in os.listdir(tmp_path)
```

- [ ] **Step 3: 运行测试确认失败**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_scheduler.py tests/test_logging_config.py -v
```

预期：`ModuleNotFoundError: No module named 'backend.services.scheduler'`。

- [ ] **Step 4: 实现日志配置**

`backend/logging_config.py`：

```python
"""按天轮转的日志配置。"""

import logging
import os
from logging.handlers import TimedRotatingFileHandler

LOG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs'
)
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'


def configure_logging(force=False):
    """
    配置根日志器：按天轮转，保留 30 天。

    Args:
        force: 是否移除已有 handler 后重配。

    Returns:
        logging.Logger: 根日志器。
    """
    os.makedirs(LOG_DIR, exist_ok=True)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    if force:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
    if logger.handlers:
        return logger

    file_handler = TimedRotatingFileHandler(
        os.path.join(LOG_DIR, 'app.log'),
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8',
        delay=True,
    )
    file_handler.suffix = '%Y%m%d'
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(console)
    return logger
```

注意：`TimedRotatingFileHandler` 的 `suffix` 决定轮转文件名，实际轮转后为 `app.log.20261203`；当天写入的仍是 `app.log`，测试已按此断言。

- [ ] **Step 5: 实现调度器**

`backend/services/scheduler.py`：

```python
"""APScheduler 定时任务：回收站清理、每日备份。"""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .backup import create_backup, prune_old_backups
from .recycle_bin import purge_expired

LOGGER = logging.getLogger(__name__)


def run_daily_maintenance():
    """
    执行每日维护：清回收站、备份、清旧备份。

    Returns:
        dict: 各步骤结果或错误。
    """
    result = {'purged': 0, 'backup': None, 'pruned': 0}
    try:
        result['purged'] = purge_expired(days=30)
    except Exception as exc:
        LOGGER.exception('回收站清理失败')
        result['purge_error'] = str(exc)
    try:
        result['backup'] = create_backup()
    except Exception as exc:
        LOGGER.exception('每日备份失败')
        result['backup_error'] = str(exc)
    try:
        result['pruned'] = prune_old_backups(keep_days=30)
    except Exception as exc:
        LOGGER.exception('旧备份清理失败')
        result['prune_error'] = str(exc)
    return result


def build_scheduler():
    """
    构建调度器并注册三个任务。

    Returns:
        BackgroundScheduler: 未启动的调度器。
    """
    scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
    scheduler.add_job(
        purge_expired,
        CronTrigger(hour=3, minute=0),
        id='purge_recycle_bin',
        kwargs={'days': 30},
        replace_existing=True,
    )
    scheduler.add_job(
        create_backup,
        CronTrigger(hour=2, minute=0),
        id='daily_backup',
        replace_existing=True,
    )
    scheduler.add_job(
        prune_old_backups,
        CronTrigger(hour=4, minute=0),
        id='prune_backups',
        kwargs={'keep_days': 30},
        replace_existing=True,
    )
    return scheduler


def start_scheduler(app):
    """
    在应用进程中启动调度器，避免调试重载时重复启动。

    Args:
        app: Flask 应用。

    Returns:
        BackgroundScheduler | None: 已启动的调度器。
    """
    if app.config.get('TESTING') or app.config.get('DISABLE_SCHEDULER'):
        return None
    scheduler = build_scheduler()
    scheduler.start()
    app.extensions['scheduler'] = scheduler
    LOGGER.info('定时任务已启动')
    return scheduler
```

- [ ] **Step 6: 在应用工厂接入**

`backend/app.py` 的 `create_app` 中，替换 `_configure_logging` 调用为：

```python
from .logging_config import configure_logging

configure_logging()
```

并在 `create_app` 返回前加入：

```python
from .services.scheduler import start_scheduler

start_scheduler(app)
```

同时把 `backend/app.py` 中原来的 `_configure_logging` 函数删除，避免重复配置。

- [ ] **Step 7: 运行测试确认通过**

```powershell
.venv\Scripts\python.exe -m pytest tests/test_scheduler.py tests/test_logging_config.py -v
```

预期：4 passed。

- [ ] **Step 8: 检查点**

```powershell
.venv\Scripts\python.exe -m pytest -v
```

预期：全部通过（测试环境 `TESTING=True`，调度器不启动）。

---

### Task 3: 立即备份接口

**Files:**
- Create: `backend/routes/admin_backup.py`
- Modify: `backend/app.py`（注册 `admin_backup` 蓝图）

**Interfaces:**
- Produces: `GET /api/admin/backup`（备份列表）
- Produces: `POST /api/admin/backup`（立即备份，返回文件名与大小）

- [ ] **Step 1: 实现接口**

`backend/routes/admin_backup.py`：

```python
"""管理员备份接口。"""

import os

from flask import Blueprint, jsonify

from ..errors import ApiError
from ..services.audit import record_audit
from ..services.backup import create_backup, list_backups, prune_old_backups
from ..utils.auth import get_current_user

bp = Blueprint('admin_backup', __name__, url_prefix='/api/admin/backup')


@bp.route('', methods=['GET'], strict_slashes=False)
def get_backups():
    """列出已有备份。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以查看备份', 403)
    return jsonify({'backups': list_backups()}), 200


@bp.route('', methods=['POST'], strict_slashes=False)
def trigger_backup():
    """立即执行一次备份。"""
    user = get_current_user()
    if user.role != 'admin':
        raise ApiError('只有管理员可以触发备份', 403)
    path = create_backup()
    prune_old_backups()
    record_audit(
        'backup.create',
        target_type='backup',
        target_name=os.path.basename(path),
        detail={'size': os.path.getsize(path)},
        user=user,
    )
    from ..extensions import db

    db.session.commit()
    return jsonify({
        'backup': {
            'name': os.path.basename(path),
            'size': os.path.getsize(path),
        },
    }), 201
```

在 `backend/app.py` 注册：

```python
from .routes.admin_backup import bp as admin_backup_bp

app.register_blueprint(admin_backup_bp)
```

- [ ] **Step 2: 手动验证**

启动开发服务后：

```powershell
.venv\Scripts\python.exe app.py
```

用管理员令牌调用：

```powershell
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5001/api/auth/login -ContentType 'application/json' -Body '{"username":"admin","password":"<管理员密码>"}').access_token
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5001/api/admin/backup -Headers @{ Authorization = "Bearer $token" }
```

预期：返回 `backup.name` 与 `size`，`backups` 目录新增文件。

---

### Task 4: waitress 启动与 Windows 服务

**Files:**
- Create: `backend/scripts/run_waitress.py`
- Create: `deploy/install_service.ps1`
- Create: `deploy/uninstall_service.ps1`
- Create: `deploy/backup_task.ps1`
- Modify: `requirements.txt`

- [ ] **Step 1: 安装 waitress**

```powershell
.\.venv\Scripts\Activate.ps1
uv pip install "waitress==3.0.2"
```

`requirements.txt` 追加：

```text

# 生产 WSGI 服务器
waitress==3.0.2
```

- [ ] **Step 2: 实现生产启动入口**

`backend/scripts/run_waitress.py`：

```python
"""waitress 生产启动入口。"""

import os
import sys

from waitress import serve

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

from backend.app import create_app


def main():
    """启动 waitress，监听 0.0.0.0:5001。"""
    app = create_app()
    host = os.getenv('APP_HOST', '0.0.0.0')
    port = int(os.getenv('APP_PORT', '5001'))
    threads = int(os.getenv('WAITRESS_THREADS', '8'))
    print(f'DS-System 启动于 http://{host}:{port}，线程数 {threads}')
    serve(app, host=host, port=port, threads=threads, ident='DS-System')


if __name__ == '__main__':
    main()
```

- [ ] **Step 3: 编写服务安装脚本**

`deploy/install_service.ps1`：

```powershell
# 使用 nssm 把 DS-System 注册为 Windows 服务
param(
    [string]$ServiceName = "DSSystem",
    [string]$NssmPath = "C:\Tools\nssm\nssm.exe",
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$RunAsUser = ".\ds_system"
)

$ErrorActionPreference = "Stop"

# 校验前置条件：nssm、虚拟环境、启动脚本必须存在
function Assert-Prerequisites {
    if (-not (Test-Path $NssmPath)) { throw "找不到 nssm：$NssmPath" }
    $python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { throw "找不到虚拟环境 Python：$python" }
    $entry = Join-Path $ProjectRoot "backend\scripts\run_waitress.py"
    if (-not (Test-Path $entry)) { throw "找不到启动脚本：$entry" }
    return @{ Python = $python; Entry = $entry }
}

# 注册服务并设置工作目录、日志与自动重启
function Install-Service {
    param($Context)
    & $NssmPath install $ServiceName $Context.Python $Context.Entry
    & $NssmPath set $ServiceName AppDirectory $ProjectRoot
    & $NssmPath set $ServiceName AppStdout (Join-Path $ProjectRoot "backend.out.log")
    & $NssmPath set $ServiceName AppStderr (Join-Path $ProjectRoot "backend.err.log")
    & $NssmPath set $ServiceName AppRotateFiles 1
    & $NssmPath set $ServiceName AppRotateOnline 1
    & $NssmPath set $ServiceName AppRotateBytes 10485760
    & $NssmPath set $ServiceName Start SERVICE_AUTO_START
    & $NssmPath set $ServiceName AppExit Default Restart
    & $NssmPath set $ServiceName AppRestartDelay 5000
}

# 可选：把服务登录账号改为专用低权限账号
function Set-ServiceAccount {
    param($User)
    if ($User) {
        $credential = Get-Credential -UserName $User -Message "输入服务账号密码"
        & $NssmPath set $ServiceName ObjectName $credential.UserName $credential.GetNetworkCredential().Password
    }
}

$context = Assert-Prerequisites
Install-Service -Context $context
Set-ServiceAccount -User $RunAsUser
Start-Service $ServiceName
Write-Host "服务 $ServiceName 已安装并启动，访问 http://<本机IP>:5001"
```

- [ ] **Step 4: 编写卸载与备份任务脚本**

`deploy/uninstall_service.ps1`：

```powershell
# 停止并卸载 DS-System 服务
param(
    [string]$ServiceName = "DSSystem",
    [string]$NssmPath = "C:\Tools\nssm\nssm.exe"
)

$ErrorActionPreference = "Stop"

# 先停服务再移除，避免文件占用
function Remove-DsService {
    if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
        Stop-Service -Name $ServiceName -Force
        & $NssmPath remove $ServiceName confirm
        Write-Host "服务 $ServiceName 已卸载"
    } else {
        Write-Host "服务 $ServiceName 不存在"
    }
}

Remove-DsService
```

`deploy/backup_task.ps1`：

```powershell
# 注册每日 02:00 执行的备份任务计划
param(
    [string]$TaskName = "DSSystem-Backup",
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$RunAt = "02:00"
)

$ErrorActionPreference = "Stop"

# 用虚拟环境 Python 调用备份命令
function Register-BackupTask {
    $python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { throw "找不到虚拟环境 Python：$python" }
    $action = New-ScheduledTaskAction -Execute $python `
        -Argument "-m backend.scripts.backup_cli" -WorkingDirectory $ProjectRoot
    $trigger = New-ScheduledTaskTrigger -Daily -At $RunAt
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Settings $settings -Description "DS-System 每日备份" -Force
    Write-Host "任务计划 $TaskName 已注册，每日 $RunAt 执行"
}

Register-BackupTask
```

- [ ] **Step 5: 验证启动入口**

```powershell
.venv\Scripts\python.exe -c "import backend.scripts.run_waitress as m; print('ok')"
```

预期：输出 `ok`，不实际启动服务器。

---

### Task 5: 恢复脚本与部署手册

**Files:**
- Create: `deploy/restore.ps1`
- Create: `deploy/README.md`
- Modify: `.gitignore`（忽略 backups、logs）
- Modify: `README.md`（补充部署入口）

- [ ] **Step 1: 编写恢复脚本**

`deploy/restore.ps1`：

```powershell
# 从备份 zip 恢复数据库与上传目录
param(
    [Parameter(Mandatory = $true)][string]$BackupZip,
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$MysqlPath = "D:\Mytools\Web_tools\App_Databases\mysql8\bin\mysql.exe",
    [string]$DbUser = "root",
    [string]$DbPassword = "root"
)

$ErrorActionPreference = "Stop"

# 解压备份到临时目录
function Expand-Backup {
    $temp = Join-Path $env:TEMP ("ds_restore_" + (Get-Date -Format "yyyyMMddHHmmss"))
    New-Item -ItemType Directory -Path $temp | Out-Null
    Expand-Archive -LiteralPath $BackupZip -DestinationPath $temp -Force
    return $temp
}

# 导入单个库，先删后建
function Restore-Database {
    param($SqlFile, $Database)
    if (-not (Test-Path $SqlFile)) { throw "缺少 SQL 文件：$SqlFile" }
    & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" -e "DROP DATABASE IF EXISTS ``$Database``; CREATE DATABASE ``$Database`` DEFAULT CHARACTER SET utf8mb4;"
    & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" $Database -e "source $SqlFile"
    Write-Host "已恢复数据库 $Database"
}

# 覆盖上传目录
function Restore-Uploads {
    param($Source)
    $target = Join-Path $ProjectRoot "backend\uploads"
    if (Test-Path $Source) {
        if (Test-Path $target) { Remove-Item -LiteralPath $target -Recurse -Force }
        Copy-Item -LiteralPath $Source -Destination $target -Recurse -Force
        Write-Host "已恢复上传目录"
    }
}

$temp = Expand-Backup
Restore-Database -SqlFile (Join-Path $temp "ds_system.sql") -Database "ds_system"
Restore-Database -SqlFile (Join-Path $temp "ds_data.sql") -Database "ds_data"
Restore-Uploads -Source (Join-Path $temp "uploads")
Remove-Item -LiteralPath $temp -Recurse -Force
Write-Host "恢复完成，请重启 DSSystem 服务"
```

- [ ] **Step 2: 编写部署手册**

`deploy/README.md`：

```markdown
# DS-System 部署与恢复手册

## 前置条件

- Windows Server 2019+ 或 Windows 10/11
- Python 3.11（项目 `.venv` 已就绪）
- MySQL 8.0.45，监听 127.0.0.1:3306
- nssm 2.24，路径 `C:\Tools\nssm\nssm.exe`

## 首次部署

1. 复制 `.env.example` 为 `.env`，填写数据库账号与 `ADMIN_INIT_PASSWORD`。
2. 初始化数据库：

```powershell
.\.venv\Scripts\Activate.ps1
.venv\Scripts\python.exe -m backend.scripts.init_db
```

3. 构建前端：

```powershell
cd frontend
npm install
npm run build
cd ..
```

4. 注册服务：

```powershell
powershell -ExecutionPolicy Bypass -File deploy\install_service.ps1
```

5. 注册每日备份任务：

```powershell
powershell -ExecutionPolicy Bypass -File deploy\backup_task.ps1
```

## 日常运维

- 服务启停：`Get-Service DSSystem`、`Restart-Service DSSystem`
- 日志：`logs\app.log`，按天轮转，保留 30 天
- 备份：`backups\ds_backup_*.zip`，保留 30 天
- 手动备份：管理员登录后调用 `POST /api/admin/backup`

## 恢复

```powershell
powershell -ExecutionPolicy Bypass -File deploy\restore.ps1 -BackupZip "D:\...\backups\ds_backup_20261203_020000.zip"
Restart-Service DSSystem
```

## 回滚

1. `Stop-Service DSSystem`
2. `git checkout <上一个可用提交>`
3. `frontend` 重新 `npm run build`
4. 如涉及表结构，执行对应阶段 `backend\scripts\migrate_phase*.py`
5. `Start-Service DSSystem`
```

- [ ] **Step 3: 更新忽略项**

`.gitignore` 追加：

```text

# 运行期产物
backups/
logs/
```

- [ ] **Step 4: 更新 README 入口**

在根 `README.md` 末尾追加：

```markdown
## 生产部署

见 `deploy/README.md`。
```

- [ ] **Step 5: 校验脚本语法**

```powershell
Get-ChildItem deploy\*.ps1 | ForEach-Object {
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($_.FullName, [ref]$null, [ref]$errors) | Out-Null
    if ($errors) { Write-Host "$($_.Name): $($errors[0].Message)" } else { Write-Host "$($_.Name): OK" }
}
```

预期：四个脚本均输出 `OK`。

---

## 自查：规格覆盖与上线检查

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 2.3 waitress 托管、nssm 服务、开机自启 | Task 4 |
| 11 每日 mysqldump、保留 30 天、立即备份按钮 | Task 1、Task 3 |
| 11 上传目录备份、备份 zip 含 SQL + 文件 | Task 1 |
| 11 日志按天轮转保留 30 天 | Task 2 |
| 9.2 回收站 30 天定时清理 | Task 2 |
| 备份/彻底删除审计 | Task 3（备份），回收站在第一阶段已实现 |

### 上线前检查清单

1. `.env` 中数据库密码、`JWT_SECRET_KEY`、`SECRET_KEY`、`ADMIN_INIT_PASSWORD` 全部改为强随机值，且 `.env` 未入库。
2. `backend.scripts.init_db` 已在生产库执行一次，管理员首次登录强制改密。
3. `frontend/dist` 为最新构建，`/` 与静态资源可正常访问。
4. `GET /api/auth/health` 返回 200。
5. 手动触发一次备份，确认 zip 可解压、SQL 可导入测试库。
6. 注册每日备份任务后，用 `schtasks /query /tn DSSystem-Backup` 确认存在。
7. 服务重启后自动拉起，回收站定时任务日志无异常。
8. 关闭调试：`.env` 中 `DEBUG=False`。

### 本计划采用的实现口径（需评审确认）

1. **备份范围**：每日备份包含 `uploads` 全量，不做增量差异；50 人规模下体积可控，恢复更简单。
2. **备份位置**：固定项目下 `backups`，需人工定期复制到另一块磁盘；规格要求“另一磁盘”，本计划提供目录约定，实际异地复制由运维执行。
3. **调度器位置**：APScheduler 跑在应用进程内，多进程部署会重复执行；本项目单进程 waitress，满足前提。
4. **日志目录**：从项目根 `app.log` 改为 `logs/app.log`，避免与根目录旧日志混用。
5. **恢复脚本**：会 `DROP DATABASE` 后重建，执行前必须确认目标环境；脚本内不做二次确认，由操作者负责。
6. **服务账号**：脚本支持 `RunAsUser`，但需要交互输入密码；无人值守安装时可先跳过，上线前再改。

### 类型与命名一致性检查

- 备份文件名统一 `ds_backup_YYYYMMDD_HHMMSS.zip`。
- 服务名统一 `DSSystem`，任务计划名 `DSSystem-Backup`。
- 日志路径统一 `logs/app.log`，轮转后缀 `%Y%m%d`。
- 备份目录统一 `backups/`，已在 `.gitignore` 排除。
