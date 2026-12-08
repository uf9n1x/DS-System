"""B5 运维脚本的静态与行为校验（无法在本机实测 nssm，但可校验约定）。"""

import os
import re

import pytest


def _read(path):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, path), encoding='utf-8') as handle:
        return handle.read()


def test_drill_script_refuses_business_databases():
    """演练脚本必须硬编码拒绝业务库名。"""
    text = _read('deploy/drill_restore.ps1')

    assert 'ds_system' in text and 'ds_data' in text
    assert '-contains $name.ToLower()' in text
    assert '_drill' in text


def test_drill_script_skips_uploads_by_default():
    """默认不覆盖 uploads，需显式 -IncludeUploads。"""
    text = _read('deploy/drill_restore.ps1')

    assert '[switch]$IncludeUploads' in text
    assert '已跳过上传目录' in text


def test_drill_script_supports_dry_run():
    """必须有 -DryRun 且在其中提前返回。"""
    text = _read('deploy/drill_restore.ps1')

    assert '[switch]$DryRun' in text
    dry_block = text.split('if ($DryRun)')[1].split('return 0')[0]
    assert 'return 0' in text
    assert 'DROP DATABASE' not in dry_block


def test_restore_script_still_targets_business_databases():
    """生产恢复脚本仍指向业务库（这是它的职责），但与演练脚本分离。"""
    text = _read('deploy/restore.ps1')

    assert 'ds_system.sql' in text and 'ds_data.sql' in text
    assert '_drill' not in text, '生产恢复脚本不应混入演练逻辑'


def test_audit_cli_defaults_to_dry_run():
    """审计清理 CLI 默认 dry-run，必须显式 --apply。"""
    text = _read('backend/scripts/audit_cli.py')

    assert "action='store_true'" in text
    assert 'dry_run=not args.apply' in text
    assert '预览（未删除，加 --apply 执行）' in text


def test_env_example_documents_ops_variables():
    """示例环境变量必须包含运维配置项与默认值。"""
    text = _read('.env.example')

    for key in (
        'AUDIT_RETENTION_DAYS=180',
        'HEALTH_MIN_DISK_GB=2',
        'HEALTH_MAX_BACKUP_AGE_HOURS=48',
        'HEALTH_MAX_AUDIT_ROWS=1000000',
    ):
        assert key in text, f'缺少 {key}'


def test_deploy_readme_documents_ops_runbook():
    """部署手册必须包含演练与审计清理的操作说明。"""
    text = _read('deploy/README.md')

    assert 'drill_restore.ps1' in text
    assert 'audit_cli' in text
    assert 'AUDIT_RETENTION_DAYS' in text


def test_deploy_docs_cover_docker_and_offline():
    """部署文档必须覆盖 Docker 一键部署与内网断网部署。"""
    root_text = _read('deploy/README.md')
    docker_text = _read('deploy/docker/README.md')
    windows_text = _read('deploy/windows.md')
    linux_text = _read('deploy/linux.md')

    assert 'docker' in root_text.lower()
    assert '内网断网部署' in root_text

    assert 'docker save' in docker_text
    assert 'docker load' in docker_text
    assert 'docker-compose.offline.yml' in docker_text
    assert '--no-build' in docker_text
    assert '断网部署' in docker_text

    assert '内网断网部署' in windows_text
    assert 'uv pip download' in windows_text
    assert '--no-index' in windows_text

    assert '内网断网部署' in linux_text
    assert 'apt-get install --download-only' in linux_text
    assert '--no-index' in linux_text


def test_no_hardcoded_credentials_in_drill_script():
    """演练脚本不得内置真实密码（只允许参数默认值占位）。"""
    text = _read('deploy/drill_restore.ps1')

    assert not re.search(r'password\s*=\s*"[^"$]{12,}"', text, re.IGNORECASE)


def test_env_example_documents_export_guards():
    """导出防呆的两个环境变量必须写进示例。"""
    text = _read('.env.example')

    assert 'MAX_EXPORT_ROWS=200000' in text
    assert 'EXPORT_HINT_ROWS=50000' in text
