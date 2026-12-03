"""开发与 waitress 启动入口。"""

import os

from backend.app import create_app
from backend.config import DEBUG

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('APP_PORT', '5001')), debug=DEBUG)
