"""
법인 전역 프로필 (opr_organization_profiles).
opr_organizations 1:1 — 협력사 포털·가입 정보의 단일 원천(회사 메타).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_organization import Organization


class OrganizationProfile(Base, TimestampMixin):
    """법인 단위 확장 프로필 (고객·협력사 공통 스키마, 협력사 포털에서 주로 편집)."""

    __tablename__ = "opr_organization_profiles"
    __table_args__ = {"comment": "opr_organizations 1:1 법인 전역 메타(사업자번호·주소·대표 등)"}

    organization_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_organizations.id", ondelete="CASCADE"),
        primary_key=True,
        comment="opr_organizations.id",
    )
    business_reg_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="사업자등록번호")
    country_location: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address_detail: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    duns_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="택스 ID")
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="공식 홈페이지")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자명")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_phone: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표 연락처")
    supplier_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="공급자 유형")
    rmi_certified: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="RMI 인증 여부")
    feoc_status: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="FEOC 여부")

    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="profile",
    )
