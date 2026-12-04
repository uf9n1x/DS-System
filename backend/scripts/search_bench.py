"""搜索基准：在一次性探针库上造数据，测 global_search 的耗时与查询次数。

用法::

    .venv\Scripts\python.exe -m backend.scripts.search_bench --rows 10000 --tables 20
    .venv\Scripts\python.exe -m backend.scripts.search_bench --rows 100000 --tables 50 --docs 200

安全护栏：探针库名必须以 `_bench` 结尾且不得是业务库，运行结束即 DROP。
"""

import argparse
import os
import statistics
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)
))))

import pymysql
from sqlalchemy import event, text

from backend.app import create_app
from backend.config import DATASHARE_DB_BIND, DB_CONFIG
from backend.extensions import db
from backend.models.document import Document, DocumentVersion
from backend.models.node import Node
from backend.models.table_meta import TableField, TableMeta
from backend.models.user import User
from backend.utils.auth import hash_password
from backend.utils.db import build_mysql_uri
from backend.scripts._guard import assert_throwaway_pair
from backend.services.search import global_search

SYSTEM_DB = os.getenv('BENCH_SYSTEM_DB', 'ds_system_bench')
DATA_DB = os.getenv('BENCH_DATA_DB', 'ds_data_bench')
PASSWORD = '{{SECRET_bench12pw}}'


