"""
원청(OPR) 기업 및 조직 식별 정보.
원천시스템에서 인터페이스하는 회사 전체 최신 마스터(프로젝트·팀·부서 스코프 없음).
"""
from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin


class OprCompanyOrg(Base, TimestampMixin):
    """원청 기업·조직 식별 정보 (원천시스템 인터페이스)."""

    __tablename__ = "opr_company_orgs"
    __table_args__ = {"comment": "원청 기업/조직 — 원천시스템 회사 마스터(최신)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    company_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="회사명")
    business_reg_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="사업자 등록번호"
    )
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    duns_number: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="DUNS Number")
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="텍스 ID")
    website_url: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="공식 홈페이지 주소")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자 명")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표 연락처")

    workplaces: Mapped[list["OprWorkplace"]] = relationship(
        "OprWorkplace",
        back_populates="company_org",
        cascade="all, delete-orphan",
    )
