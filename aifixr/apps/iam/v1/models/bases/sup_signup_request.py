"""
협력사 회원가입 신청 (sup_signup_requests).
초대는 invitation, 계약 버전은 data_contract(`dc_contract_revisions`). 제출 시 동의 revision·동의 시각 컬럼으로 감사.
제출 시 직상위에게 프로젝트 진입 요청(users는 제출과 동시에 생성). 승인 시 sup_profiles·공급망 노드 연결, 반려 시 계정만 유지.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.iam.v1.models.enums import IamSignupRequestStatus
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .user import IamUser


class IamSupplierSignupRequest(Base, TimestampMixin):
    """협력사 가입 신청."""

    __tablename__ = "sup_signup_requests"
    __table_args__ = {"comment": "협력사 회원가입 신청·승인/반려 (초대·계약은 타 모듈)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invitation_id: Mapped[int] = mapped_column(
        ForeignKey("inv_invitations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="inv_invitations.id",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=IamSignupRequestStatus.DRAFT.value,
        index=True,
        comment="IamSignupRequestStatus",
    )

    login_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="희망 login_id(제출 시 users.login_id 와 중복 검사)",
    )
    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="비밀번호 해시(제출 후 저장)",
    )
    business_reg_no: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="사업자 등록번호")
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="회사명")
    rep_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="대표자명")
    country_location: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="국가 소재지"
    )
    address: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="상세주소")
    department_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="부서명")
    position: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="직급")
    name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")

    oauth_provider: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        index=True,
        comment="OAuth 제공자 (google 등)",
    )
    oauth_provider_user_id: Mapped[str | None] = mapped_column(
        String(191),
        nullable=True,
        comment="OAuth 제공자의 사용자 ID",
    )
    oauth_provider_email: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="OAuth 제공자의 이메일",
    )
    oauth_scope: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="OAuth 동의된 scope",
    )
    oauth_refresh_token_encrypted: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="암호화된 OAuth refresh token",
    )

    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="승인/반려 처리 시각",
    )
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="처리한 직상위 사용자",
    )
    rejection_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="반려 사유",
    )

    data_contract_revision_id: Mapped[int | None] = mapped_column(
        ForeignKey("dc_contract_revisions.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        comment="동의한 계약 개정(제출·동의 시 필수)",
    )
    data_contract_consented_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="데이터컨트랙트 동의 시각(화면 체크 시각)",
    )

    reviewer: Mapped["IamUser | None"] = relationship(
        "IamUser",
        foreign_keys=[reviewed_by_user_id],
    )
