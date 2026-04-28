"""가입 신청 승인/반려 (X-Actor-User-Id = 초대 보낸 담당자)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.spokes.services.signup_review_service import SignupReviewService
from aifixr.apps.invitation.v1.models.transfers import InvitationActorContext
from aifixr.apps.invitation.v1.routers.invitation_deps import get_invitation_actor
from aifixr.core.database import get_db

router = APIRouter(tags=["iam-signup-review"])


class SignupRejectBody(BaseModel):
    reason: str | None = Field(None, max_length=4000)


@router.post(
    "/signup-requests/{signup_request_id}/approve",
    summary="가입 승인",
    responses={
        409: {
            "description": "같은 공급망 슬롯에 더 먼저 대기 중인 신청이 있음(제출 순서대로 승인)",
        },
    },
)
async def approve_signup_request(
    signup_request_id: int,
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    import time
    start = time.time()
    print(f"[TIMING] 승인 API 시작 (signup_request_id={signup_request_id})")
    
    svc = SignupReviewService(db)
    result = await svc.approve(signup_request_id, reviewer_user_id=actor.user_id)
    
    elapsed = time.time() - start
    print(f"[TIMING] 승인 API 완료: {elapsed:.3f}초")
    return result


@router.post("/signup-requests/{signup_request_id}/reject")
async def reject_signup_request(
    signup_request_id: int,
    body: SignupRejectBody = SignupRejectBody(),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    svc = SignupReviewService(db)
    return await svc.reject(signup_request_id, reviewer_user_id=actor.user_id, reason=body.reason)
