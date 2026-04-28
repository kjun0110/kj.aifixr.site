"""
초대 API — 게이트웨이 → /api/invitation/...
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_contract.v1.models.transfers import ContractRevisionCurrentResponse
from aifixr.apps.data_contract.v1.spokes.services import DataContractDomainService
from aifixr.apps.iam.v1.hub.repositories.signup_request_repository import SignupRequestRepository
from aifixr.apps.iam.v1.models.enums import IamOprDepartment, IamUserType
from aifixr.apps.invitation.v1.routers.invitation_deps import get_invitation_actor
from aifixr.apps.invitation.v1.routers.invitation_guards import (
    require_invitation_attachment_revision_preview,
    require_invitation_history_or_events_read,
    require_opr_purchase_for_send,
    require_supplier_actor,
)
from aifixr.apps.invitation.v1.hub.orchestrators import InvitationOrchestrator
from aifixr.apps.invitation.v1.hub.repositories import InvitationAppRepository
from aifixr.apps.invitation.v1.models.transfers import (
    InvitationActorContext,
    InvitationCreatedItem,
    InvitationEventItem,
    InvitationHistoryItem,
    OprInviteCreateRequest,
    PublicAgreementAcceptRequest,
    PublicAgreementAcceptResponse,
    PublicInvitePreviewResponse,
    SupInviteCreateRequest,
)
from aifixr.apps.invitation.v1.spokes.services.invitation_domain_service import CLAIM_COOKIE_NAME
from aifixr.core.database import get_db

router = APIRouter(tags=["invitation"])


class InvitationRevokedResponse(BaseModel):
    id: int
    status: str


@router.post(
    "/opr/invitations",
    response_model=InvitationCreatedItem,
    status_code=status.HTTP_201_CREATED,
    summary="원청(구매) — 1차 노드 대상 초대 발송",
)
async def opr_send_invitation(
    body: OprInviteCreateRequest,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> InvitationCreatedItem:
    import time
    start = time.time()
    print(f"[TIMING] 초대 API 시작")
    
    require_opr_purchase_for_send(actor)
    inv = await InvitationOrchestrator(db).send_opr_invitation(body, actor)
    
    elapsed = time.time() - start
    print(f"[TIMING] 초대 API 완료: {elapsed:.3f}초")
    
    return InvitationCreatedItem.model_validate(inv)


@router.post(
    "/sup/invitations",
    response_model=InvitationCreatedItem,
    status_code=status.HTTP_201_CREATED,
    summary="협력사 — 내 노드 직하위 초대 발송",
)
async def sup_send_invitation(
    body: SupInviteCreateRequest,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> InvitationCreatedItem:
    require_supplier_actor(actor)
    inv = await InvitationOrchestrator(db).send_sup_invitation(body, actor)
    return InvitationCreatedItem.model_validate(inv)


@router.get(
    "/invitations/attachment-data-contract-revision",
    response_model=ContractRevisionCurrentResponse,
    summary="초대 메일 실제 첨부 DATA CONTRACT 개정 (is_current·active, 협력사·구매)",
)
async def get_invitation_attachment_data_contract_revision(
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> ContractRevisionCurrentResponse:
    require_invitation_attachment_revision_preview(actor)
    dto = await DataContractDomainService(db).get_current_for_opr_invite_response()
    if dto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="현재 초대에 첨부할 활성 데이터컨트랙트가 없습니다.",
        )
    return dto


@router.get(
    "/invitations/history",
    response_model=list[InvitationHistoryItem],
    summary="발송 이력 (구매: 본인 발송만 / ESG: project_id 필수로 프로젝트 단위 / 협력사: 본인 발송만)",
)
async def list_invitation_history(
    project_id: int | None = Query(None, ge=1),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> list[InvitationHistoryItem]:
    require_invitation_history_or_events_read(actor)
    repo = InvitationAppRepository(db)
    if actor.user_type == IamUserType.OPR.value:
        if actor.opr_department == IamOprDepartment.ESG.value:
            if project_id is None:
                raise HTTPException(
                    status_code=400,
                    detail="ESG 조회 시 project_id 쿼리가 필요합니다.",
                )
            rows = await repo.list_history_for_project(project_id, limit=limit, offset=offset)
        else:
            rows = await repo.list_history_for_inviter(actor.user_id, limit=limit, offset=offset)
    else:
        rows = await repo.list_history_for_inviter(actor.user_id, limit=limit, offset=offset)
    inv_ids = [r.id for r in rows]
    pending_by_inv = await SignupRequestRepository(db).map_pending_signup_id_by_invitation_ids(inv_ids)
    out: list[InvitationHistoryItem] = []
    for r in rows:
        pend = pending_by_inv.get(r.id)
        base = InvitationHistoryItem.model_validate(r)
        out.append(
            base.model_copy(
                update={
                    "pending_signup_request_id": pend,
                },
            ),
        )
    return out


def _can_view_invitation_events(
    actor: InvitationActorContext,
    inv_project_id: int,
    inviter_user_id: int,
    project_id: int | None,
) -> bool:
    if actor.user_type == IamUserType.SUP.value:
        return inviter_user_id == actor.user_id
    if actor.opr_department == IamOprDepartment.PURCHASE.value:
        return inviter_user_id == actor.user_id
    if actor.opr_department == IamOprDepartment.ESG.value:
        return project_id is not None and inv_project_id == project_id
    return False


@router.get(
    "/invitations/{invitation_id}/events",
    response_model=list[InvitationEventItem],
    summary="초대별 이벤트 타임라인",
)
async def list_invitation_events(
    invitation_id: int,
    project_id: int | None = Query(None, ge=1, description="ESG 조회 시 필수"),
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> list[InvitationEventItem]:
    require_invitation_history_or_events_read(actor)
    repo = InvitationAppRepository(db)
    inv = await repo.get_by_id(invitation_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="초대를 찾을 수 없습니다.")
    if not _can_view_invitation_events(actor, inv.project_id, inv.inviter_user_id, project_id):
        raise HTTPException(status_code=403, detail="이 초대 이벤트를 조회할 권한이 없습니다.")
    events = await repo.list_events(invitation_id)
    return [InvitationEventItem.model_validate(e) for e in events]


@router.get(
    "/public/accept",
    response_model=None,
    summary="공개: 초대 링크 열기 → 계약 화면용 메타 (쿠키 Set-Cookie)",
)
async def public_accept_preview(
    request: Request,
    token: str = Query(..., min_length=8, max_length=64),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    claim_cookie = request.cookies.get(CLAIM_COOKIE_NAME)
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    preview, cookie_kw = await InvitationOrchestrator(db).preview_public(
        token,
        claim_cookie=claim_cookie,
        client_ip=ip,
        user_agent=ua,
    )
    body = PublicInvitePreviewResponse.model_validate(preview).model_dump(mode="json")
    resp = JSONResponse(content=body)
    if cookie_kw:
        resp.set_cookie(**cookie_kw)
    return resp


@router.post(
    "/public/accept-agreement",
    response_model=PublicAgreementAcceptResponse,
    summary="공개: 데이터컨트랙트 동의 (멱등)",
)
async def public_accept_agreement(
    request: Request,
    body: PublicAgreementAcceptRequest,
    db: AsyncSession = Depends(get_db),
) -> PublicAgreementAcceptResponse:
    claim_cookie = request.cookies.get(CLAIM_COOKIE_NAME)
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    _, out = await InvitationOrchestrator(db).accept_agreement_public(
        body.public_token,
        claim_cookie=claim_cookie,
        client_ip=ip,
        user_agent=ua,
    )
    return out


@router.post(
    "/invitations/{invitation_id}/revoke",
    response_model=InvitationRevokedResponse,
    summary="발송 취소: 초대 링크(토큰) 무효화 (발송자 본인, SENT·IN_PROGRESS 만)",
)
async def revoke_invitation(
    invitation_id: int,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> InvitationRevokedResponse:
    require_invitation_history_or_events_read(actor)
    inv = await InvitationOrchestrator(db).revoke_invitation(invitation_id, actor)
    return InvitationRevokedResponse(id=inv.id, status=inv.status)


@router.get(
    "/public/health",
    summary="공개 라우터 헬스(프록시 확인용)",
)
async def public_invitation_health() -> dict[str, str]:
    return {"module": "invitation", "status": "ok"}
