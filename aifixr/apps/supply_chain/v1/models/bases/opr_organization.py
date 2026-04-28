"""
법인/조직 마스터 테이블 (opr_organizations).
고객사(opr_customers)·협력사(opr_suppliers)가 동일한 조직 식별자(code)로 연결될 수 있음.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_organization_profile import OrganizationProfile
    from .sup_org_workplace import SupOrganizationWorkplace


class Organization(Base, TimestampMixin):
    """법인·조직 마스터 (전역 고유 code)."""

    __tablename__ = "opr_organizations"
    __table_args__ = {"comment": "법인/조직 마스터 (고객·협력사 공통)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="시스템 전역 고유 조직 코드",
    )
    name: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="조직명(정식 표기)"
    )

    customers: Mapped[list["Customer"]] = relationship(
        "Customer",
        back_populates="organization",
    )
    suppliers: Mapped[list["Supplier"]] = relationship(
        "Supplier",
        back_populates="organization",
    )
    profile: Mapped["OrganizationProfile | None"] = relationship(
        "OrganizationProfile",
        back_populates="organization",
        uselist=False,
        cascade="all, delete-orphan",
    )
    org_workplaces: Mapped[list["SupOrganizationWorkplace"]] = relationship(
        "SupOrganizationWorkplace",
        back_populates="organization",
        cascade="all, delete-orphan",
    )
