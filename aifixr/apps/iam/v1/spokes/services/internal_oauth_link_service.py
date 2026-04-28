"""내부 API: Google OAuth 토큰 저장 (암호화 선택)."""
from __future__ import annotations

import logging
import os

from cryptography.fernet import Fernet
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.hub.repositories.user_oauth_account_repository import UserOAuthAccountRepository
from aifixr.apps.iam.v1.models.bases import IamUser
from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.iam.v1.models.transfers.internal_oauth import (
    InternalGoogleOAuthLinkRequest,
    InternalGoogleOAuthLinkResponse,
)

logger = logging.getLogger(__name__)


def _fernet() -> Fernet | None:
    raw = (os.getenv("OAUTH_TOKEN_FERNET_KEY") or "").strip()
    if not raw:
        return None
    try:
        return Fernet(raw.encode("ascii"))
    except Exception:
        logger.exception("OAUTH_TOKEN_FERNET_KEY 가 유효한 Fernet 키가 아닙니다.")
        return None


def _maybe_encrypt(plain: str | None) -> str | None:
    if plain is None:
        return None
    f = _fernet()
    if f is None:
        if os.getenv("OAUTH_TOKEN_PLAINTEXT_FALLBACK", "").lower() in ("1", "true", "yes"):
            logger.warning("OAUTH_TOKEN_PLAINTEXT_FALLBACK 활성: 토큰이 평문으로 저장됩니다. 개발 전용.")
            return plain
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OAUTH_TOKEN_FERNET_KEY 가 설정되지 않았습니다.",
        )
    return f.encrypt(plain.encode("utf-8")).decode("ascii")


class InternalOAuthLinkService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = UserOAuthAccountRepository(db)

    async def link_google_for_opr_user(self, body: InternalGoogleOAuthLinkRequest) -> InternalGoogleOAuthLinkResponse:
        """
        연동된 Google 계정으로 Gmail API 발송 시 `From` 이 됩니다.
        로그인 ID(이메일/아이디)와 Google 이메일이 달라도 허용합니다.
        """
        user = await self._db.get(IamUser, body.user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="사용자를 찾을 수 없습니다.")
        if user.user_type not in (IamUserType.OPR.value, IamUserType.SUP.value):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="원청(opr) 또는 협력사(sup) 사용자만 Google 연동을 저장할 수 있습니다.",
            )

        access_enc = _maybe_encrypt(body.access_token)
        refresh_enc = _maybe_encrypt(body.refresh_token) if body.refresh_token else None

        await self._repo.upsert_google(
            user_id=body.user_id,
            provider_user_id=body.provider_user_id,
            provider_email=body.provider_email,
            scope=body.scope,
            access_token_encrypted=access_enc,
            refresh_token_encrypted=refresh_enc,
            token_expires_at=body.token_expires_at,
        )
        return InternalGoogleOAuthLinkResponse(user_id=body.user_id)
