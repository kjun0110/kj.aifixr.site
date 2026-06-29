# KJ System Architecture

## 목차
1. [시스템 개요](#시스템-개요)
2. [전체 아키텍처](#전체-아키텍처)
3. [기술 스택](#기술-스택)
4. [인프라 구성](#인프라-구성)
5. [CI/CD 파이프라인](#cicd-파이프라인)
6. [애플리케이션 구조](#애플리케이션-구조)
7. [AI Service 아키텍처](#ai-service-아키텍처)
8. [보안 및 인증](#보안-및-인증)

---

## 시스템 개요

**KJ System**은 공급망 전반의 탄소배출량(PCF)을 산정하고 관리하는 SaaS 플랫폼입니다.

### 핵심 특징
- **Multi-tier 공급망 관리**: N단계 공급망 트리 구조
- **OPR/SUP 이원화**: 운영사와 공급업체 독립 관리
- **실시간 데이터 수집**: 생산/물류/에너지 데이터 월별 수집
- **자동 PCF 산정**: 수집 데이터 기반 탄소배출량 자동 계산
- **AI 기반 검증**: 이상 데이터 탐지 및 검증 자동화

---

## 전체 아키텍처

### 시스템 아키텍처 다이어그램

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                  ① CLIENT                                            │
│                                                                                      │
│  ┌────────────────────────────┐              ┌────────────────────────────┐        │
│  │   OPR Frontend (Vercel)    │              │   SUP Frontend (Vercel)    │        │
│  │   - Next.js 16             │              │   - Next.js 16             │        │
│  │   - React 18               │              │   - React 18               │        │
│  │   - TypeScript 5.7         │              │   - TypeScript 5.7         │        │
│  │   - Tailwind CSS 4.1       │              │   - Tailwind CSS 4.1       │        │
│  └──────────┬─────────────────┘              └──────────┬─────────────────┘        │
│             │                                           │                           │
│             └───────────────────┬───────────────────────┘                           │
│                                 │                                                   │
│                          1. REST API / SSE                                          │
│                             (HTTPS)                                                 │
└─────────────────────────────────┼───────────────────────────────────────────────────┘
                                  │
                                  │
┌─────────────────────────────────▼───────────────────────────────────────────────────┐
│                           ② API GATEWAY (예정)                                       │
│                                                                                      │
│  ┌────────────────────────────────────────────────────────────────────────────┐   │
│  │  Spring Boot Gateway                                                        │   │
│  │  - 2. Authentication (JWT 검증)                                             │   │
│  │  - 3. Authorization (Role 체크)                                             │   │
│  │  - 4. Rate Limiting (Redis)                                                 │   │
│  │  - 5. Routing                                                               │   │
│  │    ├─ /api/core/*  → Core API                                              │   │
│  │    └─ /api/ai/*    → AI Service                                            │   │
│  └────────────────────┬───────────────────────────┬────────────────────────────┘   │
└───────────────────────┼───────────────────────────┼──────────────────────────────────┘
                        │                           │
                        │                           │
        ┌───────────────▼──────────────┐   ┌────────▼─────────────────────────────┐
        │  ③ BACKEND - Core API        │   │  ④ AI DIAGNOSTICS ENGINE            │
        │     (AWS EC2)                │   │     (AWS EC2 - 예정)                │
        │                              │   │                                      │
        │  ┌────────────────────────┐ │   │  ┌────────────────────────────────┐ │
        │  │  FastAPI Server        │ │   │  │  FastAPI Server                │ │
        │  │  (Port 8000)           │ │   │  │  (Port 8001)                   │ │
        │  │                        │ │   │  │                                │ │
        │  │  6. Return             │ │   │  │  6. AI visual                  │ │
        │  │     response           │ │   │  │     anomaly                    │ │
        │  │                        │ │   │  │                                │ │
        │  │  7. Domain Modules     │ │   │  │  7. AI audio                   │ │
        │  │     ├─ iam/            │ │   │  │     anomaly                    │ │
        │  │     ├─ supply_chain/   │ │   │  │                                │ │
        │  │     ├─ data_mgmt/      │ │   │  │  ┌──────────────────────────┐ │ │
        │  │     ├─ pcf/            │ │   │  │  │  YOLO v8                 │ │ │
        │  │     ├─ invitation/     │ │   │  │  │  (Damage/Wear            │ │ │
        │  │     ├─ notification/   │ │   │  │  │   Defect Detection)      │ │ │
        │  │     └─ data_contract/  │ │   │  │  └──────────────────────────┘ │ │
        │  │                        │ │   │  │                                │ │
        │  │  8. Core Infrastructure│ │   │  │  ┌──────────────────────────┐ │ │
        │  │     ├─ database/       │ │   │  │  │  AST Model               │ │ │
        │  │     ├─ auth/           │ │   │  │  │  (Engine Sound           │ │ │
        │  │     └─ shared/         │ │   │  │  │   Anomaly Detection)     │ │ │
        │  └────────────────────────┘ │   │  │  └──────────────────────────┘ │ │
        │                              │   │  │                                │ │
        │  9. Async analysis           │   │  │  ┌──────────────────────────┐ │ │
        │     job queue                │   │  │  │  LangGraph Workflow      │ │ │
        │                              │   │  │  │  - Data Validation       │ │ │
        │                              │   │  │  │  - Anomaly Detection     │ │ │
        │                              │   │  │  │  - Recommendation        │ │ │
        │                              │   │  │  └──────────────────────────┘ │ │
        └──────────────┬───────────────┘   └──────────────┬───────────────────┘ │
                       │                                   │                      │
                       │                                   │                      │
┌──────────────────────▼───────────────────────────────────▼──────────────────────────┐
│                          ⑤ INFRASTRUCTURE                                            │
│                                                                                      │
│  ┌────────────────────────────┐  ┌────────────────────────────┐                   │
│  │  10. RabbitMQ              │  │  11. PostgreSQL (Main DB)  │                   │
│  │      (Message Broker)      │  │      (Neon DB)             │                   │
│  │      - Task Queue          │  │      - 70 Tables           │                   │
│  │      - Async Jobs          │  │      - Connection Pooling  │                   │
│  └────────────────────────────┘  └────────────────────────────┘                   │
│                                                                                      │
│  ┌────────────────────────────┐  ┌────────────────────────────┐                   │
│  │  12. Redis (Cache)         │  │  13. Neon Vector           │                   │
│  │      (Upstash)             │  │      (pgvector)            │                   │
│  │      - Session Store       │  │      - AI Embeddings       │                   │
│  │      - Rate Limiting       │  │      - Similarity Search   │                   │
│  │      - Cache Layer         │  └────────────────────────────┘                   │
│  └────────────────────────────┘                                                    │
│                                                                                      │
│  14. Path notification trigger                                                      │
│      - Webhook / Push Notification                                                  │
│                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────┐
│                          ⑥ EXTERNAL SYSTEMS                                          │
│                                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐                 │
│  │  Google OAuth    │  │  Gmail API       │  │  Climatiq API    │                 │
│  │  (Authentication)│  │  (Email)         │  │  (Emission Data) │                 │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘                 │
│                                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐                  │
│  │  Serverless API                                               │                  │
│  │  ├─ Gemini API (LLM Inference)                                │                  │
│  │  ├─ OpenAI API (Embedding - 선택적)                           │                  │
│  │  └─ Firebase FCM (Push Notification - 예정)                   │                  │
│  └──────────────────────────────────────────────────────────────┘                  │
│                                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐                  │
│  │  AWS S3 Storage                                               │                  │
│  │  - File Upload (Excel, Images)                                │                  │
│  │  - PCF Report Export                                          │                  │
│  └──────────────────────────────────────────────────────────────┘                  │
│                                                                                      │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

### 데이터 흐름 (Bidirectional sync & Unidirectional data flow)

```
1. Client Request
   Frontend → API Gateway → Backend

2. Authentication
   API Gateway → JWT 검증 → Redis (Session Check)

3. Authorization
   API Gateway → Role 체크 → Backend

4. Business Logic
   Backend → Database Query → Response

5. AI Processing (비동기)
   Backend → RabbitMQ → AI Service → Vector DB → Gemini API

6. Real-time Notification
   Backend → Firebase FCM → Client
   Backend → WebSocket/SSE → Client

7. External API Call
   Backend → Climatiq API (배출계수 조회)
   Backend → Gmail API (이메일 발송)
```

---

## 기술 스택

### Frontend
| 기술 | 버전 | 용도 |
|------|------|------|
| **Next.js** | 16.0.10 | React 프레임워크 (App Router, Server Components) |
| **React** | 18.3.1 | UI 라이브러리 |
| **React DOM** | 18.3.1 | React 렌더링 |
| **TypeScript** | 5.7.0 | 타입 안전성 |
| **Tailwind CSS** | 4.1.12 | 유틸리티 우선 CSS |
| **Vercel** | - | 호스팅 & 자동 배포 |

#### 주요 UI 라이브러리
| 라이브러리 | 버전 | 용도 |
|-----------|------|------|
| **Radix UI** | 1.x ~ 2.x | Headless UI 컴포넌트 (Accordion, Dialog, Dropdown 등) |
| **Material-UI** | 7.3.5 | Material Design 컴포넌트 |
| **Lucide React** | 0.487.0 | 아이콘 라이브러리 |
| **React Hook Form** | 7.55.0 | 폼 관리 |
| **Recharts** | 2.15.2 | 차트 라이브러리 (PCF 시각화) |
| **ReactFlow** | 11.11.4 | 플로우 다이어그램 (공급망 트리) |
| **React DnD** | 16.0.1 | 드래그 앤 드롭 |
| **date-fns** | 3.6.0 | 날짜 처리 |
| **XLSX** | 0.18.5 | Excel 파일 처리 |

### API Gateway (예정)
| 기술 | 용도 |
|------|------|
| Spring Boot | API Gateway |
| Spring Cloud Gateway | 라우팅, 인증 |

### Backend - Core API
| 기술 | 용도 |
|------|------|
| Python 3.11 | 백엔드 언어 |
| FastAPI | 웹 프레임워크 |
| SQLAlchemy 2.0 | ORM (비동기) |
| Alembic | DB 마이그레이션 |
| Pydantic v2 | 데이터 검증 |
| PyJWT | JWT 인증 |

### Backend - AI Service
| 기술 | 용도 |
|------|------|
| Python 3.11 | AI 백엔드 |
| FastAPI | AI API |
| LangGraph | AI 워크플로우 |
| LangChain | LLM 오케스트레이션 |
| Gemini SDK | Google AI |
| pgvector | 벡터 연산 |

### Database & Cache
| 기술 | 용도 |
|------|------|
| Neon PostgreSQL | 메인 DB (Serverless) |
| Neon Vector (pgvector) | 벡터 DB (임베딩) |
| Upstash Redis | 캐시 & 세션 |

### Infrastructure
| 기술 | 용도 |
|------|------|
| AWS EC2 | 백엔드 호스팅 |
| GitHub Actions | CI/CD |
| Vercel | 프론트엔드 호스팅 |
| Systemd | 서비스 관리 |

---

## 인프라 구성

### 1. Frontend (Vercel)

#### OPR Frontend
- **URL**: `https://opr.aifixr.site`
- **Repository**: Git 연동
- **배포**: main 브랜치 push 시 자동 배포
- **환경변수**: Vercel Dashboard에서 관리
  - `NEXT_PUBLIC_API_BASE`: `https://api.aifixr.site`
  - `NEXT_PUBLIC_ENV`: `production`

#### SUP Frontend
- **URL**: `https://sup.aifixr.site`
- **Repository**: Git 연동
- **배포**: main 브랜치 push 시 자동 배포

#### 특징
- **Edge Network**: 글로벌 CDN으로 빠른 로딩
- **자동 HTTPS**: SSL 인증서 자동 관리
- **Preview 배포**: PR별 미리보기 환경
- **Serverless Functions**: API Routes 지원

---

### 2. Backend (AWS EC2)

#### 인스턴스 정보
- **타입**: t2.medium 또는 t3.medium
- **vCPU**: 2 cores
- **메모리**: 4GB RAM
- **OS**: Ubuntu 22.04 LTS
- **Python**: 3.11
- **도메인**: `https://api.aifixr.site`

#### 포트 구성
- **8000**: Core API (FastAPI)
- **8001**: AI Service (FastAPI)
- **5432**: PostgreSQL (Neon - 외부)
- **6379**: Redis (Upstash - 외부)

#### Systemd 서비스 구성
```ini
# /etc/systemd/system/fastapi.service
[Unit]
Description=FastAPI Core API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/app
ExecStart=/usr/bin/python3.11 -m uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5
Environment="PATH=/home/ubuntu/.local/bin:/usr/bin"

[Install]
WantedBy=multi-user.target
```

#### 디렉토리 구조
```
/home/ubuntu/app/
├── main.py
├── requirements.txt
├── .env                    # GitHub Secrets에서 주입
├── alembic/
├── aifixr/
└── scripts/
    └── deploy.sh
```

---

### 3. Database (Neon PostgreSQL)

#### 연결 정보
- **호스트**: `ep-polished-violet-a115kn8q-pooler.ap-southeast-1.aws.neon.tech`
- **데이터베이스**: `neondb`
- **포트**: 5432
- **SSL**: Required
- **Connection String**: 
  ```
  postgresql://user:password@host/neondb?sslmode=require
  ```

#### 특징
- **Serverless**: 사용량 기반 자동 스케일링
- **Connection Pooling**: 내장 풀러로 연결 최적화
- **Branching**: Git처럼 DB 브랜치 생성 가능
- **Instant Restore**: 특정 시점 복구 (PITR)
- **Auto-suspend**: 비활성 시 자동 중지 (비용 절감)

#### 스키마 구성
- **총 70개 테이블**
- **8개 도메인**:
  1. Supply Chain (19 tables): 공급망 구조
  2. Data Management (27 tables): 데이터 수집
  3. PCF (6 tables): 탄소발자국 산정
  4. IAM (6 tables): 인증/권한
  5. Invitation (3 tables): 초대
  6. Data Contract (1 table): 계약
  7. Notification (5 tables): 알림
  8. Meta (3 tables): 세션/마이그레이션

#### 마이그레이션 관리
- **도구**: Alembic
- **전략**: `alembic upgrade heads` (분기 지원)
- **실행 시점**: 배포 시 자동 실행
- **버전 관리**: `alembic/versions/*.py`

---

### 4. Vector Database (Neon Vector)

#### 구성
- **확장**: pgvector extension
- **호스트**: Neon PostgreSQL과 동일
- **통합**: 기존 PostgreSQL 인프라 활용

#### 사용 목적
- **임베딩 저장**: 텍스트/데이터 벡터 표현
- **유사도 검색**: Cosine Similarity 기반
- **RAG**: 과거 데이터 참조 검색
- **이상 탐지**: 유사 패턴 비교

#### 테이블 구조
```sql
-- AI 임베딩 저장 테이블
CREATE TABLE ai_embeddings (
  id SERIAL PRIMARY KEY,
  entity_type VARCHAR(50),      -- 'production_data', 'energy_data' 등
  entity_id INT,                 -- 원본 데이터 ID
  embedding VECTOR(1536),        -- OpenAI embedding 차원
  metadata JSONB,                -- 추가 메타데이터
  created_at TIMESTAMP DEFAULT NOW()
);

-- 유사도 검색 인덱스 (IVFFlat)
CREATE INDEX ON ai_embeddings 
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- 유사도 검색 쿼리 예시
SELECT 
  entity_type,
  entity_id,
  1 - (embedding <=> '[0.1, 0.2, ...]') as similarity
FROM ai_embeddings
WHERE entity_type = 'production_data'
ORDER BY embedding <=> '[0.1, 0.2, ...]'
LIMIT 10;
```

#### 특징
- **PostgreSQL 통합**: 별도 인프라 불필요
- **pgvector**: 고성능 벡터 연산
- **Neon Serverless**: 자동 스케일링 지원
- **SQL 쿼리**: 일반 SQL과 벡터 검색 결합 가능

---

### 5. Cache (Upstash Redis)

#### 연결 정보
- **URL**: `https://famous-fox-73248.upstash.io`
- **프로토콜**: REST API (HTTP 기반)
- **리전**: Global (Multi-region)

#### 사용 목적
- **세션 저장**: JWT Refresh Token
  - `opr_refresh_sessions`: 운영사 세션
  - `sup_refresh_sessions`: 공급업체 세션
- **Rate Limiting**: API 호출 제한
  - 로그인: 5회/분
  - API 호출: 100회/분
- **캐시**: 자주 조회되는 데이터
  - 사용자 프로필
  - 공급망 트리 구조
- **Pub/Sub**: 실시간 알림 (예정)

#### 특징
- **Serverless**: 사용량 기반 과금
- **REST API**: HTTP로 접근 가능 (방화벽 친화적)
- **Global Replication**: 지연 시간 최소화
- **자동 백업**: 데이터 손실 방지

---

### 6. API Gateway (예정)

#### 구성
- **프레임워크**: Spring Boot 3.x + Spring Cloud Gateway
- **호스팅**: AWS EC2 (별도 인스턴스 또는 Core API와 동일)
- **포트**: 8080
- **언어**: Java 17+

#### 역할

**1. 라우팅**
```
/api/core/*     → Core API (http://localhost:8000)
/api/ai/*       → AI Service (http://localhost:8001)
```

**2. 인증/인가**
- JWT 토큰 검증 (Python Backend와 동일한 Secret 사용)
- 사용자 권한 체크 (OPR/SUP, Admin/Manager/Member)
- 토큰 갱신 처리

**3. Rate Limiting**
- Redis 기반 요청 제한
- IP별, 사용자별 제한
- 엔드포인트별 다른 제한

**4. 로깅 & 모니터링**
- 모든 API 호출 로그
- 응답 시간 측정
- 에러 추적 및 알림

**5. 로드 밸런싱**
- 여러 백엔드 인스턴스 분산
- Health Check
- Circuit Breaker

#### 라우팅 규칙
```yaml
spring:
  cloud:
    gateway:
      routes:
        - id: core-api
          uri: http://localhost:8000
          predicates:
            - Path=/api/core/**
          filters:
            - StripPrefix=2
            
        - id: ai-service
          uri: http://localhost:8001
          predicates:
            - Path=/api/ai/**
          filters:
            - StripPrefix=2
```

---

## CI/CD 파이프라인

### 1. Backend CI/CD (GitHub Actions)

#### Workflow 파일
**위치**: `.github/workflows/deploy.yml`

```yaml
name: Deploy to EC2

on:
  push:
    branches: [ main ]
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    
    steps:
    - name: Checkout code
      uses: actions/checkout@v4
    
    - name: Deploy to EC2
      env:
        PRIVATE_KEY: ${{ secrets.EC2_SSH_KEY }}
        HOST: ${{ secrets.EC2_HOST }}
        USER: ubuntu
      run: |
        # SSH 키 설정
        echo "$PRIVATE_KEY" > private_key.pem
        chmod 600 private_key.pem
        
        # 코드 전송 (--delete로 삭제된 파일 동기화)
        rsync -avz --delete \
          -e "ssh -i private_key.pem -o StrictHostKeyChecking=no" \
          --exclude '.git' \
          --exclude 'venv' \
          --exclude '__pycache__' \
          --exclude '*.pyc' \
          --exclude '.env' \
          ./ $USER@$HOST:/home/ubuntu/app/
        
        # .env 파일 별도 전송
        echo "${{ secrets.ENV_FILE }}" | \
          ssh -i private_key.pem -o StrictHostKeyChecking=no $USER@$HOST \
          'cat > /home/ubuntu/app/.env'
        
        # 배포 스크립트 실행
        ssh -i private_key.pem -o StrictHostKeyChecking=no $USER@$HOST \
          'bash /home/ubuntu/app/scripts/deploy.sh'
        
        # 정리
        rm -f private_key.pem
```

#### 배포 프로세스
```
┌─────────────────────────────────────────────────────────────┐
│  1. Git Push to main                                         │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  2. GitHub Actions Trigger                                   │
│     - Checkout code                                          │
│     - Setup SSH key                                          │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  3. Rsync to EC2                                             │
│     - 코드 동기화 (--delete)                                 │
│     - .env 파일 주입 (GitHub Secrets)                        │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  4. Deploy Script (scripts/deploy.sh)                        │
│     - pip install -r requirements.txt                        │
│     - alembic upgrade heads                                  │
│     - systemctl restart fastapi                              │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  5. Health Check                                             │
│     - systemctl is-active fastapi                            │
│     - GET /health 확인                                       │
└─────────────────────────────────────────────────────────────┘
```

#### 배포 스크립트
**위치**: `scripts/deploy.sh`

```bash
#!/bin/bash
set -e

echo "🚀 Starting deployment..."

cd /home/ubuntu/app

# 1. Python 의존성 설치
echo "📦 Installing dependencies..."
python3.11 -m pip install --user -r requirements.txt --upgrade

# 2. 환경변수 파일 권한 설정
if [ -f .env ]; then
    chmod 600 .env
    echo "✅ .env file configured"
fi

# 3. DB 마이그레이션
echo "📊 Running Alembic migrations..."
python3.11 -m alembic upgrade heads

# 4. FastAPI 서비스 재시작
echo "🔄 Restarting FastAPI service..."
sudo systemctl restart fastapi

# 5. 상태 확인
sleep 2
if sudo systemctl is-active --quiet fastapi; then
    echo "✅ FastAPI service is running"
else
    echo "❌ FastAPI service failed to start"
    sudo systemctl status fastapi --no-pager
    exit 1
fi

echo "✅ Deployment completed successfully!"
```

#### GitHub Secrets 관리

| Secret | 용도 | 예시 |
|--------|------|------|
| `EC2_SSH_KEY` | EC2 SSH 접속 키 | PEM 파일 내용 |
| `EC2_HOST` | EC2 인스턴스 IP/도메인 | `api.aifixr.site` |
| `ENV_FILE` | .env 파일 전체 내용 | `DATABASE_URL=...` |

---

### 2. Frontend CI/CD (Vercel)

#### 배포 프로세스
```
┌─────────────────────────────────────────────────────────────┐
│  1. Git Push to main                                         │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Vercel Auto Deploy                                       │
│     - Install dependencies (npm install)                     │
│     - Build Next.js (npm run build)                          │
│     - Run Tests (optional)                                   │
│     - Deploy to Edge Network                                 │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  3. Production Live                                          │
│     - https://opr.aifixr.site                                │
│     - https://sup.aifixr.site                                │
└─────────────────────────────────────────────────────────────┘
```

#### 환경변수 설정 (Vercel Dashboard)

| 변수 | 값 | 용도 |
|------|-----|------|
| `NEXT_PUBLIC_API_BASE` | `https://api.aifixr.site` | Backend API URL |
| `NEXT_PUBLIC_ENV` | `production` | 환경 구분 |
| `NEXT_PUBLIC_GA_ID` | `G-XXXXXXXXXX` | Google Analytics (선택적) |

#### Preview 배포
- **트리거**: Pull Request 생성 시
- **URL**: `https://pr-123-opr.vercel.app`
- **용도**: 코드 리뷰 전 기능 확인

---

## 애플리케이션 구조

### 디렉토리 구조
```
kj/
├── main.py                          # FastAPI 엔트리포인트
├── requirements.txt
├── alembic/                         # DB 마이그레이션
│   └── versions/
├── aifixr/
│   ├── core/                        # 핵심 인프라
│   │   ├── database/
│   │   ├── auth/
│   │   └── shared/
│   └── apps/                        # 도메인 모듈
│       ├── iam/
│       ├── supply_chain/
│       ├── data_mgmt/
│       ├── pcf/
│       ├── invitation/
│       ├── notification/
│       └── data_contract/
├── scripts/
│   └── deploy.sh
├── erd/                             # ERD 문서
└── architecture/                    # 아키텍처 문서
```

### 레이어드 아키텍처
```
Presentation (Routers)
    ↓
Application (Orchestrators)
    ↓
Domain (Services)
    ↓
Data Access (Repositories)
    ↓
Infrastructure (SQLAlchemy, Redis)
```

### API 엔드포인트 구조
```
/api/
  ├─ /iam/                  # 인증/권한
  │   ├─ /auth/
  │   ├─ /opr/
  │   └─ /sup/
  ├─ /supply-chain/         # 공급망
  ├─ /data-mgmt/            # 데이터 관리
  │   ├─ /opr/
  │   └─ /sup/
  ├─ /pcf/                  # PCF 산정
  ├─ /invitation/           # 초대
  └─ /notification/         # 알림
```

### 데이터베이스 아키텍처

#### 스키마 개요
- **총 70개 테이블**
- **8개 도메인**:
  1. **Supply Chain** (19 tables): 공급망 구조, 제품, 공급업체
  2. **Data Management** (27 tables): 생산/에너지/물류 데이터 수집
  3. **PCF** (6 tables): 탄소발자국 계산 및 결과
  4. **IAM** (6 tables): 사용자 인증 및 권한
  5. **Invitation** (3 tables): 공급업체 초대 및 온보딩
  6. **Data Contract** (1 table): 데이터 수집 계약
  7. **Notification** (5 tables): 알림 및 리마인더
  8. **Meta** (3 tables): 세션 및 마이그레이션

#### 핵심 테이블 관계
```
users (IAM)
  ├─ opr_profiles (1:1)
  │   └─ opr_organizations
  │       ├─ opr_suppliers
  │       └─ opr_customers
  │
  └─ sup_profiles (1:1)
      └─ opr_organizations

opr_projects (Supply Chain)
  ├─ opr_products
  │   └─ opr_product_variants
  │       ├─ opr_boms (BOM 구조)
  │       └─ opr_supply_chain_nodes (공급망 트리)
  │
  ├─ dm_data_requests (Data Management)
  │   ├─ dm_data_request_targets
  │   └─ dm_data_request_responses
  │
  ├─ opr_production_infos (월별 데이터)
  ├─ opr_energy_infos
  ├─ opr_transport_infos
  │
  └─ pcf_calculation_runs (PCF)
      └─ pcf_product_results
          ├─ pcf_scope_emissions
          ├─ pcf_logistics_segment_results
          ├─ pcf_result_contributions
          └─ pcf_emission_shares (업스트림 공유)
```

#### 데이터 스코프 계층
모든 데이터는 다음 스코프로 범위가 지정됩니다:

```
프로젝트 (project_id)
  └─ 제품 (product_id)
      └─ 제품 변형 (product_variant_id)
          └─ 공급업체 (supplier_id)
              └─ 공급망 노드 (supply_chain_node_id)
                  └─ 월 (year_month)
```

#### 주요 설계 패턴

**1. OPR/SUP 이원화**
- 운영사와 공급업체 데이터 격리
- 동일 스키마를 `opr_*`, `sup_*` 테이블로 분리
- 예: `opr_production_infos` ↔ `sup_delivered_products`

**2. 타임스탬프 Mixin**
- 모든 테이블에 `created_at`, `updated_at` 자동 관리
- `TimestampMixin` 클래스 상속

**3. 월별 기간 Mixin**
- 시계열 데이터의 월 단위 집계
- `MonthlyPeriodMixin` 클래스 (`year_month` 컬럼)

**4. 데이터 스코프 Mixin**
- 프로젝트/제품/공급업체 범위 지정
- `DataScopeMixin` 클래스 (`project_id`, `product_id`, `supplier_id` FK)

**5. 상태 머신 패턴**
- 데이터 제출/승인 프로세스 관리
- `status` 컬럼 + 상태 전이 로직
- 예: `draft → submitted → under_review → approved/rejected`

#### 인덱스 전략
주요 인덱스:
- `project_id` (모든 테이블)
- `product_variant_id` (데이터 수집 테이블)
- `supplier_id` (공급업체 관련 테이블)
- `year_month` (시계열 데이터)
- `status` (상태 관리 테이블)
- 복합 인덱스: `(project_id, product_variant_id, year_month)`

---

## AI Service 아키텍처

### 1. Core API와 AI Service 분리 이유
- **성능 격리**: AI 추론이 Core API 성능에 영향 방지
- **독립 배포**: AI 모델 업데이트 시 Core API 재배포 불필요
- **독립 스케일링**: AI 요청 증가 시 AI Service만 확장
- **장애 격리**: AI Service 장애 시에도 Core API 정상 작동

### 2. AI Service 구조
```
ai-service/
├── main.py
├── anomaly/                    # 이상 탐지
│   ├── routers/
│   ├── services/
│   └── workflows/
├── validation/                 # 데이터 검증
│   ├── routers/
│   ├── services/
│   └── workflows/
├── recommendation/             # 추천
│   ├── routers/
│   ├── services/
│   └── chains/
└── core/
    ├── vector/                 # Neon Vector 클라이언트
    ├── llm/                    # Gemini 클라이언트
    └── shared/
```

### 3. AI 데이터 흐름
```
Frontend (데이터 입력)
  ↓
API Gateway (/api/ai/validation/validate)
  ↓
AI Service (LangGraph Workflow)
  │
  ├─ Step 1: 기본 검증 (필수 필드, 타입, 범위)
  ├─ Step 2: 통계적 이상 탐지 (Z-score, IQR)
  ├─ Step 3: LLM 검증 (Gemini - 도메인 지식)
  ├─ Step 4: 유사 데이터 검색 (Vector DB)
  └─ Step 5: 추천 생성 (수정 제안 + 근거)
  ↓
Core API (결과 저장)
  ↓
Frontend (결과 표시)
```

### 4. Core API ↔ AI Service 통신
```python
# Core API에서 AI Service 호출
import httpx

async def validate_data_with_ai(data: dict) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://ai-service:8001/api/ai/validation/validate",
            json=data,
            timeout=30.0
        )
        return response.json()
```

### 5. AI 기능 상세

#### 이상 데이터 탐지
- **통계적 방법**: Z-score, IQR
- **시계열 분석**: 계절성, 추세
- **LLM 검증**: 도메인 지식 기반

#### 데이터 검증 자동화
- **LangGraph 워크플로우**: 단계별 검증
- **검증 항목**: 필수 필드 → 타입 → 범위 → 논리적 일관성

#### 유사 데이터 추천
- **Vector DB**: 임베딩 기반 유사도 검색
- **추천**: 과거 유사 사례, 평균값, 벤치마크

### 6. AI 배포 전략

**옵션 1: 동일 EC2 (초기)**
```
EC2 Instance
├─ Core API (Port 8000)
└─ AI Service (Port 8001)
```

**옵션 2: 별도 EC2 (확장)**
```
EC2-1: Core API (t3.medium)
EC2-2: AI Service (t3.large or g4dn.xlarge)
```

---

## 보안 및 인증

### 1. JWT 인증 플로우

#### 로그인 프로세스
```
┌─────────────────────────────────────────────────────────────┐
│  1. Login Request                                            │
│     POST /api/iam/auth/login                                 │
│     { email, password }                                      │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Verify Credentials                                       │
│     - 비밀번호 해시 비교 (Bcrypt)                            │
│     - 사용자 활성 상태 확인 (is_active)                      │
│     - 이메일 인증 확인 (is_verified)                         │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  3. Generate Tokens                                          │
│     - Access Token (15분, JWT)                               │
│       payload: { user_id, email, user_type, role }          │
│     - Refresh Token (7일, UUID)                              │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  4. Store Refresh Token                                      │
│     - Redis (opr_refresh_sessions / sup_refresh_sessions)    │
│     - Key: refresh_token                                     │
│     - Value: { user_id, expires_at }                         │
│     - TTL: 7 days                                            │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  5. Return Tokens                                            │
│     {                                                        │
│       access_token: "eyJ...",                                │
│       refresh_token: "uuid...",                              │
│       user: { id, email, user_type, role }                   │
│     }                                                        │
└─────────────────────────────────────────────────────────────┘
```

#### 토큰 갱신 프로세스
```
POST /api/iam/auth/refresh
{ refresh_token }
  ↓
Redis에서 Refresh Token 검증
  ↓
만료 여부 확인
  ↓
새로운 Access Token 발급
  ↓
Response { access_token }
```

#### 로그아웃 프로세스
```
POST /api/iam/auth/logout
{ refresh_token }
  ↓
Redis에서 Refresh Token 삭제
  ↓
Response { message: "Logged out" }
```

---

### 2. OAuth 2.0 (Google)

#### OAuth 플로우
```
┌─────────────────────────────────────────────────────────────┐
│  1. OAuth Login Request                                      │
│     GET /api/iam/auth/google                                 │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Redirect to Google                                       │
│     - Authorization URL                                      │
│     - Scope: email, profile                                  │
│     - Redirect URI: /api/iam/auth/google/callback            │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  3. User Grants Permission (Google)                          │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  4. Google Callback                                          │
│     GET /api/iam/auth/google/callback?code=...               │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  5. Exchange Code for Token                                  │
│     - Google API 호출                                        │
│     - Access Token 획득                                      │
│     - User Info 조회 (email, name, picture)                  │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  6. Create or Link Account                                   │
│     - 기존 이메일 계정 확인                                  │
│     - 있으면: OAuth 계정 연동 (iam_user_oauth_accounts)      │
│     - 없으면: 신규 계정 생성 + OAuth 연동                    │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│  7. Generate JWT Tokens                                      │
│     - Access Token + Refresh Token                           │
│     - Redirect to Frontend with tokens                       │
└─────────────────────────────────────────────────────────────┘
```

---

### 3. 권한 관리 (RBAC)

#### 역할 정의

| 역할 | 권한 | 대상 |
|------|------|------|
| **OPR Admin** | 전체 관리 | 프로젝트, 공급망, 데이터, PCF, 사용자 관리 |
| **OPR Manager** | 데이터 관리 | 데이터 수집, 검토, 승인, PCF 계산 |
| **OPR Member** | 읽기 전용 | 모든 데이터 조회만 가능 |
| **SUP Admin** | 자사 전체 관리 | 자사 데이터 전체 관리, 사용자 관리 |
| **SUP Manager** | 자사 데이터 입력 | 자사 데이터 입력/수정 (승인 전) |
| **SUP Member** | 자사 읽기 전용 | 자사 데이터 조회만 가능 |

#### 데이터 접근 제어

**OPR 사용자**:
- 자신의 `organization_id`에 속한 프로젝트만 접근
- 프로젝트 내 모든 공급업체 데이터 조회 가능
- 역할(`role`)에 따라 생성/수정/삭제 권한 차등

**SUP 사용자**:
- 자신의 `organization_id`에 속한 데이터만 접근
- 초대받은 `project_id`만 조회 가능
- 자신이 제출한 데이터만 수정 가능 (승인 전)
- 승인된 데이터는 수정 요청 필요 (`sup_modification_requests`)

#### FastAPI 의존성 주입
```python
from fastapi import Depends, HTTPException

async def get_current_user(
    token: str = Depends(oauth2_scheme)
) -> User:
    """JWT 토큰에서 현재 사용자 추출"""
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    user = await get_user_by_id(payload["user_id"])
    if not user:
        raise HTTPException(status_code=401)
    return user

async def require_opr_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    """OPR Admin 권한 필요"""
    if current_user.user_type != "opr" or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin permission required")
    return current_user

# 사용 예시
@router.post("/projects")
async def create_project(
    data: ProjectCreate,
    current_user: User = Depends(require_opr_admin)
):
    # OPR Admin만 프로젝트 생성 가능
    ...
```

---

### 4. 보안 설정

#### HTTPS/SSL
- **Frontend (Vercel)**: 자동 HTTPS, Let's Encrypt 인증서
- **Backend (EC2)**: 
  - 옵션 1: Let's Encrypt (Certbot)
  - 옵션 2: AWS ALB (Application Load Balancer)
- **Database (Neon)**: SSL Required (`sslmode=require`)

#### 환경변수 관리
- **개발 환경**: `.env` 파일 (Git 제외)
- **프로덕션 환경**: GitHub Secrets → EC2 배포 시 주입
- **민감 정보**: 
  - `JWT_SECRET`: 토큰 서명 키
  - `DATABASE_URL`: DB 연결 문자열
  - `GOOGLE_CLIENT_SECRET`: OAuth 클라이언트 시크릿
  - `UPSTASH_REDIS_REST_TOKEN`: Redis 접근 토큰

#### CORS 설정
```python
# main.py
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # 로컬 개발 (OPR)
        "http://localhost:3001",      # 로컬 개발 (SUP)
        "https://opr.aifixr.site",    # 프로덕션 (OPR)
        "https://sup.aifixr.site",    # 프로덕션 (SUP)
        "https://api.aifixr.site",    # API Gateway
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

#### Rate Limiting
```python
# Redis 기반 Rate Limiting
from redis import Redis

redis_client = Redis.from_url(REDIS_URL)

async def rate_limit(
    key: str,
    limit: int,
    window: int  # seconds
) -> bool:
    """Rate Limiting 체크"""
    current = redis_client.incr(key)
    if current == 1:
        redis_client.expire(key, window)
    return current <= limit

# 사용 예시
@router.post("/auth/login")
async def login(request: Request, data: LoginRequest):
    # IP 기반 Rate Limiting (5회/분)
    key = f"rate_limit:login:{request.client.host}"
    if not await rate_limit(key, limit=5, window=60):
        raise HTTPException(status_code=429, detail="Too many requests")
    ...
```

#### 보안 헤더
```python
# Security Headers
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response
```

---

## 배포 체크리스트

### Backend 배포 전
- [ ] 환경변수 확인 (`.env`)
- [ ] DB 마이그레이션 테스트
- [ ] 의존성 업데이트
- [ ] Linting 체크

### Backend 배포 후
- [ ] 헬스체크 (`/health`)
- [ ] API 테스트
- [ ] 로그 확인 (`systemctl status fastapi`)
- [ ] DB/Redis 연결 확인

### Frontend 배포 전
- [ ] 환경변수 확인 (Vercel)
- [ ] 빌드 테스트 (`npm run build`)
- [ ] TypeScript 타입 체크

### Frontend 배포 후
- [ ] 페이지 로딩 확인
- [ ] API 연동 테스트
- [ ] 인증 플로우 테스트

---

## 참고 자료

### 내부 문서
- **ERD**: `kj/erd/TABLE_ROLES_AND_LOGIC.md`
- **전체 DBML**: `kj/erd/erd_full_grouped.dbml`
- **시스템 개요**: `kj/erd/SYSTEM_OVERVIEW.md`

### 외부 문서
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://docs.sqlalchemy.org/
- Neon: https://neon.tech/docs
- Upstash: https://docs.upstash.com/redis

---

**작성일**: 2026-04-09  
**버전**: 1.1  
**문서 위치**: `kj/docs/architecture/ARCHITECTURE.md`
