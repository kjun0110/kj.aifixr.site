#!/bin/bash
set -e

echo "🚀 Starting deployment..."

cd /home/ubuntu/app

# Python 3.11로 의존성 설치 (venv 없이 시스템 Python 3.11 사용)
echo "📦 Installing dependencies..."
python3.11 -m pip install --user -r requirements.txt --upgrade

# 환경변수 파일 권한 설정
if [ -f .env ]; then
    chmod 600 .env
    echo "✅ .env file configured"
fi

# DB 마이그레이션 (.env의 DATABASE_URL 사용, alembic/env.py 참고)
# head가 1개일 때와 동일하게 동작하고, 분기로 head가 여러 개여도 모두 적용 가능
echo "📊 Running Alembic migrations..."
python3.11 -m alembic upgrade heads

# 서비스 재시작
echo "🔄 Restarting FastAPI service..."
sudo systemctl restart fastapi

# 상태 확인
sleep 2
if sudo systemctl is-active --quiet fastapi; then
    echo "✅ FastAPI service is running"
else
    echo "❌ FastAPI service failed to start"
    sudo systemctl status fastapi --no-pager
    exit 1
fi

echo "✅ Deployment completed successfully!"
