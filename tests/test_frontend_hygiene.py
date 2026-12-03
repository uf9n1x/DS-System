"""前端卫生：统一 API 客户端，且不得残留未挂载模块。"""

import re
from pathlib import Path


SRC = Path(__file__).resolve().parents[1] / 'frontend' / 'src'

DELETED_MODULES = (
    'views/DashboardView.vue',
    'views/DataShareView.vue',
    'views/FileManagerView.vue',
    'views/HomeView.vue',
    'views/TableDetailView.vue',
    'views/UserManagerView.vue',
    'components/HelloWorld.vue',
    'components/FileList.vue',
    'components/FileItem.vue',
    'components/FileUpload.vue',
    'store/users.js',
    'store/files.js',
    'store/data.js',
)


def test_deleted_frontend_modules_are_gone():
    """未挂载页面、旧文件组件与旧 store 必须彻底删除。"""
    remaining = [name for name in DELETED_MODULES if (SRC / name).exists()]
    assert remaining == []


def test_only_api_client_imports_axios():
    """axios 只能出现在统一客户端中。"""
    client = SRC / 'api' / 'client.js'
    offenders = []
    for path in SRC.rglob('*'):
        if path.suffix not in {'.js', '.vue'} or path == client:
            continue
        text = path.read_text(encoding='utf-8')
        if re.search(r"from\s+['\"]axios['\"]", text):
            offenders.append(str(path.relative_to(SRC)))
    assert offenders == []


def test_deleted_modules_are_not_referenced():
    """源码不能继续引用已删除模块。"""
    names = (
        'DashboardView', 'DataShareView', 'FileManagerView', 'HomeView',
        'TableDetailView', 'UserManagerView', 'HelloWorld',
        'FileList', 'FileItem', 'FileUpload',
        'store/data', 'store/files', 'store/users',
    )
    offenders = []
    for path in SRC.rglob('*'):
        if path.suffix not in {'.js', '.vue'}:
            continue
        text = path.read_text(encoding='utf-8')
        if any(name in text for name in names):
            offenders.append(str(path.relative_to(SRC)))
    assert offenders == []


def test_no_native_browser_dialogs():
    """交互反馈统一走 toast / 弹层，不能再用原生 alert/confirm/prompt。"""
    offenders = []
    for path in SRC.rglob('*'):
        if path.suffix not in {'.js', '.vue'}:
            continue
        text = path.read_text(encoding='utf-8')
        if re.search(r'window\.(alert|confirm|prompt)', text):
            offenders.append(str(path.relative_to(SRC)))
    assert offenders == []
