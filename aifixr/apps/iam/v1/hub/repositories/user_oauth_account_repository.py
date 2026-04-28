"""iam_user_oauth_accounts CRUD."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.bases.user_oauth_account import IamUserOAuthAccount


class UserOAuthAccountRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_user_and_provider(self, user_id: int, provider: str) -> IamUserOAuthAccount | None:
        q = (
            select(IamUserOAuthAccount)
            .where(
                IamUserOAuthAccount.user_id == user_id,
                IamUserOAuthAccount.provider == provider,
            )
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def upsert_google(
        self,
        *,
        user_id: int,
        provider_user_id: str,
        provider_email: str | None,
        scope: str | None,
        access_token_encrypted: str | None,
        refresh_token_encrypted: str | None,
        token_expires_at: datetime | None,
    ) -> IamUserOAuthAccount:
        now = datetime.now(timezone.utc)
        row = await self.get_by_user_and_provider(user_id, "google")
        if row is None:
            row = IamUserOAuthAccount(
                user_id=user_id,
                provider="google",
                provider_user_id=provider_user_id,
                provider_email=provider_email,
                scope=scope,
                access_token_encrypted=access_token_encrypted,
                refresh_token_encrypted=refresh_token_encrypted,
                token_expires_at=token_expires_at,
                is_active=True,
                last_used_at=now,
            )
            self._db.add(row)
        else:
            row.provider_user_id = provider_user_id
            row.provider_email = provider_email
            row.scope = scope
            row.access_token_encrypted = access_token_encrypted
            if refresh_token_encrypted is not None:
                row.refresh_token_encrypted = refresh_token_encrypted
            row.token_expires_at = token_expires_at
            row.is_active = True
            row.last_used_at = now
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def create_or_update_oauth_account(
        self,
        *,
        user_id: int,
        provider: str,
        provider_user_id: str,
        provider_email: str | None,
        scope: str | None,
        refresh_token_encrypted: str,
    ) -> IamUserOAuthAccount:
        """OAuth 계정 생성 또는 업데이트 (회원가입 승인 시 사용)."""
        now = datetime.now(timezone.utc)
        row = await self.get_by_user_and_provider(user_id, provider)
        if row is None:
            row = IamUserOAuthAccount(
                user_id=user_id,
                provider=provider,
                provider_user_id=provider_user_id,
                provider_email=provider_email,
                scope=scope,
                refresh_token_encrypted=refresh_token_encrypted,
                is_active=True,
                last_used_at=now,
            )
            self._db.add(row)
        else:
            row.provider_user_id = provider_user_id
            row.provider_email = provider_email
            row.scope = scope
            row.refresh_token_encrypted = refresh_token_encrypted
            row.is_active = True
            row.last_used_at = now
        await self._db.flush()
        await self._db.refresh(row)
        return row
