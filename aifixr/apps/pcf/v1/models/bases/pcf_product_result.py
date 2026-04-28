"""
제품·연월·주체(원청/협력사+티어) 단위 PCF 산정 결과.
원청: owner_type=opr, supplier_id NULL, tier=0.
협력사: supplier_id + tier (+ supply_chain_node_id 로 트리 상 특정 노드 구분 가능).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType
from aifixr.apps.pcf.v1.models.enums import PcfRunStatus
from aifixr.apps.supply_chain.v1.models.enums import PartnerTier
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_calculation_run import PcfCalculationRun
    from .pcf_result_contribution import PcfResultContribution
    from .pcf_scope_emission import PcfScopeEmission


class PcfProductResult(Base, TimestampMixin):
    """제품당 PCF 결과 스냅샷."""

    __tablename__ = "pcf_product_results"
    __table_args__ = {"comment": "제품·주체·연월 PCF 산정 결과"}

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
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    owner_type: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        index=True,
        default=DataOwnerType.SUP.value,
        comment="opr=원청 집계행(supplier_id NULL, tier=0) | sup=협력사 노드",
    )
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="SUP일 때 협력사; OPR이면 NULL",
    )
    tier: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        default=PartnerTier.TIER_1.value,
        comment="PartnerTier: 0=원청, 1=1차…",
    )
    supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="SUP 노드별 PCF 구분 시 사용",
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 스냅샷(opr_product_variants)",
    )
    result_kind: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        index=True,
        comment="PcfResultKind: partial | final | rollup",
    )
    total_co2e_scope_sum_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="스코프 합계와 동일한 월간 총 CO2e (kg)",
    )
    reference_delivery_qty: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="산정 시 납품 수량 스냅샷",
    )
    reference_delivery_unit: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="산정 시 납품 단위 라벨",
    )
    unit_mass_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="1단위 실측 중량(kg) 스냅샷",
    )
    pcf_per_declared_unit_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="총배출/납품수량",
    )
    pcf_per_product_mass_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="총배출/(납품수량×단위중량)",
    )
    transport_co2e_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="운송 스코프 합 스냅샷",
    )

    total_co2e_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="월간 총 CO2e (kg); 스코프 합과 동일하게 맞추는 것을 권장",
    )
    functional_unit: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="기능단위 설명 (예: 1kg, 1개)",
    )
    methodology_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="산정 규칙/버전 식별자",
    )
    run_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PcfRunStatus.DRAFT.value,
        index=True,
        comment="PcfRunStatus",
    )
    result_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="동일 스코프 재산정 시 증가",
    )
    superseded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_product_results.id", ondelete="SET NULL"),
        nullable=True,
        comment="대체 결과 행 ID",
    )

    pcf_calculation_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_calculation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    calculation_run: Mapped["PcfCalculationRun | None"] = relationship(
        "PcfCalculationRun",
        back_populates="product_results",
    )
    contributions: Mapped[list["PcfResultContribution"]] = relationship(
        "PcfResultContribution",
        back_populates="product_result",
        foreign_keys="[PcfResultContribution.pcf_product_result_id]",
        cascade="all, delete-orphan",
    )
    scope_emissions: Mapped[list["PcfScopeEmission"]] = relationship(
        "PcfScopeEmission",
        back_populates="product_result",
        cascade="all, delete-orphan",
    )
