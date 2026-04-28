"""협력사 포털 — 로그인 사용자 본인 프로필(가입·승인 후 sup_profiles)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SupplierContactRowOut(BaseModel):
    """담당자 정보 탭 한 행 (프로젝트별 프로필이 여러 개일 수 있음)."""

    model_config = ConfigDict(from_attributes=True)

    department: str = ""
    position: str = ""
    name: str = ""
    email: str = ""
    phone: str = ""
    project_id: int | None = Field(None, description="구분용(동일인 중복 시)")


EXTRA_KEYS = (
    "country_location",
    "duns_number",
    "tax_id",
    "website_url",
    "rep_email",
    "rep_phone",
    "supplier_type",
    "rmi_certified",
    "feoc_status",
)


class SupplierProfileMeOut(BaseModel):
    """회사 프로필 화면용."""

    has_profile: bool = False
    company_name: str = ""
    business_reg_no: str = ""
    rep_name: str | None = Field(None, description="대표자명(가입 신청 스냅샷)")
    address: str | None = Field(None, description="소재지·상세주소(가입 시)")
    department_name: str | None = None
    position: str | None = None
    contact_name: str = Field("", description="담당자 이름(sup_profiles.name)")
    email: str | None = None
    contact: str | None = None
    contacts: list[SupplierContactRowOut] = Field(default_factory=list)
    country_location: str = ""
    duns_number: str = ""
    tax_id: str = ""
    website_url: str = ""
    rep_email: str = ""
    rep_phone: str = ""
    supplier_type: str = ""
    rmi_certified: str = ""
    feoc_status: str = ""


class SupplierProfileMePatch(BaseModel):
    """본인 프로필 부분 수정(비어 있지 않은 필드만 반영)."""

    company_name: str | None = None
    business_reg_no: str | None = None
    rep_name: str | None = None
    address: str | None = None
    department_name: str | None = None
    position: str | None = None
    contact_name: str | None = Field(None, description="sup_profiles.name")
    email: str | None = None
    contact: str | None = None
    country_location: str | None = None
    duns_number: str | None = None
    tax_id: str | None = None
    website_url: str | None = None
    rep_email: str | None = None
    rep_phone: str | None = None
    supplier_type: str | None = None
    rmi_certified: str | None = None
    feoc_status: str | None = None
