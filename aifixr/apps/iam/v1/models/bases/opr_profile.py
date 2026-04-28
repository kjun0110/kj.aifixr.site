"""
원청 사용자 프로필 (opr_profiles). 타 시스템에서 회원가입된 계정 가정 — 로그인에 필요한 정보만 보관.
법인 식별(회사명·사업자번호)은 opr_company_orgs 마스터를 FK로 참조한다.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.data_mgmt.v1.models.bases.opr_company_org import OprCompanyOrg
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .user import IamUser


class IamOprProfile(Base, TimestampMixin):
    """원청: 법인(FK), 사번(OPR-코드-일련 권장), 부서·부서명, 직급·직책, 개인정보."""

    __tablename__ = "opr_profiles"
    __table_args__ = {"comment": "원청 사용자 확장 프로필"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="users.id (user_type=opr)",
    )

    opr_company_org_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_company_orgs.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="원청 법인 마스터 opr_company_orgs.id",
    )
    employee_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="사번")
    department: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="IamOprDepartment: esg | purchase",
    )
    department_name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="부서 표시명 (예: ESG팀, 구매팀)"
    )
    position: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="직급·직책 등 (예: 상무 / 팀장)"
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")

    user: Mapped["IamUser"] = relationship("IamUser", back_populates="opr_profile")
    company_org: Mapped[OprCompanyOrg] = relationship(
        OprCompanyOrg,
        foreign_keys=[opr_company_org_id],
    )
