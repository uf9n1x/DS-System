"""路由覆盖扫描：检查每个 API 路由是否有测试引用与状态码断言。

用途（阶段十二 Task6）：把"接口有没有被 HTTP 级测试覆盖"从人工目检
变成可执行断言，避免再出现 `POST /api/auth/logout` 这种零测试路由。

用法::

    .venv/Scripts/python.exe -m tests.tools.route_coverage
    .venv/Scripts/python.exe -m tests.tools.route_coverage --json

判定口径（沿用阶段十一复核报告）：
- `referenced`：测试源码里出现过该路由的静态路径片段；
- `status_only`：只出现路径、但没有任何 `.status_code` 比较；
- `no_test_reference`：完全没出现过。

注意：这是**静态文本扫描**，不做数据流分析，因此只能证明"有人碰过这个 URL"，
不能证明断言正确。它的价值是让"零引用"这类漏网无法悄悄存在。
"""

import argparse
import json
import os
import re
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
)))
sys.path.insert(0, PROJECT_ROOT)

TEST_DIR = os.path.join(PROJECT_ROOT, 'tests')
SKIP_ENDPOINTS = {'api_not_found', 'static'}


def _api_rules():
    """返回 (path, methods, endpoint) 列表。"""
    from backend.app import create_app

    app = create_app({'TESTING': True, 'DISABLE_SCHEDULER': True})
    rules = []
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith('/api/'):
            continue
        if rule.endpoint in SKIP_ENDPOINTS:
            continue
        methods = sorted(
            method for method in rule.methods
            if method not in ('HEAD', 'OPTIONS')
        )
        rules.append((rule.rule, methods, rule.endpoint))
    return sorted(rules)


def _test_sources():
    """读取 tests/ 下全部 Python 源码文本。"""
    sources = {}
    for name in sorted(os.listdir(TEST_DIR)):
        if not name.endswith('.py'):
            continue
        path = os.path.join(TEST_DIR, name)
        with open(path, encoding='utf-8') as handle:
            sources[name] = handle.read()
    return sources


def _normalize(path):
    """把路由模板转成正则，`<int:x>` 等占位符匹配任意非斜杠片段。"""
    pattern = re.sub(r'<[^>]+>', r'[^/\\s\\\'"]+', re.escape(path).replace('\\<', '<'))
    pattern = pattern.replace(r'\ ', ' ')
    return re.compile(pattern)


def scan():
    """
    扫描全部 API 路由的测试引用情况。

    Returns:
        list[dict]: 每项含 path / methods / endpoint / referenced / status_assert。
    """
    sources = _test_sources()
    results = []
    for path, methods, endpoint in _api_rules():
        literal = path.split('<')[0].rstrip('/') or path
        referenced = []
        status_assert = False
        for name, text in sources.items():
            if literal and literal in text:
                referenced.append(name)
                # 同文件里同时出现 status_code 视为有状态断言（粗粒度）
                if '.status_code' in text or 'status_code' in text:
                    status_assert = True
        results.append({
            'path': path,
            'methods': methods,
            'endpoint': endpoint,
            'referenced': sorted(referenced),
            'status_assert': status_assert,
        })
    return results


def main():
    """命令行入口：打印汇总并按需输出 JSON。"""
    parser = argparse.ArgumentParser(description='DS-System 路由覆盖扫描')
    parser.add_argument('--json', action='store_true', help='输出 JSON')
    parser.add_argument(
        '--strict', action='store_true',
        help='存在 no_test_reference 时返回退出码 1',
    )
    args = parser.parse_args()

    results = scan()
    unreferenced = [item for item in results if not item['referenced']]
    status_only = [
        item for item in results
        if item['referenced'] and not item['status_assert']
    ]

    if args.json:
        print(json.dumps({
            'total': len(results),
            'no_test_reference': [item['path'] for item in unreferenced],
            'status_only': [item['path'] for item in status_only],
            'routes': results,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'API 路由总数: {len(results)}')
        print(f'零测试引用: {len(unreferenced)}')
        for item in unreferenced:
            print(f'  - {",".join(item["methods"]):10s} {item["path"]}')
        print(f'无状态断言: {len(status_only)}')
        for item in status_only:
            print(f'  - {",".join(item["methods"]):10s} {item["path"]}')

    if args.strict and unreferenced:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
