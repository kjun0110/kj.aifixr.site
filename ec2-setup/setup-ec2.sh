#!/bin/bash
# EC2 초기 설정 스크립트
# 사용법: ssh로 EC2 접속 후 이 스크립트를 복사하여 실행

set -e

echo "🚀 Starting EC2 setup for FastAPI..."

# 1. 시스템 업데이트
echo "📦 Updating system packages..."
sudo apt update && sudo apt upgrade -y

# 2. Python 3.11 설치 (Ubuntu 24.04는 기본 저장소에 3.11 없음 → deadsnakes PPA 사용)
echo "📦 Adding deadsnakes PPA for Python 3.11..."
sudo apt install software-properties-common -y
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update

echo "📦 Installing Python 3.11, Nginx, curl..."
sudo apt install python3.11 python3.11-venv nginx curl -y
curl -sS https://bootstrap.pypa.io/get-pip.py | python3.11

# 3. 애플리케이션 디렉토리 생성
echo "📁 Creating application directory..."
mkdir -p ~/app
cd ~/app

# 4. 기본 패키지 설치 (venv 없이 Python 3.11에 직접 설치)
echo "📦 Installing base Python packages..."
python3.11 -m pip install --user --upgrade pip
python3.11 -m pip install --user fastapi uvicorn python-dotenv

# 5. Systemd 서비스 파일 생성 (Python 3.11 직접 사용, venv 없음)
echo "⚙️ Creating systemd service..."
sudo tee /etc/systemd/system/fastapi.service > /dev/null <<EOF
[Unit]
Description=FastAPI Application
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/app
ExecStart=/usr/bin/python3.11 -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# 7. Nginx 설정
echo "🌐 Configuring Nginx..."
sudo tee /etc/nginx/sites-available/fastapi > /dev/null <<EOF
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
    }

    location /docs {
        proxy_pass http://127.0.0.1:8000/docs;
        proxy_set_header Host \$host;
    }

    location /openapi.json {
        proxy_pass http://127.0.0.1:8000/openapi.json;
        proxy_set_header Host \$host;
    }
}
EOF

# 8. Nginx 설정 활성화
echo "🔗 Enabling Nginx configuration..."
sudo ln -sf /etc/nginx/sites-available/fastapi /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# 9. Nginx 설정 검증
echo "✅ Testing Nginx configuration..."
sudo nginx -t

# 10. 서비스 시작 및 활성화
echo "🚀 Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable fastapi
sudo systemctl restart nginx

echo ""
echo "✅ EC2 setup completed successfully!"
echo ""
echo "📋 Next steps:"
echo "1. Deploy your code to /home/ubuntu/app/"
echo "2. Create .env file with your configuration"
echo "3. Install dependencies: python3.11 -m pip install --user -r requirements.txt"
echo "4. Start FastAPI service: sudo systemctl start fastapi"
echo "5. Check status: sudo systemctl status fastapi"
echo ""
echo "🔍 Useful commands:"
echo "  - View logs: sudo journalctl -u fastapi -f"
echo "  - Restart service: sudo systemctl restart fastapi"
echo "  - Check Nginx: sudo systemctl status nginx"
echo ""
