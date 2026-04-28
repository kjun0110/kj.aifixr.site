"""
협력사 제출 상태 변경 이력. 전송·수정요청·재전송·승인 등마다 1행 추가(append-only).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .sup_data_submission import SupDataSubmission


class SupSubmissionStatusLog(Base, TimestampMixin):
    """제출 상태 전이 로그."""

    __tablename__ = "sup_submission_status_logs"
    __table_args__ = {"comment": "협력사 제출 상태 변경 로그"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sup_data_submission_id: Mapped[int] = mapped_column(
        ForeignKey("sup_data_submissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="제출 단위 ID",
    )

    from_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="이전 상태 (최초 생성 시 null)",
    )
    to_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="변경 후 상태",
    )
    actor_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="행위자: sup | upper_tier",
    )
    actor_user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="행위자 사용자 ID (게이트웨이/계정 연동 시)",
    )
    comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="수정요청 사유 등",
    )

    submission: Mapped["SupDataSubmission"] = relationship(
        "SupDataSubmission",
        back_populates="status_logs",
    )
