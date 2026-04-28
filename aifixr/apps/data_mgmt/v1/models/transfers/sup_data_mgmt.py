"""
협력사(SUP) 데이터 관리 — 요청/응답 DTO.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import AliasChoices, BaseModel, Field


class SupProjectCardItem(BaseModel):
    """프로젝트 선택 카드(5번) — 초대/프로젝트는 타 앱과 연동 시 확장."""

    project_id: int
    product_id: int
    project_name: str
    product_name: str
    contract_no: str | None = None
    requesting_company_name: str | None = None
    status: str = "in_progress"


class SupProjectContextResponse(BaseModel):
    """프로젝트+제품 선택 후 컨텍스트(6번)."""

    project_id: int
    product_id: int
    supplier_id: int
    tier: int = Field(..., description="해당 협력사 차수 (공급망 노드 기준)")
    project_name: str
    product_name: str


class SupSupplyChainTreeRequest(BaseModel):
    reporting_year: int = Field(..., ge=2000, le=2100)
    reporting_month: int = Field(..., ge=1, le=12)
    product_variant_id: int | None = Field(None, description="없으면 제품의 첫 제품 변형 기준")


class SupSupplyChainTreeNode(BaseModel):
    node_id: int | None = Field(None, description="opr_supply_chain_nodes.id")
    supplier_id: int
    supplier_name: str
    country: str | None = "South Korea"
    company_type: str | None = None
    delivery_qty: str | None = None
    data_status: str = "not_submitted"
    last_updated: str | None = None
    dqr: str | None = None
    pcf_status: str = "not_submitted"
    pcf_total_co2e_kg: float | None = Field(
        None,
        description="해당 연·월 PCF 산정 결과(kg CO2e), 미산정이면 null",
    )
    upstream_ready: str | None = Field(
        None,
        description="하위→상위 전송 상태: shared(전송 완료) | pending(미전송) | not_applicable(하위 없음/본인)",
    )
    children: list["SupSupplyChainTreeNode"] = Field(default_factory=list)
    is_me: bool = False


class SupRequestLowerTierBody(BaseModel):
    supplier_ids: list[int] = Field(default_factory=list, description="알림 대상 하위 협력사 ID")


class SupRequestLowerTierResponse(BaseModel):
    accepted: bool = True
    message: str = "알림은 notification 앱에서 처리 예정입니다."


class SupReadonlyTabsPayload(BaseModel):
    """8번 — 프로필에서만 수정되는 탭(열람)."""

    company_name: str | None = None
    business_reg_no: str | None = None
    country: str | None = None
    note: str = "회원/회사 프로필에서 수정"


class SupEditablePayload(BaseModel):
    """납품(생산) 제품 행 — 생산(납품) 제품 정보 탭."""

    delivered_product_name: str | None = None
    mineral_origin: str | None = None
    delivery_date: date | None = None
    delivery_qty: str | None = None
    base_unit: str | None = None
    product_unit_capacity_kg: str | None = Field(
        None, description="단위 실측 중량 (kg per unit)"
    )
    defective_qty: str | None = Field(
        default=None,
        validation_alias=AliasChoices("defective_qty", "defectiveQuantity"),
        description="불량품 수량",
    )
    waste_qty: str | None = None
    waste_qty_unit: str | None = Field(
        default=None,
        validation_alias=AliasChoices("waste_qty_unit", "wasteQuantityUnit"),
    )
    waste_emission_factor: str | None = None
    waste_emission_factor_unit: str | None = None
    sup_workplace_id: int | None = Field(
        None, description="전역/노드 사업장 마스터(sup_workplaces.id) 참조"
    )
    sup_contact_id: int | None = Field(
        None, description="전역/노드 담당자 마스터(sup_contacts.id) 참조"
    )


class SupDetailResponse(BaseModel):
    """상세 조회. `product_variant_id` 쿼리 시 월별 저장 데이터 필드가 채워짐."""

    project_id: int
    product_id: int
    supplier_id: int
    reporting_year: int
    reporting_month: int
    readonly_identity: SupReadonlyTabsPayload
    editable_hint: SupEditablePayload | None = None
    delivered_row: dict[str, Any] | None = Field(
        default=None, description="납품 제품(첫 행, 있으면)"
    )
    material_rows: list[dict[str, Any]] = Field(default_factory=list)
    energy_rows: list[dict[str, Any]] = Field(default_factory=list)
    transport_rows: list[dict[str, Any]] = Field(default_factory=list)


class SupSaveDeliveredAndActivitiesRequest(BaseModel):
    """협력사 저장(8번) — 검증 후 sup_* 반영. 상위 전송은 PCF 앱에서."""

    product_variant_id: int = Field(..., description="제품 변형(BOM 단위) — 차수 판별용")
    delivered: SupEditablePayload | None = None
    material_rows: list[dict[str, Any]] = Field(
        default_factory=list, description="자재 정보 탭 행"
    )
    energy_rows: list[dict[str, Any]] = Field(
        default_factory=list, description="에너지 정보 탭 행"
    )
    transport_rows: list[dict[str, Any]] = Field(
        default_factory=list, description="운송 정보 탭 행"
    )
    confirm_outlier_ack: bool = Field(
        default=False,
        description="이상치(노란) 경고 후 재저장 시 True",
    )


class SupSaveResponse(BaseModel):
    saved: bool
    red_flags: list[dict[str, Any]] = Field(default_factory=list)
    outlier_review_phase: str = Field(
        default="none",
        description="none | before_outlier | after_outlier (원청과 동일)",
    )
    yellow_warnings: list[dict[str, Any]] = Field(default_factory=list)
    message: str = ""


class SupUpstreamVisibleResponse(BaseModel):
    """상위 차사·원청(ESG)이 전송 완료 하위 데이터를 열람할 때."""

    project_id: int
    product_id: int
    child_supplier_id: int
    reporting_year: int
    reporting_month: int
    sup_submission_status: str | None = Field(
        None,
        description="sup_data_submissions.status",
    )
    share_status: str | None = None
    delivered_products: list[dict[str, Any]] = Field(default_factory=list)
    material_infos: list[dict[str, Any]] = Field(default_factory=list)
    energy_infos: list[dict[str, Any]] = Field(default_factory=list)
    transport_infos: list[dict[str, Any]] = Field(default_factory=list)
