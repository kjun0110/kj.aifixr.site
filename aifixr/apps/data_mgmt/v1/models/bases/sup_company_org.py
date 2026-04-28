"""
협력사(SUP) 기업 및 조직 식별 정보.
초대받은 프로젝트·제품 스코프. 회원가입 시 입력 시 자동 반영 가능.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin
from aifixr.core.database import Base, TimestampMixin


class SupCompanyOrg(Base, TimestampMixin, DataScopeMixin):
    """협력사 기업·조직 식별 정보 (프로젝트·제품·supplier·tier 스코프)."""

    __tablename__ = "sup_company_orgs"
    __table_args__ = {"comment": "협력사 기업/조직 (프로젝트·제품·차수 스코프)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 ID (opr_product_variants)",
    )

    company_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="회사명")
    business_reg_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="사업자 등록번호"
    )
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    duns_number: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="DUNS Number")
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="텍스 ID")
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="공식 홈페이지 주소")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자명")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표자 연락처")
    rmi_smelter: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="RMI smelter 여부/정보"
    )
    feoc_status: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="FEOC 여부"
    )
    supplier_type_europe: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="공급자 유형(유럽 등)"
    )

    workplaces: Mapped[list["SupWorkplace"]] = relationship(
        "SupWorkplace",
        back_populates="company_org",
        cascade="all, delete-orphan",
    )
