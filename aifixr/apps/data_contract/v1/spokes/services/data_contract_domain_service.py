"""
데이터컨트랙트 도메인: 목록·현재 개정·문서 URL·초대 연동용 현재 개정 ID.
"""
from __future__ import annotations

from fastapi import HTTPException

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_contract.v1.hub.repositories import ContractRevisionRepository
from aifixr.apps.data_contract.v1.models.bases import DcContractRevision
from aifixr.apps.data_contract.v1.models.transfers.revision_dto import (
    ContractRevisionCurrentResponse,
    ContractRevisionListItem,
    RevisionStatusCountsResponse,
)
from aifixr.apps.data_contract.v1.spokes.services.storage import build_document_url


class DataContractDomainService:
    def __init__(self, db: AsyncSession) -> None:
        self._repo = ContractRevisionRepository(db)

    def _with_urls(self, rev: DcContractRevision) -> tuple[str | None, str | None]:
        url = build_document_url(rev.document_storage_key)
        return url, url

    async def require_current_revision_id_for_opr_invite(self) -> int:
        """원청 구매 초대: is_current + status=active 인 개정 필수."""
        rev = await self._repo.get_current_for_opr_invite()
        if rev is None:
            raise HTTPException(
                status_code=400,
                detail="현재 적용 중인 데이터컨트랙트가 없습니다. 법무/관리자에서 active 개정을 등록하세요.",
            )
        return rev.id

    async def get_current_response(self) -> ContractRevisionCurrentResponse | None:
        rev = await self._repo.get_current()
        if rev is None:
            return None
        prev, down = self._with_urls(rev)
        return ContractRevisionCurrentResponse(
            id=rev.id,
            version_code=rev.version_code,
            title=rev.title,
            summary=rev.summary,
            effective_from=rev.effective_from,
            status=rev.status,
            is_current=rev.is_current,
            approver_label=rev.approver_label,
            document_storage_key=rev.document_storage_key,
            document_preview_url=prev,
            document_download_url=down,
        )

    async def get_current_for_opr_invite_response(self) -> ContractRevisionCurrentResponse | None:
        """초대 메일 첨부와 동일: is_current 이고 status=active 인 개정만."""
        rev = await self._repo.get_current_for_opr_invite()
        if rev is None:
            return None
        prev, down = self._with_urls(rev)
        return ContractRevisionCurrentResponse(
            id=rev.id,
            version_code=rev.version_code,
            title=rev.title,
            summary=rev.summary,
            effective_from=rev.effective_from,
            status=rev.status,
            is_current=rev.is_current,
            approver_label=rev.approver_label,
            document_storage_key=rev.document_storage_key,
            document_preview_url=prev,
            document_download_url=down,
        )

    async def list_revision_items(
        self,
        *,
        limit: int,
        offset: int,
        status: str | None,
    ) -> list[ContractRevisionListItem]:
        rows = await self._repo.list_revisions(limit=limit, offset=offset, status=status)
        out: list[ContractRevisionListItem] = []
        for rev in rows:
            prev, down = self._with_urls(rev)
            out.append(
                ContractRevisionListItem(
                    id=rev.id,
                    version_code=rev.version_code,
                    title=rev.title,
                    summary=rev.summary,
                    effective_from=rev.effective_from,
                    effective_until=rev.effective_until,
                    retired_at=rev.retired_at,
                    status=rev.status,
                    is_current=rev.is_current,
                    approver_label=rev.approver_label,
                    document_storage_key=rev.document_storage_key,
                    document_preview_url=prev,
                    document_download_url=down,
                )
            )
        return out

    async def get_revision_item(self, revision_id: int) -> ContractRevisionListItem | None:
        rev = await self._repo.get_by_id(revision_id)
        if rev is None:
            return None
        prev, down = self._with_urls(rev)
        return ContractRevisionListItem(
            id=rev.id,
            version_code=rev.version_code,
            title=rev.title,
            summary=rev.summary,
            effective_from=rev.effective_from,
            effective_until=rev.effective_until,
            retired_at=rev.retired_at,
            status=rev.status,
            is_current=rev.is_current,
            approver_label=rev.approver_label,
            document_storage_key=rev.document_storage_key,
            document_preview_url=prev,
            document_download_url=down,
        )

    async def status_counts(self) -> RevisionStatusCountsResponse:
        raw = await self._repo.count_by_status()
        return RevisionStatusCountsResponse(
            draft=raw.get("draft", 0),
            review=raw.get("review", 0),
            approved=raw.get("approved", 0),
            active=raw.get("active", 0),
            retired=raw.get("retired", 0),
        )
