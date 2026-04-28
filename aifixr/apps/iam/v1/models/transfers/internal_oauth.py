"""게이트웨이 전용 내부 API — Google OAuth 연동 저장."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class InternalGoogleOAuthLinkRequest(BaseModel):
    user_id: int = Field(..., ge=1)
    provider_user_id: str = Field(..., min_length=1, max_length=191)
    provider_email: str | None = Field(None, max_length=256)
    scope: str | None = None
    access_token: str = Field(..., min_length=1)
    refresh_token: str | None = None
    token_expires_at: datetime | None = None


class InternalGoogleOAuthLinkResponse(BaseModel):
    ok: bool = True
    user_id: int
    provider: str = "google"
