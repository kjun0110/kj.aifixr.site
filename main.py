from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from aifixr.apps.notification.v1.spokes.services.scheduling import (
            start_reminder_scheduler,
            stop_reminder_scheduler,
        )

        start_reminder_scheduler()
    except Exception:
        pass
    yield
    try:
        from aifixr.apps.notification.v1.spokes.services.scheduling import (
            stop_reminder_scheduler,
        )

        stop_reminder_scheduler()
    except Exception:
        pass


app = FastAPI(
    title="KJ API",
    description="FastAPI application with CI/CD deployment",
    version="1.0.0",
    lifespan=lifespan,
)

def _cors_allow_origins() -> list[str]:
    """
    CORS 규칙:
    - credentials 포함 요청은 allow_origins="*" 가 허용되지 않음(브라우저에서 차단됨)
    - 게이트웨이(8080) 직호출/프론트(3000/3001) 개발/운영 도메인을 명시 허용
    - 필요 시 환경변수 CORS_ALLOW_ORIGINS="a,b,c" 로 덮어쓰기
    """
    raw = (os.getenv("CORS_ALLOW_ORIGINS") or "").strip()
    if raw:
        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    return [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        # 게이트웨이를 브라우저에서 직접 부르는 경우(디버그/스웨거 등)
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        # 운영 프론트
        "https://opr.aifixr.site",
        "https://sup.aifixr.site",
        "https://api.aifixr.site",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allow_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to KJ API",
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "database": "connected" if os.getenv("DATABASE_URL") else "not configured",
        "redis": "connected" if os.getenv("UPSTASH_REDIS_REST_URL") else "not configured",
    }


@app.get("/api/test")
async def test_endpoint():
    return {
        "message": "Test endpoint working",
        "data": {"test": True},
    }


# IAM: 협력사 회원가입/내부 OAuth (게이트웨이 → /api/iam/...)
# 라우터 하나의 ImportError가 다른 라우터 등록까지 막지 않도록 분리한다.
try:
    from aifixr.apps.iam.v1.routers import signup_router

    app.include_router(signup_router, prefix="/api/iam")
except ImportError:
    pass

try:
    from aifixr.apps.iam.v1.routers import supplier_profile_router

    app.include_router(supplier_profile_router, prefix="/api/iam")
except ImportError:
    pass

try:
    from aifixr.apps.iam.v1.routers import opr_profile_router

    app.include_router(opr_profile_router, prefix="/api/iam")
except ImportError:
    pass

try:
    from aifixr.apps.iam.v1.routers import signup_review_router

    app.include_router(signup_review_router, prefix="/api/iam")
except ImportError:
    pass

try:
    from aifixr.apps.iam.v1.routers import internal_oauth_router

    app.include_router(internal_oauth_router, prefix="/api/iam")
except ImportError:
    pass

try:
    from aifixr.apps.iam.v1.routers.business_verification import router as business_verification_router

    app.include_router(business_verification_router, prefix="/api/iam", tags=["business"])
except ImportError:
    pass


# supply_chain: 프로젝트/공급망 관리 (게이트웨이 → /api/supply-chain/...)
try:
    from aifixr.apps.supply_chain.v1.routers import project_supply_chain_router, supplier_project_router

    app.include_router(project_supply_chain_router, prefix="/api/supply-chain")
    app.include_router(supplier_project_router, prefix="/api/supply-chain")
except ImportError:
    pass

# data_mgmt: 원청/협력사 데이터 관리 (게이트웨이 → /api/data-mgmt/...)
try:
    from aifixr.apps.data_mgmt.v1.routers import data_mgmt_router

    app.include_router(data_mgmt_router, prefix="/api/data-mgmt")
except ImportError:
    pass

# invitation: 초대·공개 수락 (게이트웨이 → /api/invitation/...)
try:
    from aifixr.apps.invitation.v1.routers import invitation_router

    app.include_router(invitation_router, prefix="/api/invitation")
except ImportError:
    pass

# data_contract: 데이터컨트랙트 개정 (게이트웨이 → /api/data-contract/...)
try:
    from aifixr.apps.data_contract.v1.routers import data_contract_router

    app.include_router(data_contract_router, prefix="/api/data-contract")
except ImportError:
    pass

# notification: 인앱 알림·배송 설정·수정요청 (게이트웨이 → /api/notification/...)
# 라우터 내부에 이미 prefix="/notification" 가 있으므로 앱에는 /api 만 붙인다.
try:
    from aifixr.apps.notification.v1.routers import notification_router

    app.include_router(notification_router, prefix="/api")
except ImportError:
    pass

# pcf: PCF 산정·전송 (게이트웨이 → /api/pcf/...)
# 라우터 내부에 이미 prefix="/pcf" 가 있으므로 앱에는 /api 만 붙인다. (/api/pcf 가 아님 — 중복 방지)
try:
    from aifixr.apps.pcf.v1.routers import pcf_router

    app.include_router(pcf_router, prefix="/api")
except ImportError:
    pass

# anomaly: 이상치 탐지 (게이트웨이 → /api/anomaly/v1/...)
# 라우터 내부에 이미 prefix="/anomaly/v1" 가 있으므로 앱에는 /api 만 붙인다.
try:
    from aifixr.apps.anomaly.v1.routers import anomaly_router

    app.include_router(anomaly_router, prefix="/api")
except ImportError:
    pass
