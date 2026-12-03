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
