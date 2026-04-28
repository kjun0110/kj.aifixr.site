"""
초대에 첨부된 데이터계약서·안내 파일 등.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .inv_invitation import InvInvitation


class InvInvitationAttachment(Base, TimestampMixin):
    """초대별 첨부(스토리지 키)."""

    __tablename__ = "inv_invitation_attachments"
    __table_args__ = {"comment": "초대 첨부 파일 메타"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invitation_id: Mapped[int] = mapped_column(
        ForeignKey("inv_invitations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    storage_object_key: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="S3 등 객체 키",
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    byte_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    invitation: Mapped["InvInvitation"] = relationship(
        "InvInvitation",
        back_populates="attachments",
    )
