"""
제품 테이블 (opr_products).
전역 제품 카탈로그 (코드 유일). 프로젝트 포함은 opr_project_products.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product_variants import ProductVariant
    from .opr_project_product import ProjectProduct
    from .opr_supplier import Supplier


class Product(Base, TimestampMixin):
    """제품 마스터(카탈로그)."""

    __tablename__ = "opr_products"
    __table_args__ = (
        UniqueConstraint("code", name="uq_opr_products_code"),
        {"comment": "제품 마스터(전역 카탈로그, code 유일)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="제품명")
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="제품 코드 (전역 유일)")

    project_links: Mapped[list["ProjectProduct"]] = relationship(
        "ProjectProduct",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    product_variants: Mapped[list["ProductVariant"]] = relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
    )
    suppliers: Mapped[list["Supplier"]] = relationship(
        "Supplier",
        back_populates="product",
        cascade="all, delete-orphan",
    )
