"""초대 API 요청·응답 DTO."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class InviteeInput(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    contact_name: str = Field(..., min_length=1, max_length=128)
    email: EmailStr


class OprInviteCreateRequest(BaseModel):
    """원청 구매: 1차로 올려둔 협력사만 초대."""

    project_id: int = Field(
        ...,
        ge=1,
        description="공급망 노드가 속한 프로젝트(opr_projects.id). 동일 세부제품·협력사라도 프로젝트마다 노드가 따로 있음",
    )
    product_variant_id: int = Field(..., ge=1)
    supplier_id: int = Field(..., ge=1, description="opr_suppliers.id (해당 제품 변형의 tier1 노드와 일치)")
    invitee: InviteeInput
    expire_days: int = Field(7, ge=1, le=90)
    email_subject: str | None = Field(None, description="메일 제목 (프론트엔드에서 전달)")
    email_body: str | None = Field(None, description="메일 본문 (프론트엔드에서 전달, {link} 플레이스홀더 포함)")


class SupInviteCreateRequest(BaseModel):
    """협력사: 내 노드 직하위 초대."""

    parent_supply_chain_node_id: int = Field(..., ge=1)
    child_supply_chain_node_id: int | None = Field(
        None,
        ge=1,
        description="직하위 등록 API로 만든 added 노드 ID. 지정 시 해당 노드·회사명과 초대 대상이 일치해야 함.",
    )
    invitee: InviteeInput
    expire_days: int = Field(7, ge=1, le=90)
    email_subject: str | None = Field(None, description="메일 제목 (프론트엔드에서 전달)")
    email_body: str | None = Field(None, description="메일 본문 (프론트엔드에서 전달, {link} 플레이스홀더 포함)")


class InvitationCreatedItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invitee_email: str | None
    invitee_company_hint: str | None
    invitee_name: str | None
    status: str
    sent_at: datetime | None
    expires_at: datetime | None
    public_token: str = Field(..., description="메일에는 링크만 포함; API 응답에 토큰 노출은 운영 정책에 따라 마스킹 가능")


class InvitationHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    product_id: int
    product_variant_id: int
    parent_supply_chain_node_id: int | None = Field(
        None,
        description="협력사 초대 시 직상위 노드(opr_supply_chain_nodes.id); 원청 1차 초대는 NULL",
    )
    invitee_company_hint: str | None
    invitee_name: str | None
    invitee_email: str | None
    status: str
    sent_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    last_signup_request_id: int | None = Field(None, description="가입 신청 ID (승인/반려 시 사용)")
    pending_signup_request_id: int | None = Field(
        None,
        description="현재 승인 대기(pending_approval)인 가입 신청 id. 미니멀 동의 경로 등에서 last_signup_request_id 보강",
    )


class InvitationEventItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invitation_id: int
    event_type: str
    message: str | None
    created_at: datetime


class PublicInvitePreviewResponse(BaseModel):
    invitation_id: int
    invitee_company_hint: str | None
    invitee_name: str | None
    invitee_email: str | None
    invitee_business_registration_hint: str | None = Field(
        None,
        description="직하위 등록 시 입력한 사업자등록번호(숫자만). added 노드·회사명으로 복원.",
    )
    expires_at: datetime | None
    status: str
    data_contract_revision_id: int | None
    contract_title: str | None = None
    contract_summary: str | None = None
    document_storage_key: str | None = None
    contract_agreed_at: datetime | None = Field(
        None,
        description="데이터컨트랙트 동의 완료 시각. 있으면 프론트에서 동의서 화면 생략 가능.",
    )
    existing_user_skip_signup: bool = Field(
        default=False,
        description="회사명+이메일이 기존 승인 협력사 프로필과 일치하면 True",
    )
    next_signup_url_hint: str | None = Field(
        None,
        description="프론트 가입 URL 힌트(환경변수 FRONTEND_BASE_URL)",
    )


class PublicAgreementAcceptRequest(BaseModel):
    public_token: str = Field(..., min_length=8, max_length=64)


class PublicAgreementAcceptResponse(BaseModel):
    status: str = "ok"
    invitation_id: int
    contract_agreed_at: datetime
    existing_user_skip_signup: bool = False
