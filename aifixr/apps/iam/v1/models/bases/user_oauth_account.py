"""
사용자 외부 OAuth 연동 계정.
현재는 Google(Gmail send) 연동을 위한 토큰/계정 메타를 저장한다.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class IamUserOAuthAccount(Base, TimestampMixin):
    __tablename__ = "iam_user_oauth_accounts"
    __table_args__ = (
        UniqueConstraint("provider", "provider_user_id", name="uq_iam_user_oauth_provider_uid"),
        UniqueConstraint("user_id", "provider", name="uq_iam_user_oauth_user_provider"),
        {"comment": "사용자별 OAuth 연동 계정/토큰 정보"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="oauth provider (예: google)",
    )
    provider_user_id: Mapped[str] = mapped_column(
        String(191),
        nullable=False,
        index=True,
        comment="provider subject/sub",
    )
    provider_email: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="provider 계정 이메일",
    )
    scope: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="동의된 scope 문자열",
    )
    access_token_encrypted: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="암호화된 access token",
    )
    refresh_token_encrypted: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="암호화된 refresh token",
    )
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="access token 만료 시각",
    )
    is_active: Mapped[bool] = mapped_column(
        nullable=False,
        default=True,
        comment="연동 활성 상태(철회/비활성 대응)",
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="마지막 사용 시각(감사/운영용)",
    )
