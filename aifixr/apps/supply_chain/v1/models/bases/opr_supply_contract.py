"""
원청(OPR) ↔ 1차 협력사 공급 계약 (opr_supply_contracts).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product_variants import ProductVariant
    from .opr_project import Project
    from .opr_supplier import Supplier


class OprSupplyContract(Base, TimestampMixin):
    """세부제품 × 1차 협력사 × 공급 품목 · 계약기간 · 월 동일 계획 수량."""

    __tablename__ = "opr_supply_contracts"
    __table_args__ = (
        Index("ix_opr_supply_contracts_project_variant", "project_id", "product_variant_id"),
        {"comment": "원청–1차 협력사 공급 계약"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
    )
    tier1_supplier_id: Mapped[int] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supplied_item_name: Mapped[str] = mapped_column(Text, nullable=False)
    supplied_item_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    contract_start: Mapped[date] = mapped_column(Date, nullable=False)
    contract_end: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_planned_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)

    project: Mapped["Project"] = relationship("Project", foreign_keys=[project_id])
    product_variant: Mapped["ProductVariant"] = relationship(
        "ProductVariant", foreign_keys=[product_variant_id]
    )
    tier1_supplier: Mapped["Supplier"] = relationship("Supplier", foreign_keys=[tier1_supplier_id])
