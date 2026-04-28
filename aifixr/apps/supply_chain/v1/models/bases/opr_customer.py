"""
고객사 테이블 (opr_customers).
프로젝트/공급망 선택 시 최상위 단위 (예: Audi).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_cust_branch import Branch
    from .opr_organization import Organization


class Customer(Base, TimestampMixin):
    """고객사."""

    __tablename__ = "opr_customers"
    __table_args__ = {"comment": "고객사"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("opr_organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="법인 마스터 FK (opr_organizations)",
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="고객사명")
    code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="고객사 코드")

    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="customers",
    )
    branches: Mapped[list["Branch"]] = relationship(
        "Branch",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
