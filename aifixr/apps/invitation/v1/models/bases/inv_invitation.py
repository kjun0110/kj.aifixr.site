"""
협력사 초대 1건. URI 토큰·이메일·공급망 부착(몇 차사) 맥락.
parent_supply_chain_node_id 가 NULL 이면 해당 세부제품의 1차 협력사 자리 초대,
지정 시 그 노드의 직하위(티어+1) 초대.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.invitation.v1.models.enums import (
    InvitationChannel,
    InvitationPurpose,
    InvitationStatus,
)
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .inv_invitation_attachment import InvInvitationAttachment
    from .inv_invitation_event import InvInvitationEvent


class InvInvitation(Base, TimestampMixin):
    """초대 마스터."""

    __tablename__ = "inv_invitations"
    __table_args__ = (
        UniqueConstraint("public_token", name="uq_inv_invitations_public_token"),
        {"comment": "협력사 초대·링크·스코프"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    purpose: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=InvitationPurpose.SUPPLIER_SIGNUP.value,
        index=True,
        comment="InvitationPurpose",
    )
    channel: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=InvitationChannel.EMAIL.value,
        comment="InvitationChannel",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=InvitationStatus.DRAFT.value,
        index=True,
        comment="InvitationStatus",
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="공급망 트리(제품 변형) 기준",
    )
    parent_supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        comment="NULL=1차 자리 초대; 지정 시 해당 노드 직하위(몇 차사는 부모 tier+1)",
    )

    inviter_user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="발송자 IAM users.id",
    )

    invitee_email: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        index=True,
        comment="수신 이메일(담당자 이메일, manual_link 시 NULL 가능)",
    )
    invitee_company_hint: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="초대 시 입력한 회사명. 컨트랙트만 플로우는 회사명·담당자명·이메일 3개 일치 시.",
    )
    invitee_name: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="초대 시 입력한 담당자 이름. 컨트랙트만 플로우는 회사명·담당자명·이메일 3개 일치 시.",
    )

    public_token: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="URL 경로용 불투명 토큰",
    )

    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
    )
    max_redemptions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="동일 링크로 가입 가능 횟수(기본 1)",
    )
    redemption_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    email_subject: Mapped[str | None] = mapped_column(String(512), nullable=True)
    email_body_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)

    data_contract_revision_id: Mapped[int | None] = mapped_column(
        ForeignKey("dc_contract_revisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="첨부된 계약 개정(dc_contract_revisions.id)",
    )

    last_signup_request_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="최근 연결된 sup_signup_requests.id (앱에서 설정)",
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="목적 달성 시각(예: 가입 승인 후)",
    )

    claimed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="첫 유효 링크 오픈 시각(동일 초대 재방문·쿠키 검증용)",
    )
    link_claim_secret: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="클레임 쿠키 검증용 난수(첫 오픈 시 생성)",
    )
    contract_agreed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="데이터컨트랙트 동의 시각(멱등)",
    )

    attachments: Mapped[list["InvInvitationAttachment"]] = relationship(
        "InvInvitationAttachment",
        back_populates="invitation",
        cascade="all, delete-orphan",
    )
    events: Mapped[list["InvInvitationEvent"]] = relationship(
        "InvInvitationEvent",
        back_populates="invitation",
        cascade="all, delete-orphan",
    )
