"""사용자별 Slack/이메일 알림 설정 (users.id PK)."""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class NtDeliverySetting(Base, TimestampMixin):
    __tablename__ = "nt_delivery_settings"
    __table_args__ = {"comment": "알림 외부 채널 설정 (유저당 1행)"}

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    slack_webhook_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notification_email: Mapped[str | None] = mapped_column(String(256), nullable=True)
