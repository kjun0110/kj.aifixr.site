"""
노드별 PCF 결과(pcf_product_results)를 분야(scope)로 분해한 배출량.
원청: 보통 material·mineral·energy·waste 4행 / 협력사: transport 포함 5행.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_product_result import PcfProductResult


class PcfScopeEmission(Base, TimestampMixin):
    __tablename__ = "pcf_scope_emissions"
    __table_args__ = (
        UniqueConstraint(
            "pcf_product_result_id",
            "scope",
            name="uq_pcf_scope_emission_result_scope",
        ),
        {"comment": "PCF 제품 결과 분야별 CO2e (kg)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    pcf_product_result_id: Mapped[int] = mapped_column(
        ForeignKey("pcf_product_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scope: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="PcfEmissionScope: material|mineral|energy|waste|transport",
    )
    co2e_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="해당 분야 CO2e (kg, 기능단위 기준)",
    )
    methodology_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_source: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="예: placeholder_v1, climatiq_freight_v3",
    )

    product_result: Mapped["PcfProductResult"] = relationship(
        "PcfProductResult",
        back_populates="scope_emissions",
    )
