"""
게이트웨이 전용 내부 API.
Java 게이트웨이는 DB 엔티티 없이 이 엔드포인트만 호출해 OAuth 토큰을 저장한다.
"""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.transfers.internal_oauth import (
    InternalGoogleOAuthLinkRequest,
    InternalGoogleOAuthLinkResponse,
)
from aifixr.apps.iam.v1.spokes.services.internal_oauth_link_service import InternalOAuthLinkService
from aifixr.core.database import get_db

router = APIRouter(prefix="/internal/oauth", tags=["iam-internal-oauth"])


def require_internal_api_key(
    x_internal_api_key: str | None = Header(None, alias="X-Internal-Api-Key"),
) -> None:
    expected = (os.getenv("AIFIXR_INTERNAL_API_KEY") or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="내부 API 키가 서버에 설정되지 않았습니다.",
        )
    if not x_internal_api_key or x_internal_api_key.strip() != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="유효하지 않은 내부 API 키입니다.")


@router.post(
    "/google/link",
    response_model=InternalGoogleOAuthLinkResponse,
    summary="내부: Google OAuth 토큰 저장 (원청·협력사 사용자, Gmail 발송용)",
    dependencies=[Depends(require_internal_api_key)],
)
async def internal_google_oauth_link(
    body: InternalGoogleOAuthLinkRequest,
    db: AsyncSession = Depends(get_db),
) -> InternalGoogleOAuthLinkResponse:
    return await InternalOAuthLinkService(db).link_google_for_opr_user(body)
