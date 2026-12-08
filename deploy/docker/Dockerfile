# DS-System 演示环境镜像：Python 3.11 + waitress + MySQL 客户端
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        default-mysql-client \
        tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt cryptography

COPY . .

RUN test -f frontend/dist/index.html || ( \
        echo "缺少 frontend/dist/index.html：请先在 frontend 目录执行 npm ci && npm run build" >&2; \
        exit 1; \
    )

RUN mkdir -p /data/uploads /app/backups /app/logs

EXPOSE 5010

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD curl -fsS http://127.0.0.1:5010/api/auth/health || exit 1

CMD ["python", "-m", "backend.scripts.run_waitress"]
