"""
협력사 회원가입 플로우 DTO.
- 초대 링크 진입 → 컨텍스트 조회 →
  **기존 회사이고 담당자명·담당자 이메일까지 초대와 3개 모두 일치**하면 컨트랙트만 맺고 직상위 승인/반려 알림.
  그 외(신규 또는 하나라도 불일치)는 컨트랙트 후 회원가입 폼 → 제출.
"""
from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, model_validator


# ----- 응답: 초대 링크 진입 시 컨텍스트 -----


class SignupContextResponse(BaseModel):
    """GET /signup/{invite_token} 응답. 다음 단계(컨트랙트만 vs 회원가입 폼) 및 표시용 정보."""

    need_full_signup: bool = Field(
        ...,
        description="True: 컨트랙트 후 회원가입 폼. False: 회사명·담당자명·이메일 3개 일치 시 컨트랙트만 → 직상위 승인/반려 알림.",
    )
    invitation_id: int = Field(..., description="inv_invitations.id")
    data_contract_revision_id: int | None = Field(
        None,
        description="표시할 계약 개정 ID. null이면 계약 앱에서 현재 개정 조회.",
    )
    invitee_company_hint: str | None = Field(None, description="초대 시 입력한 회사명")
    invitee_name: str | None = Field(None, description="초대 시 입력한 담당자 이름")
    invitee_email: str | None = Field(None, description="초대 시 입력한 담당자 이메일")
    message: str | None = Field(None, description="에러 또는 안내 메시지")


# ----- 요청/응답: 데이터 컨트랙트 동의 -----


class DataContractConsentRequest(BaseModel):
    """POST /signup/{invite_token}/contract-consent 요청."""

    agreed: bool = Field(..., description="위 내용을 모두 읽었으며 동의합니다 (필수)")
    signature_name: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="서명(성명)",
    )


class DataContractConsentResponse(BaseModel):
    """동의 후 다음 단계."""

    next_step: str = Field(
        ...,
        description="signup_form | notification_sent (컨트랙트만 맺은 경우 직상위 알림 발송됨)",
    )
    signup_request_id: int | None = Field(
        None,
        description="생성된 sup_signup_requests.id (다음 단계 제출 시 불필요, 이슈 시 참조)",
    )
    message: str | None = Field(None, description="안내 메시지")


# ----- 요청/응답: 회원가입 폼 제출 -----


class SignupSubmitRequest(BaseModel):
    """POST /signup/{invite_token}/submit 요청. 회사 정보 + 담당자 정보."""

    # 회사 정보
    company_name: str = Field(..., min_length=1, max_length=255, description="회사명")
    rep_name: str = Field(..., min_length=1, max_length=128, description="대표자명")
    business_reg_no: str = Field(..., min_length=1, max_length=64, description="사업자등록번호")
    country_location: str | None = Field(
        None, max_length=128, description="국가 소재지 (상세주소와 분리)"
    )
    address: str = Field(..., min_length=1, max_length=512, description="상세주소")

    # 담당자 정보 (이메일 = 로그인 아이디)
    name: str = Field(..., min_length=1, max_length=128, description="담당자 이름")
    contact: str = Field(..., min_length=1, max_length=64, description="연락처")
    email: EmailStr = Field(..., description="이메일(로그인 아이디)")
    department_name: str | None = Field(None, max_length=128, description="부서명")
    position: str | None = Field(None, max_length=64, description="직급")
    password: str = Field(..., min_length=8, max_length=128, description="비밀번호 (최소 8자)")
    password_confirm: str = Field(..., min_length=1, max_length=128, description="비밀번호 확인")

    terms_agreed: bool = Field(..., description="약관 동의 여부")

    @model_validator(mode="after")
    def passwords_match(self) -> "SignupSubmitRequest":
        if self.password != self.password_confirm:
            raise ValueError("비밀번호가 일치하지 않습니다.")
        return self


class GoogleSignupSubmitRequest(BaseModel):
    """POST /signup/{invite_token}/submit-google 요청. Google OAuth 회원가입."""

    # Google OAuth 정보
    google_user_id: str = Field(..., description="Google 사용자 ID")
    google_email: str = Field(..., description="Google 이메일")
    google_name: str | None = Field(None, description="Google 이름")
    google_refresh_token: str = Field(..., description="Google refresh token")
    google_scope: str | None = Field(None, description="Google OAuth scope")

    # 회사 정보
    company_name: str = Field(..., min_length=1, max_length=255, description="회사명")
    rep_name: str = Field(..., min_length=1, max_length=128, description="대표자명")
    business_reg_no: str = Field(..., min_length=1, max_length=64, description="사업자등록번호")
    country_location: str | None = Field(
        None, max_length=128, description="국가 소재지 (상세주소와 분리)"
    )
    address: str = Field(..., min_length=1, max_length=512, description="상세주소")

    # 담당자 정보
    name: str = Field(..., min_length=1, max_length=128, description="담당자 이름")
    contact: str = Field(..., min_length=1, max_length=64, description="연락처")
    department_name: str | None = Field(None, max_length=128, description="부서명")
    position: str | None = Field(None, max_length=64, description="직급")

    terms_agreed: bool = Field(..., description="약관 동의 여부")


class SignupSubmitResponse(BaseModel):
    """회원가입 요청 제출 후 응답. 로그인 화면으로 이동."""

    success: bool = Field(..., description="제출 성공 여부")
    signup_request_id: int | None = Field(None, description="sup_signup_requests.id")
    message: str = Field(
        ...,
        description="직상위 차사 승인 후 로그인 가능합니다. 로그인 화면으로 이동하세요.",
    )
    redirect_to_login: bool = Field(True, description="True면 클라이언트에서 로그인 페이지로 이동")
