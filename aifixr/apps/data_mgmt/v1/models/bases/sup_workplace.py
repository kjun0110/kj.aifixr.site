"""
협력사(SUP) 사업장 정보.
프로젝트·제품·supplier·tier 스코프.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin

if TYPE_CHECKING:
    from aifixr.apps.data_mgmt.v1.models.bases.sup_company_org import SupCompanyOrg
from aifixr.core.database import Base, TimestampMixin


class SupWorkplace(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 사업장 정보."""

    __tablename__ = "sup_workplaces"
    __table_args__ = {"comment": "협력사 사업장 정보"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supply_chain_node_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_supply_chain_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="NULL=전역 사업장, 값 있으면 해당 공급망 노드 전용",
    )
    sup_company_org_id: Mapped[int | None] = mapped_column(
        ForeignKey("sup_company_orgs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="협력사 기업/조직 ID (선택)",
    )

    workplace_no: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="주사업장번호/증사업장번호"
    )
    workplace_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="사업장 명")
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="국가 소재지")
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자")
    rep_email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="대표 이메일")
    rep_contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="대표자 연락처")
    rmi_smelter: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="RMI smelter (사업장)"
    )
    feoc_status: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="FEOC 여부 (사업장)"
    )

    company_org: Mapped[SupCompanyOrg | None] = relationship(
        "SupCompanyOrg",
        back_populates="workplaces",
    )
