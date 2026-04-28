"""
협력사/공급사 테이블 (opr_suppliers).
원천에서 제품별 1차 협력사로 인터페이스됨. 어떤 제품의 협력사인지 product_id로 구분.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_organization import Organization
    from .opr_product import Product
    from .opr_supply_chain_node import SupplyChainNode


class Supplier(Base, TimestampMixin):
    """협력사·공급사 (제품 단위)."""

    __tablename__ = "opr_suppliers"
    __table_args__ = {"comment": "협력사/공급사 (제품별 1차 협력사)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("opr_organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="법인 마스터 FK (opr_organizations)",
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="소속 제품 ID (어떤 제품의 협력사인지)",
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="협력사명")
    code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="협력사 코드")

    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="suppliers",
    )
    product: Mapped["Product"] = relationship("Product", back_populates="suppliers")
    supply_chain_nodes: Mapped[list["SupplyChainNode"]] = relationship(
        "SupplyChainNode",
        back_populates="supplier",
        cascade="all, delete-orphan",
    )
