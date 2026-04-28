"""
프로젝트/공급망 관리(원청·구매팀) — 요청/응답 DTO.
게이트웨이 → 라우터 → 오케스트레이터 → 서비스 간 규칙 기반 데이터 이동.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class OrganizationBrief(BaseModel):
    """법인 마스터 (opr_organizations) 요약."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class CustomerBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    organization: OrganizationBrief


class BranchBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    name: str
    code: str | None = None


class ProjectBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cust_branch_id: int
    name: str
    code: str
    start_date: date
    end_date: date


class ProductBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    code: str


class ProductVariantBrief(BaseModel):
    """제품 변형(세부제품 / BOM 단위)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    name: str
    code: str | None = None


class BomBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_variant_id: int
    code: str | None = None


class SupplierBrief(BaseModel):
    """SRM 인터페이스로 적재된 제품별 1차 협력사 후보."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    name: str
    code: str | None = None


class SupplyChainNodeItem(BaseModel):
    """공급망 노드 1건 (다이어그램·상태 표시용). 서비스에서 ORM → 수동 매핑."""

    id: int
    product_variant_id: int
    supplier_id: int
    supplier_name: str
    supplier_code: str | None = None
    supplier_organization_id: int
    supplier_organization_code: str
    parent_node_id: int | None = None
    tier: int | None = None
    status: str
    approved_at: datetime | None = None
    invitation_id: int | None = None
    node_code: str | None = None


class AddTier1SupplierRequest(BaseModel):
    """제품 변형(BOM 단위)에 1차 협력사 노드 추가. 상태는 added."""

    supplier_id: int = Field(
        ..., ge=1, description="opr_suppliers.id (해당 제품의 SRM 협력사만)"
    )


class AddTier1SupplierResponse(BaseModel):
    node: SupplyChainNodeItem
    message: str = "1차 협력사가 공급망에 추가되었습니다. 초대·가입·승인 전까지 데이터 수집 대상이 아닙니다."
