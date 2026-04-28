"""
데이터컨트랙트 API — 게이트웨이 → /api/data-contract/...
원청(Opr)만 조회 가능. 협력사 미리보기는 초대 공개 API(invitation) 경로 사용.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_contract.v1.models.bases import DcContractRevision
from aifixr.apps.data_contract.v1.models.transfers import (
    ContractRevisionCurrentResponse,
    ContractRevisionListItem,
    RevisionStatusCountsResponse,
)
from aifixr.apps.data_contract.v1.routers.data_contract_guards import require_opr_for_data_contract
from aifixr.apps.data_contract.v1.spokes.services import DataContractDomainService
from aifixr.apps.data_contract.v1.spokes.services.storage import build_document_url
from aifixr.apps.invitation.v1.models.transfers import InvitationActorContext
from aifixr.apps.invitation.v1.routers.invitation_deps import get_invitation_actor
from aifixr.core.database import get_db

router = APIRouter(tags=["data-contract"])


@router.get(
    "/revisions/current",
    response_model=ContractRevisionCurrentResponse,
    summary="현재 적용 중인 동의서 (초대 탭 미리보기·대시보드)",
)
async def get_current_revision(
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> ContractRevisionCurrentResponse:
    require_opr_for_data_contract(actor)
    dto = await DataContractDomainService(db).get_current_response()
    if dto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="현재 적용 중인 데이터컨트랙트가 없습니다.",
        )
    return dto


@router.get(
    "/revisions/status-counts",
    response_model=RevisionStatusCountsResponse,
    summary="상태별 개수 (대시보드 카드)",
)
async def get_status_counts(
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> RevisionStatusCountsResponse:
    require_opr_for_data_contract(actor)
    return await DataContractDomainService(db).status_counts()


@router.get(
    "/revisions",
    response_model=list[ContractRevisionListItem],
    summary="버전 목록",
)
async def list_revisions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status_filter: str | None = Query(None, alias="status", description="draft|review|approved|active|retired"),
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> list[ContractRevisionListItem]:
    require_opr_for_data_contract(actor)
    return await DataContractDomainService(db).list_revision_items(
        limit=limit,
        offset=offset,
        status=status_filter,
    )


@router.get(
    "/revisions/{revision_id}",
    response_model=ContractRevisionListItem,
    summary="버전 상세",
)
async def get_revision(
    revision_id: int,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> ContractRevisionListItem:
    require_opr_for_data_contract(actor)
    item = await DataContractDomainService(db).get_revision_item(revision_id)
    if item is None:
        raise HTTPException(status_code=404, detail="개정을 찾을 수 없습니다.")
    return item


@router.get(
    "/revisions/{revision_id}/document",
    summary="PDF/문서 열기 (공개 URL로 리다이렉트)",
    response_class=RedirectResponse,
)
async def redirect_revision_document(
    revision_id: int,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> RedirectResponse:
    require_opr_for_data_contract(actor)
    svc = DataContractDomainService(db)
    item = await svc.get_revision_item(revision_id)
    if item is None:
        raise HTTPException(status_code=404, detail="개정을 찾을 수 없습니다.")
    url = build_document_url(item.document_storage_key)
    if not url:
        raise HTTPException(
            status_code=503,
            detail="문서 URL을 만들 수 없습니다. DATA_CONTRACT_PUBLIC_BASE_URL 을 설정하세요.",
        )
    return RedirectResponse(url=url, status_code=302)


@router.get(
    "/revisions/{revision_id}/preview",
    summary="PDF 미리보기 (브라우저 내장 뷰어)",
    response_class=Response,
)
async def preview_pdf(
    revision_id: int,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> Response:
    """
    데이터 컨트랙트 PDF 미리보기
    
    - 브라우저 내장 PDF 뷰어로 열림
    - 다운로드 없이 바로 확인 가능
    - 협력사: 초대 링크에서 사용
    - 원청사: 초대 탭에서 사용
    """
    require_opr_for_data_contract(actor)
    result = await db.execute(
        select(DcContractRevision).where(DcContractRevision.id == revision_id)
    )
    revision = result.scalar_one_or_none()
    
    if not revision:
        raise HTTPException(status_code=404, detail="개정을 찾을 수 없습니다.")
    
    if not revision.document_content:
        raise HTTPException(
            status_code=404,
            detail="PDF 파일이 없습니다. 관리자에게 문의하세요.",
        )
    
    return Response(
        content=revision.document_content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{revision.document_storage_key}"'
        },
    )


@router.get(
    "/revisions/{revision_id}/download",
    summary="PDF 다운로드",
    response_class=Response,
)
async def download_pdf(
    revision_id: int,
    db: AsyncSession = Depends(get_db),
    actor: InvitationActorContext = Depends(get_invitation_actor),
) -> Response:
    """
    데이터 컨트랙트 PDF 다운로드
    
    - 파일로 다운로드
    - 협력사: 초대 링크에서 다운로드 버튼 클릭 시
    - 원청사: 초대 탭에서 다운로드 버튼 클릭 시
    """
    require_opr_for_data_contract(actor)
    result = await db.execute(
        select(DcContractRevision).where(DcContractRevision.id == revision_id)
    )
    revision = result.scalar_one_or_none()
    
    if not revision:
        raise HTTPException(status_code=404, detail="개정을 찾을 수 없습니다.")
    
    if not revision.document_content:
        raise HTTPException(
            status_code=404,
            detail="PDF 파일이 없습니다. 관리자에게 문의하세요.",
        )
    
    return Response(
        content=revision.document_content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{revision.document_storage_key}"'
        },
    )


@router.get(
    "/health",
    summary="헬스",
)
async def data_contract_health() -> dict[str, str]:
    return {"module": "data_contract", "status": "ok"}
