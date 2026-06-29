# KJ FastAPI Project

FastAPI application with CI/CD deployment to AWS EC2.

## 🚀 Features

- FastAPI REST API
- PostgreSQL Database (Neon)
- Redis Cache (Upstash)
- CI/CD with GitHub Actions
- Nginx Reverse Proxy
- Systemd Service Management

## 📋 Prerequisites

- Python 3.11 (권장)
- Conda (선택사항, 로컬 개발용)
- AWS EC2 Instance (Ubuntu 24.04)
- GitHub Repository

## 🔍 타입 검사

- 이 프로젝트에서는 **Mypy를 사용하지 않습니다.**
- 타입 검사는 **IDE 기본 검사(Pyright / Basedpyright 등)에만** 맡깁니다.

## 🛠️ Local Development

### Option 1: Conda 환경 사용 (권장)

1. Conda 환경 생성 및 활성화:
```bash
conda create -n torch311 python=3.11 -y
conda activate torch311
```

2. 의존성 설치:
```bash
cd kj
pip install -r requirements.txt
```

### Option 2: venv 사용

1. 가상환경 생성:
```bash
python3.11 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

2. 의존성 설치:
```bash
pip install -r requirements.txt
```

3. Copy environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

4. Run the application:
```bash
# Conda 환경 사용 시
conda activate torch311
uvicorn main:app --reload

# venv 사용 시
source venv/bin/activate  # Windows: venv\Scripts\activate
uvicorn main:app --reload
```

5. Access the API:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs

## 🚢 Deployment

### EC2 Setup (One-time)

1. SSH into EC2:
```bash
ssh -i "kj.pem" ubuntu@your-ec2-host
```

2. Install dependencies (Python 3.11만 설치, venv 없음):
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3.11 python3.11-distutils nginx curl -y
curl -sS https://bootstrap.pypa.io/get-pip.py | python3.11
```

3. Create app directory:
```bash
mkdir -p ~/app
cd ~/app
```

4. Create systemd service:
```bash
sudo nano /etc/systemd/system/fastapi.service
```

Paste the following (Python 3.11 직접 사용, venv 없음):
```ini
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
```

5. Configure Nginx:
```bash
sudo nano /etc/nginx/sites-available/fastapi
```

Paste the following:
```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

6. Enable services:
```bash
sudo ln -s /etc/nginx/sites-available/fastapi /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
sudo systemctl enable fastapi
sudo systemctl start fastapi
```

### GitHub Secrets Setup

Add these secrets in GitHub repository settings:

- `EC2_SSH_KEY`: Content of kj.pem file
- `EC2_HOST`: ec2-43-202-111-163.ap-northeast-2.compute.amazonaws.com
- `ENV_FILE`: Content of .env file

### Deployment

Push to main branch:
```bash
git add .
git commit -m "Deploy to EC2"
git push origin main
```

GitHub Actions will automatically deploy to EC2.  
배포 시 `ec2-setup/deploy.sh`가 **`alembic upgrade head`** 를 실행합니다 (`.env`의 `DATABASE_URL` 필요). 스키마 변경 시 로컬에서 마이그레이션 파일을 만들고 Git에 포함해 푸시하세요.

## 📊 Monitoring

Check service status:
```bash
sudo systemctl status fastapi
```

View logs:
```bash
sudo journalctl -u fastapi -f
```

Test API:
```bash
curl http://your-ec2-host/health
```

## 🔧 Troubleshooting

Restart service:
```bash
sudo systemctl restart fastapi
```

Check Nginx:
```bash
sudo systemctl status nginx
sudo nginx -t
```

Check ports:
```bash
sudo netstat -tulpn | grep :8000
```
