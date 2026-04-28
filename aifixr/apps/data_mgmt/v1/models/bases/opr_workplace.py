"""
원청(OPR) 사업장 정보.
원천시스템에서 인터페이스. 법인(opr_company_orgs) + 제품(opr_products) 스코프로 구분한다.
최신 마스터 행은 UPDATE로 유지하고 PK(id)는 불변.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_company_org import OprCompanyOrg
    from .opr_equipment import OprEquipment


class OprWorkplace(Base, TimestampMixin):
    """원청 사업장 정보 (원천 인터페이스)."""

    __tablename__ = "opr_workplaces"
    __table_args__ = {"comment": "원청 사업장 — 원천 마스터(최신)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    opr_company_org_id: Mapped[int] = mapped_column(
        ForeignKey("opr_company_orgs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="원청 기업/조직 ID (PK 불변, 마스터 UPDATE 시 FK 유지)",
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="제품 ID (opr_products) — 사업장은 제품 단위로 구분",
    )

    business_reg_no: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="사업장(종사업장) 단위 사업자등록번호. 법인 마스터와 동일할 수 있음",
    )

    workplace_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="종사업장번호"
    )
    workplace_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="사업장 명")
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자 명")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표자 연락처")

    company_org: Mapped["OprCompanyOrg"] = relationship(
        "OprCompanyOrg",
        back_populates="workplaces",
    )
    equipments: Mapped[list["OprEquipment"]] = relationship(
        "OprEquipment",
        back_populates="workplace",
    )
