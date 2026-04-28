"""
PCF 산정 배치 실행 로그.
동일 제품·연월에 대해 재실행 시 이력 구분.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.pcf.v1.models.enums import PcfCalcRunKind, PcfCalcRunStatus
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_logistics_segment_result import PcfLogisticsSegmentResult
    from .pcf_product_result import PcfProductResult


class PcfCalculationRun(Base, TimestampMixin):
    """산정 실행 1회 단위."""

    __tablename__ = "pcf_calculation_runs"
    __table_args__ = {"comment": "PCF 산정 배치 실행"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="제품 변형(BOM 단위). 원청 ESG 산정 시 설정 권장",
    )
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    run_kind: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PcfCalcRunKind.NODE_ROLLUP.value,
        index=True,
        comment="PcfCalcRunKind: node_rollup | batch",
    )
    subject_supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="NODE_ROLLUP일 때 산정 주체 노드. 원청-only·BATCH 등은 NULL 가능",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PcfCalcRunStatus.PENDING.value,
        index=True,
        comment="PcfCalcRunStatus",
    )
    triggered_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="실행 요청 사용자",
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    product_results: Mapped[list["PcfProductResult"]] = relationship(
        "PcfProductResult",
        back_populates="calculation_run",
    )
    logistics_segment_results: Mapped[list["PcfLogisticsSegmentResult"]] = relationship(
        "PcfLogisticsSegmentResult",
        back_populates="calculation_run",
    )
