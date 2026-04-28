"""
BOM 테이블 (opr_boms).
제품 변형 1개당 BOM 1개(1:1). 제품 1개당 변형이 여러 개이므로 제품 기준으로는 BOM 여러 개.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product_variants import ProductVariant


class Bom(Base, TimestampMixin):
    """BOM (제품 변형당 1개)."""

    __tablename__ = "opr_boms"
    __table_args__ = {"comment": "BOM (제품 변형 1:1)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="제품 변형 ID (변형당 BOM 1개)",
    )
    code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="BOM 코드")

    product_variant: Mapped["ProductVariant"] = relationship(
        "ProductVariant",
        back_populates="bom",
        uselist=False,
    )
