"""
정책기반(에이전트) 실행 상태 — DB 테이블(anomaly_policy_state).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.anomaly.v1.models.enums import PolicyState
from aifixr.core.database import Base, TimestampMixin


class AnomalyPolicyState(Base, TimestampMixin):
    __tablename__ = "anomaly_policy_state"
    __table_args__ = (
        UniqueConstraint("anomaly_id", name="uq_anomaly_policy_state_anomaly_id"),
        {"comment": "정책기반(에이전트) 상태 관리"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    anomaly_id: Mapped[int] = mapped_column(
        ForeignKey("anomaly_electricity_monthly.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    state: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=PolicyState.QUEUED.value,
        index=True,
        comment="queued | running | completed | failed",
    )
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
