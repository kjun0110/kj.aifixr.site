"""데이터컨트랙트 API DTO."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ContractRevisionListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version_code: str
    title: str
    summary: str | None
    effective_from: datetime
    effective_until: datetime | None
    retired_at: datetime | None
    status: str
    is_current: bool
    approver_label: str | None
    document_storage_key: str
    document_preview_url: str | None = None
    document_download_url: str | None = None


class ContractRevisionCurrentResponse(BaseModel):
    """현재 적용 중 1건 + 초대 탭 미리보기용."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    version_code: str
    title: str
    summary: str | None
    effective_from: datetime
    status: str
    is_current: bool
    approver_label: str | None
    document_storage_key: str
    document_preview_url: str | None = None
    document_download_url: str | None = None
    used_for_invitation_attachment: bool = Field(
        default=True,
        description="원청 구매 초대 시 항상 이 개정이 첨부됨",
    )


class RevisionStatusCountsResponse(BaseModel):
    """대시보드 카운터용."""

    draft: int = 0
    review: int = 0
    approved: int = 0
    active: int = 0
    retired: int = 0
