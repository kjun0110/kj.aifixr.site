"""IAM API 라우터. 게이트웨이 거쳐 프론트 요청 수신."""
from aifixr.apps.iam.v1.routers.internal_oauth import router as internal_oauth_router
from aifixr.apps.iam.v1.routers.signup import router as signup_router
from aifixr.apps.iam.v1.routers.signup_review import router as signup_review_router
from aifixr.apps.iam.v1.routers.opr_profile import router as opr_profile_router
from aifixr.apps.iam.v1.routers.supplier_profile import router as supplier_profile_router

__all__ = [
    "signup_router",
    "signup_review_router",
    "internal_oauth_router",
    "supplier_profile_router",
    "opr_profile_router",
]
