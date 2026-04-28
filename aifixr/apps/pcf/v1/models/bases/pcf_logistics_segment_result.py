"""
DM 운송 행(sup_transport_infos)에 대한 구간 배출 스냅샷.
Climatiq Freight 등 외부 API 결과; UNIQUE(leg, 연월)로 재산정 시 UPSERT.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_calculation_run import PcfCalculationRun


class PcfLogisticsSegmentResult(Base, TimestampMixin):
    __tablename__ = "pcf_logistics_segment_results"
    __table_args__ = (
        CheckConstraint(
            "(sup_transport_info_id IS NOT NULL AND opr_transport_info_id IS NULL) OR "
            "(sup_transport_info_id IS NULL AND opr_transport_info_id IS NOT NULL)",
            name="ck_pcf_log_seg_leg_one_of",
        ),
        {"comment": "SUP/OPR 운송 leg·연월 단위 배출 스냅샷(부분 유니크 인덱스는 마이그레이션)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    sup_transport_info_id: Mapped[int | None] = mapped_column(
        ForeignKey("sup_transport_infos.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    opr_transport_info_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_transport_infos.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    pcf_calculation_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_calculation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    co2e_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="구간 CO2e (kg, Climatiq co2e_unit과 일치)",
    )
    distance_km: Mapped[Optional[float]] = mapped_column(Numeric(24, 8), nullable=True)
    cargo_tonnes: Mapped[Optional[float]] = mapped_column(Numeric(24, 8), nullable=True)
    co2e_calculation_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_source: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="예: climatiq_freight_v3_intermodal",
    )
    external_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_response_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    calculation_run: Mapped["PcfCalculationRun | None"] = relationship(
        "PcfCalculationRun",
        back_populates="logistics_segment_results",
    )
