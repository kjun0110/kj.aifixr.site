"""협력사 포털 — 법인 전역 사업장(sup_organization_workplaces) API 스키마."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SupplierOrgWorkplaceOut(BaseModel):
    id: int
    workplace_name: str = Field(..., description="사업장 명")
    business_reg_no: str | None = Field(None, description="사업자등록번호(사업장 단위)")
    branch_workplace_no: str | None = Field(None, description="종사업장번호")
    country: str | None = None
    address: str | None = None
    rep_name: str | None = None
    rep_email: str | None = None
    rep_contact: str | None = None
    rmi_smelter: str | None = None
    feoc_status: str | None = None

    model_config = {"from_attributes": True}


class SupplierOrgWorkplaceCreate(BaseModel):
    workplace_name: str = Field(..., min_length=1, max_length=255)
    business_reg_no: str | None = Field(None, max_length=64)
    branch_workplace_no: str | None = Field(None, max_length=64)
    country: str | None = Field(None, max_length=128)
    address: str | None = Field(None, max_length=512)
    rep_name: str | None = Field(None, max_length=128)
    rep_email: str | None = Field(None, max_length=256)
    rep_contact: str | None = Field(None, max_length=64)
    rmi_smelter: str | None = Field(None, max_length=64)
    feoc_status: str | None = Field(None, max_length=64)


class SupplierOrgWorkplacePatch(BaseModel):
    workplace_name: str | None = Field(None, min_length=1, max_length=255)
    business_reg_no: str | None = Field(None, max_length=64)
    branch_workplace_no: str | None = Field(None, max_length=64)
    country: str | None = Field(None, max_length=128)
    address: str | None = Field(None, max_length=512)
    rep_name: str | None = Field(None, max_length=128)
    rep_email: str | None = Field(None, max_length=256)
    rep_contact: str | None = Field(None, max_length=64)
    rmi_smelter: str | None = Field(None, max_length=64)
    feoc_status: str | None = Field(None, max_length=64)
