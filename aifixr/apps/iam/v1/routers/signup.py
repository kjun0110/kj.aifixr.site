"""
협력사 회원가입 라우터.
- GET  /signup/{invite_token}           → 초대 링크 컨텍스트. need_full_signup=False 는 회사명·담당자명·이메일 3개 일치 시만.
- POST /signup/{invite_token}/contract-consent → 데이터 컨트랙트 동의 (3개 일치 시 직상위 승인/반려 알림)
- POST /signup/{invite_token}/submit    → 회원가입 폼 제출
프론트는 게이트웨이 거쳐 요청. 링크 검증(IP·암호화)은 향후 초대 쪽에서 구현.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.hub.orchestrators import SignupOrchestrator
from aifixr.apps.iam.v1.models.transfers.signup import (
    DataContractConsentRequest,
    DataContractConsentResponse,
    GoogleSignupSubmitRequest,
    SignupContextResponse,
    SignupSubmitRequest,
    SignupSubmitResponse,
)
from aifixr.core.database import get_db

router = APIRouter(prefix="/signup", tags=["iam-signup"])


@router.get(
    "/{invite_token:path}",
    response_model=SignupContextResponse,
    summary="초대 링크 컨텍스트 조회",
    description="초대 토큰으로 진입 시, 회사명·담당자명·이메일 3개 일치 여부에 따른 need_full_signup 및 표시용 정보 반환.",
)
async def get_signup_context(
    invite_token: str,
    db: AsyncSession = Depends(get_db),
) -> SignupContextResponse:
    orchestrator = SignupOrchestrator(db)
    return await orchestrator.get_signup_context(invite_token)


@router.post(
    "/{invite_token:path}/contract-consent",
    response_model=DataContractConsentResponse,
    summary="데이터 컨트랙트 동의",
    description="동의하고 계속하기 시. 기존 회사면 알림만, 신규면 다음 단계 signup_form 반환.",
)
async def contract_consent(
    invite_token: str,
    body: DataContractConsentRequest,
    db: AsyncSession = Depends(get_db),
) -> DataContractConsentResponse:
    orchestrator = SignupOrchestrator(db)
    return await orchestrator.contract_consent(invite_token, body)


@router.post(
    "/{invite_token:path}/submit",
    response_model=SignupSubmitResponse,
    summary="회원가입 폼 제출",
    description="회사/담당자 정보 + 비밀번호 제출. 계정 즉시 생성·로그인 가능. 직상위에는 프로젝트 진입 승인 요청 알림.",
)
async def submit_signup(
    invite_token: str,
    body: SignupSubmitRequest,
    db: AsyncSession = Depends(get_db),
) -> SignupSubmitResponse:
    orchestrator = SignupOrchestrator(db)
    return await orchestrator.submit_signup(invite_token, body)


@router.post(
    "/{invite_token:path}/submit-google",
    response_model=SignupSubmitResponse,
    summary="Google OAuth 회원가입 폼 제출",
    description="Google OAuth로 회원가입. 회사/담당자 정보 제출. 계정 즉시 생성·로그인 가능. 직상위에는 프로젝트 진입 승인 요청 알림.",
)
async def submit_google_signup(
    invite_token: str,
    body: GoogleSignupSubmitRequest,
    db: AsyncSession = Depends(get_db),
) -> SignupSubmitResponse:
    orchestrator = SignupOrchestrator(db)
    return await orchestrator.submit_google_signup(invite_token, body)
