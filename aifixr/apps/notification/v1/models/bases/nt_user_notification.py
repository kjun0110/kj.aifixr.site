"""
수신자(사용자)별 인앱 알림 1건.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class NtUserNotification(Base, TimestampMixin):
    __tablename__ = "nt_user_notifications"
    __table_args__ = {"comment": "사용자별 인앱 알림"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    recipient_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="수신자 users.id",
    )
    notification_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="NotificationType",
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)

    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    invitation_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="관련 inv_invitations.id",
    )
    signup_request_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="관련 sup_signup_requests.id",
    )
    sup_data_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("sup_data_submissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="월별 최초 전송 등 연계 제출 건",
    )

    reference_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="연관 엔티티 타입(예: modification_request)",
    )
    reference_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="연관 엔티티 ID 문자열",
    )