def _recreate():
    """重建探针双库。"""
    assert_throwaway_pair(SYSTEM_DB, DATA_DB, '搜索基准')
    connection = pymysql.connect(
        host=DB_CONFIG['host'], port=DB_CONFIG['port'],
        user=DB_CONFIG['user'], password=DB_CONFIG['password'],
        charset='utf8mb4', autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            for name in (SYSTEM_DB, DATA_DB):
                cursor.execute(f'DROP DATABASE IF EXISTS `{name}`')
                cursor.execute(
                    f'CREATE DATABASE `{name}` DEFAULT CHARACTER SET utf8mb4 '
                    'COLLATE utf8mb4_unicode_ci'
                )
    finally:
        connection.close()


def _drop():
    """删除探针双库。"""
    connection = pymysql.connect(
        host=DB_CONFIG['host'], port=DB_CONFIG['port'],
        user=DB_CONFIG['user'], password=DB_CONFIG['password'],
        charset='utf8mb4', autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            for name in (SYSTEM_DB, DATA_DB):
                cursor.execute(f'DROP DATABASE IF EXISTS `{name}`')
    finally:
        connection.close()


def _create_app():
    """创建绑定探针双库的应用。"""
    return create_app({
        'TESTING': True,
        'DISABLE_SCHEDULER': True,
        'SQLALCHEMY_DATABASE_URI': build_mysql_uri(
            dict(DB_CONFIG, database=SYSTEM_DB)
        ),
        'SQLALCHEMY_BINDS': {
            DATASHARE_DB_BIND: build_mysql_uri(
                dict(DB_CONFIG, database=DATA_DB)
            ),
        },
    })


def _seed(tables, rows_per_table, docs):
    """造数：管理员 + 若干表（含行） + 若干文档。"""
    admin = User(
        username='admin', password_hash=hash_password(PASSWORD),
        role='admin', status='active',
    )
    db.session.add(admin)
    db.session.flush()

    root = Node(parent_id=None, node_type='category', name='基准根',
                path='', depth=1, sort_order=0)
    db.session.add(root)
    db.session.flush()
    root.path = f'/{root.id}/'
    db.session.flush()

    with db.engines['data'].begin() as connection:
        for index in range(tables):
            node = Node(parent_id=root.id, node_type='table',
                        name=f'基准表{index}', path='', depth=2,
                        sort_order=index)
            db.session.add(node)
            db.session.flush()
            node.path = f'{root.path}{node.id}/'
            physical = f'bench_{index}'
            meta = TableMeta(node_id=node.id, physical_name=physical,
                             row_count=0, version=0)
            db.session.add(meta)
            db.session.flush()
            db.session.add(TableField(
                table_meta_id=meta.id, name='f_1', display_name='姓名',
                field_type='text', is_required=False, sort_order=1,
            ))
            db.session.flush()
            connection.execute(text(
                f'CREATE TABLE `{physical}` ('
                'id BIGINT PRIMARY KEY AUTO_INCREMENT, '
                '`f_1` VARCHAR(255), `_version` INT DEFAULT 0, '
                '`_created_by` BIGINT, `_created_at` DATETIME, '
                '`_updated_by` BIGINT, `_updated_at` DATETIME)'
            ))
            payload = [
                {'v': f'第{index}表第{row}行 关键字内容'}
                for row in range(rows_per_table)
            ]
            connection.execute(
                text(f'INSERT INTO `{physical}` (`f_1`) VALUES (:v)'),
                payload,
            )

    for index in range(docs):
        node = Node(parent_id=root.id, node_type='document',
                    name=f'基准文档{index}', path='', depth=2,
                    sort_order=index)
        db.session.add(node)
        db.session.flush()
        node.path = f'{root.path}{node.id}/'
        document = Document(node_id=node.id)
        db.session.add(document)
        db.session.flush()
        db.session.add(DocumentVersion(
            document_id=document.id, version_no=1,
            filename=f'd{index}.txt', stored_name=f'd{index}.txt',
            size=1, content_text='正文里有关键字内容' * 20,
        ))
    db.session.commit()
    return admin


def _measure(app, admin, keyword, rounds):
    """重复执行搜索，返回耗时序列与查询次数。"""
    counter = {'queries': 0}

    def _count(conn, cursor, statement, *args):
        counter['queries'] += 1

    durations = []
    engine = db.engine
    event.listen(engine, 'before_cursor_execute', _count)
    try:
        with app.test_request_context():
            for _ in range(rounds):
                counter['queries'] = 0
                started = time.perf_counter()
                payload = global_search(admin, keyword)
                durations.append((time.perf_counter() - started) * 1000)
                last_queries = counter['queries']
    finally:
        event.remove(engine, 'before_cursor_execute', _count)
    return durations, last_queries, payload


def main():
    """命令行入口。"""
    parser = argparse.ArgumentParser(description='DS-System 搜索基准')
    parser.add_argument('--tables', type=int, default=20)
    parser.add_argument('--rows', type=int, default=10000,
                        help='总行数（均分到各表）')
    parser.add_argument('--docs', type=int, default=50)
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--keyword', default='关键字')
    args = parser.parse_args()

    rows_per_table = max(args.rows // max(args.tables, 1), 1)
    _recreate()
    started = time.perf_counter()
    try:
        app = _create_app()
        with app.app_context():
            import backend.models  # noqa: F401

            db.create_all()
            admin = _seed(args.tables, rows_per_table, args.docs)
            durations, queries, payload = _measure(
                app, admin, args.keyword, args.rounds
            )
            durations.sort()
            p50 = statistics.median(durations)
            p95 = durations[max(int(len(durations) * 0.95) - 1, 0)]
            print('基准结果')
            print(f'  表数={args.tables} 行数={rows_per_table * args.tables} '
                  f'文档数={args.docs}')
            print(f'  P50={p50:.1f}ms  P95={p95:.1f}ms  '
                  f'SQL 次数={queries}')
            print(f'  命中：分类 {len(payload["categories"])} / '
                  f'表 {len(payload["tables"])} / '
                  f'文档 {len(payload["documents"])}，'
                  f'truncated={payload["truncated"]}，'
                  f'degraded={payload["degraded"]}')
            print(f'  建库+造数耗时 {time.perf_counter() - started:.1f}s')
        return 0
    finally:
        _drop()
        print('探针库已删除')


if __name__ == '__main__':
    sys.exit(main())
