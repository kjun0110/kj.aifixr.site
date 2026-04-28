"""
협력사 사용자 프로필 (sup_profiles). 가입 승인 후 users와 1:1 연결.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .user import IamUser


class IamSupplierProfile(Base, TimestampMixin):
    """협력사: 회원가입 시 입력 정보 + supply_chain 스코프. 한 사용자가 여러 프로젝트 참여 가능 (1:N)."""

    __tablename__ = "sup_profiles"
    __table_args__ = {"comment": "협력사 사용자 확장 프로필 (user:project = 1:N)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="users.id (user_type=sup) — 한 사용자가 여러 프로젝트 참여 가능",
    )
    sup_signup_request_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sup_signup_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="승인된 가입 신청 ID",
    )
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="opr_projects",
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="opr_suppliers",
    )

    business_reg_no: Mapped[str] = mapped_column(String(64), nullable=False, comment="사업자 등록번호")
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="회사명")
    department_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="부서명")
    position: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="직급")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")

    data_contract_revision_id: Mapped[int | None] = mapped_column(
        ForeignKey("dc_contract_revisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="가입·초대에 묶인 데이터컨트랙트 개정(하위 초대 첨부 시 사용)",
    )
    profile_extra: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default=text("'{}'::jsonb"),
        comment="레거시: 전역 회사 메타는 opr_organization_profiles 로 이전. 남은 키는 조회 폴백용.",
    )

    user: Mapped["IamUser"] = relationship("IamUser", back_populates="supplier_profiles")
