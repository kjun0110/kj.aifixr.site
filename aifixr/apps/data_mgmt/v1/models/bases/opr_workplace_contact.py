"""
원청(OPR) 사업장 담당자 정보.
엑셀 업로드/직접 입력으로 관리하며 사업장(opr_workplaces)에 소속된다.
프로젝트·제품·세부제품·입력 연·월 스코프로 구분한다(동일 사업장·월별로 담당자가 다를 수 있음).
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin


class OprWorkplaceContact(Base, TimestampMixin):
    """원청 사업장 담당자 정보."""

    __tablename__ = "opr_workplace_contacts"
    __table_args__ = {"comment": "원청 사업장 담당자 정보 (수기/엑셀 입력)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID (opr_projects)",
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="제품 ID (opr_products); 사업장 product_id 와 일치시키는 것을 권장",
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 ID (opr_product_variants)",
    )
    reporting_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="데이터 해당 연도",
    )
    reporting_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="데이터 해당 월 1~12",
    )

    opr_workplace_id: Mapped[int] = mapped_column(
        ForeignKey("opr_workplaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="원청 사업장 ID",
    )
    department_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="부서명")
    position: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="직급")
    job_title: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="직책")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")

    workplace = relationship("OprWorkplace")
