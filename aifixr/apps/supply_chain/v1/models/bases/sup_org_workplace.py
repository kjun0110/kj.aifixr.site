"""
협력사 법인(opr_organizations) 전역 사업장 마스터.
회사 프로필「사업장 정보」탭 및 프로젝트에서 선택하는 목록의 원천.
(data_mgmt `sup_workplaces`는 보고 연·월·프로젝트 스코프가 있어 별도.)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from aifixr.apps.supply_chain.v1.models.bases.opr_organization import Organization


class SupOrganizationWorkplace(Base, TimestampMixin):
    """협력사 조직 단위 사업장(전역, 보고 월과 무관)."""

    __tablename__ = "sup_organization_workplaces"
    __table_args__ = {"comment": "협력사 법인 전역 사업장 (회사 프로필)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("opr_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="법인 마스터 FK (opr_organizations)",
    )

    workplace_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="사업장 명")
    business_reg_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="사업장(종사업장) 단위 사업자등록번호"
    )
    branch_workplace_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="종사업장번호"
    )
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표자 연락처")
    rmi_smelter: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="RMI 인증 여부 (사업장)"
    )
    feoc_status: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="FEOC 여부 (사업장)"
    )

    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="org_workplaces",
    )
