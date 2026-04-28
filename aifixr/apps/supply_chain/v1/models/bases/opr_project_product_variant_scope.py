"""
프로젝트에 노출되는 세부제품(제품 변형) 범위.

동일 카탈로그 제품(opr_products)을 여러 프로젝트가 쓰면, 세부제품 행은 product_id만 공유하고
실제로 어떤 프로젝트에서 어떤 변형을 쓰는지는 이 매핑으로 구분한다.

매핑 행이 (project_id, 해당 product_id) 조합에 하나도 없으면 레거시 동작: 그 제품의 변형 전부 노출.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product_variants import ProductVariant
    from .opr_project import Project


class ProjectProductVariantScope(Base, TimestampMixin):
    """프로젝트가 특정 제품 변형을 사용함을 나타냄."""

    __tablename__ = "opr_project_product_variant_scope"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "product_variant_id",
            name="uq_opr_ppvs_project_variant",
        ),
        {"comment": "프로젝트별 노출 세부제품(변형) 범위"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID",
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="제품 변형 ID",
    )

    project: Mapped["Project"] = relationship("Project", back_populates="product_variant_scopes")
    product_variant: Mapped["ProductVariant"] = relationship(
        "ProductVariant",
        back_populates="project_scopes",
    )
