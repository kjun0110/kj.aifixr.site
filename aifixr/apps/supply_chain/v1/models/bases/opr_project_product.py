"""
프로젝트–제품 매핑 (opr_project_products).
카탈로그 제품(opr_products)을 프로젝트에 포함시키는 N:N 연결.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product import Product
    from .opr_project import Project


class ProjectProduct(Base, TimestampMixin):
    """프로젝트에 포함된 제품(카탈로그 FK)."""

    __tablename__ = "opr_project_products"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "product_id",
            name="uq_opr_project_products_scope",
        ),
        {"comment": "프로젝트–제품 매핑 (카탈로그 제품 포함)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID",
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="카탈로그 제품 ID",
    )

    project: Mapped["Project"] = relationship("Project", back_populates="product_links")
    product: Mapped["Product"] = relationship("Product", back_populates="project_links")
