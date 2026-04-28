"""
데이터 요청 대상의 회신(제출/부분산정 결과 연결).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class DmDataRequestResponse(Base, TimestampMixin):
    __tablename__ = "dm_data_request_responses"
    __table_args__ = {"comment": "요청 대상의 회신(부분산정 전송) 이력"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    data_request_target_id: Mapped[int] = mapped_column(
        ForeignKey("dm_data_request_targets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sup_data_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("sup_data_submissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    pcf_calculation_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_calculation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    pcf_product_result_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_product_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    response_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_to_requester_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
