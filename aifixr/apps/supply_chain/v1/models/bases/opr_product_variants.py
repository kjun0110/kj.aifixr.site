"""
제품 변형(세부제품 / BOM 단위) 테이블 (opr_product_variants).
파일명 `opr_product_variants.py` ↔ 테이블 `opr_product_variants`.
제품 하위 단위, BOM/공급망 단위로 관리. 변형 1개당 BOM 1개(1:1).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_bom import Bom
    from .opr_product import Product
    from .opr_project_product_variant_scope import ProjectProductVariantScope
    from .opr_supply_chain_node import SupplyChainNode


class ProductVariant(Base, TimestampMixin):
    """제품 변형 (product variant, 구 세부제품)."""

    __tablename__ = "opr_product_variants"
    __table_args__ = {"comment": "제품 변형 / 세부제품 (BOM 단위)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="제품 ID",
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="변형명(세부제품명)")
    code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="변형 코드; 비NULL이면 전역 유일 — 동일 제품코드(opr_products.code)는 var번호를 프로젝트 넘어 연속",
    )

    product: Mapped["Product"] = relationship(
        "Product",
        back_populates="product_variants",
    )
    bom: Mapped["Bom | None"] = relationship(
        "Bom",
        back_populates="product_variant",
        uselist=False,
        cascade="all, delete-orphan",
    )
    supply_chain_nodes: Mapped[list["SupplyChainNode"]] = relationship(
        "SupplyChainNode",
        back_populates="product_variant",
        cascade="all, delete-orphan",
    )
    project_scopes: Mapped[list["ProjectProductVariantScope"]] = relationship(
        "ProjectProductVariantScope",
        back_populates="product_variant",
        cascade="all, delete-orphan",
    )

