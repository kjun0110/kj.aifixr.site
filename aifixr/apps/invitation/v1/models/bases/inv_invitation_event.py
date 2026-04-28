"""
초대 상태 변경·발송·링크 오픈 등 append-only 감사.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .inv_invitation import InvInvitation


class InvInvitationEvent(Base, TimestampMixin):
    """초대 이벤트 로그."""

    __tablename__ = "inv_invitation_events"
    __table_args__ = {"comment": "초대 감사 로그"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invitation_id: Mapped[int] = mapped_column(
        ForeignKey("inv_invitations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="InvitationEventType",
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="행위자 users.id",
    )
    message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="사유·메타 요약(JSON 문자열도 가능)",
    )

    invitation: Mapped["InvInvitation"] = relationship(
        "InvInvitation",
        back_populates="events",
    )
