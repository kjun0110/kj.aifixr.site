"""
원청(OPR) 데이터 관리 — 요청/응답 DTO.
게이트웨이 → 라우터 → 오케스트레이터 → 서비스 간 이동.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aifixr.apps.data_mgmt.v1.models.enums import OprOutlierReviewPhase


class OprQueryRequest(BaseModel):
    """조회 조건 (1·4번 화면). 제품 변형 미선택 시 기간 필수(1번).

    스코프: ``cust_branch_id``(단일 지사)와 ``opr_customer_id``(고객사 전체 지사) 중 하나만 지정.
    """

    cust_branch_id: int | None = Field(
        None,
        ge=1,
        description="고객사 지사 ID (opr_cust_branches.id). 단일 지사 조회 시 사용.",
    )
    opr_customer_id: int | None = Field(
        None,
        ge=1,
        description="고객사 ID (opr_customers.id). 지정 시 소속 모든 지사·프로젝트를 합쳐 조회.",
    )
    product_id: int | None = Field(
        None, description="제품 필터 (없으면 지사 프로젝트 내 전체 제품)"
    )
    product_variant_id: int | None = Field(
        None, description="제품 변형; 있으면 BOM·프로젝트기간 자동, 수동 기간 비활성"
    )
    period_start: date | None = Field(
        None, description="조회 시작일 (제품 변형 미선택 시 필수)"
    )
    period_end: date | None = Field(
        None, description="조회 종료일 (제품 변형 미선택 시 필수)"
    )
    selected_months: list[list[int]] | None = Field(
        None,
        description="[[연, 월], ...] JSON 배열; 제품 변형 선택 시 월 선택. None이면 프로젝트기간∩수동기간 전체",
    )

    @model_validator(mode="after")
    def _exactly_one_scope(self) -> OprQueryRequest:
        bid = self.cust_branch_id
        cid = self.opr_customer_id
        if (bid is None) == (cid is None):
            raise ValueError(
                "cust_branch_id와 opr_customer_id 중 정확히 하나를 지정해야 합니다."
            )
        return self


class BomAndPeriodBrief(BaseModel):
    bom_code: str | None = None
    project_start: date
    project_end: date


class OprAnchorCompanyResponse(BaseModel):
    """본법인(124-81-50000) opr_company_orgs 마스터 — Tier 0 상세 등."""

    company_name: str | None = None
    business_reg_no: str | None = None
    country: str | None = None
    address: str | None = None
    duns_number: str | None = None
    tax_id: str | None = None
    website_url: str | None = None
    rep_name: str | None = None
    rep_email: str | None = None
    rep_contact: str | None = None


class OprTier0WorkplaceRow(BaseModel):
    """본법인(opr_company_orgs) × 제품(opr_products) 스코프 사업장 1건."""

    workplace_name: str
    business_reg_no: str | None = None
    workplace_no: str | None = None
    country: str | None = None
    address: str | None = None
    rep_name: str | None = None
    rep_email: str | None = None
    rep_contact: str | None = None


class OprTier0EquipmentRow(BaseModel):
    """본법인 사업장(opr_workplaces)에 연결된 설비 1건."""

    workplace_name: str
    equipment_type: str | None = None
    process_name: str | None = None
    equipment_name: str
    equipment_no: str


class OprTier0RowContextResponse(BaseModel):
    """데이터뷰 카드(`card-{cust_branch_id}-{product_variant_id}-{idx}-{YYYY-MM}-tier0`) 상단·사업장 표시용."""

    opr_customer_id: int
    customer_name: str
    cust_branch_id: int
    branch_name: str
    project_id: int
    project_name: str = Field(
        ...,
        description="opr_projects.name — 엑셀 파일명·표시용",
    )
    product_id: int
    product_name: str
    product_variant_id: int
    product_variant_name: str
    product_variant_code: str | None = None
    bom_code: str | None = None
    project_start: date
    project_end: date
    workplaces: list[OprTier0WorkplaceRow]
    equipments: list[OprTier0EquipmentRow] = Field(
        default_factory=list,
        description="opr_equipments — 본법인×제품 사업장 소속",
    )
    tier1_contract_supplied_item_names: list[str] = Field(
        default_factory=list,
        description=(
            "opr_supply_contracts: 해당 프로젝트·세부제품의 원청–1차 계약 공급 품목명 "
            "(supplied_item_name) 중복 제거·정렬"
        ),
    )


class OprProductVariantResultItem(BaseModel):
    """조회 결과 탭 1개 (제품 변형 단위)."""

    product_variant_id: int
    product_variant_name: str
    product_variant_code: str | None = None
    product_id: int
    product_name: str
    bom_code: str | None = None
    month_count: int = Field(..., description="선택된 기간 내 월 수")
    cust_branch_id: int = Field(..., description="해당 변형이 속한 지사 ID")
    project_id: int = Field(..., description="해당 변형이 속한 프로젝트 ID")


class OprQueryResponse(BaseModel):
    project_id: int | None = Field(
        None, description="단일 지사 조회 시 프로젝트 ID; 고객사 전체 조회 시 None"
    )
    cust_branch_id: int | None = Field(
        None, description="단일 지사 조회 시 지사 ID; 고객사 전체 조회 시 None"
    )
    opr_customer_id: int | None = Field(
        None, description="고객사 전체 조회 시에만 설정"
    )
    product_variants: list[OprProductVariantResultItem]
    summary_text: str = Field(
        default="",
        description="예: N개 제품 변형 / M개 월",
    )


class OprMonthlyTierRow(BaseModel):
    """월별 조회 테이블 행 (2·4번). Tier0 원청 + 협력사 노드."""

    tier: int
    tier_label: str = Field(default="", description="표시용 예: Tier 0")
    company_name: str
    country: str | None = None
    company_type: str | None = None
    delivery_qty: str | None = None
    product_type: str | None = None
    pcf_result_kg_co2e: str | None = None
    own_total_co2e_kg: float | None = Field(
        None,
        description=(
            "자사 구간 총배출(kg CO2e). 기본은 부분산정(partial); "
            "직하위 협력사가 없는 리프 노드는 부분 행이 없을 수 있어 최종산정(final)만 사용"
        ),
    )
    own_pcf_per_kg_co2e: float | None = Field(
        None,
        description="제품 1kg당 배출(kgCO2e/kg); 위와 동일한 산정 유형 스냅샷",
    )
    upstream_pcf_shared: bool | None = Field(
        None,
        description="해당 월 하위→상위 PCF 공유가 SHARED 인지(pcf_upstream_shares, 협력사 행)",
    )
    status_code: str = Field(default="ok", description="UI 배지 코드")
    status_message: str | None = None
    detail_key: str | None = Field(None, description="상세보기 스코프 키(내부)")


class OprMonthlyOverviewResponse(BaseModel):
    product_variant_id: int
    reporting_year: int
    reporting_month: int
    rows: list[OprMonthlyTierRow]
    outlier_review_phase: str = OprOutlierReviewPhase.NONE.value


class OprPcfReadinessResponse(BaseModel):
    """PCF 산정 화면 — 자사 입력·협력사 제출 집계(월·세부제품 스코프)."""

    product_variant_id: int
    reporting_year: int
    reporting_month: int
    cust_branch_id: int = Field(..., description="요청 지사 ID")
    operator_data_ready: bool = Field(
        ...,
        description="Tier0(자재·에너지·생산) 또는 공정활동 행이 하나라도 있으면 True",
    )
    operator_tier0_rows: bool = Field(..., description="Tier0 스코프에 입력 행 존재")
    operator_process_activity_rows: bool = Field(..., description="공정활동 행 존재")
    supplier_total: int = Field(
        ...,
        ge=0,
        description="초대·가입 후 원청 승인(approved) 완료된 하위 협력사 노드 수",
    )
    supplier_submitted: int = Field(
        ...,
        ge=0,
        description="해당 월에 제출·승인 완료(sup_data_submissions)인 노드 수",
    )
    all_suppliers_submitted: bool = Field(
        ...,
        description="협력사가 없거나 모두 제출·승인 완료",
    )


class OprProcessActivityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    process_name: str | None = None
    input_material_category: str | None = None
    input_material_name: str | None = None
    input_material_qty: str | None = None
    input_qty_unit: str | None = None
    material_recycling_rate: str | None = None
    input_energy_type: str | None = None
    energy_usage: str | None = None
    energy_unit: str | None = None
    transport_type: str | None = None
    transport_means: str | None = None
    product_std_weight: str | None = None
    net_weight_actual: str | None = None
    output_good_qty: str | None = None
    loss_scrap_qty: str | None = None
    output_waste: str | None = None
    emission_factor_id: str | None = None


class OprProcessActivityListResponse(BaseModel):
    project_id: int
    product_id: int
    reporting_year: int
    reporting_month: int
    team_readonly: bool = Field(
        ...,
        description="구매(purchase) True면 공정활동은 열람만",
    )
    outlier_review_phase: str
    activities: list[OprProcessActivityItem]


class OprProcessActivitySaveRequest(BaseModel):
    """공정활동 일괄 저장 (3번)."""

    activities: list[OprProcessActivityItem] = Field(default_factory=list)
    confirm_outlier_ack: bool = Field(
        default=False,
        description="이상치(노란) 경고 후 재저장 시 True",
    )


class ValidationFlag(BaseModel):
    code: str
    message: str
    row_index: int | None = None


class OprProcessActivitySaveResponse(BaseModel):
    saved: bool
    outlier_review_phase: str
    red_flags: list[ValidationFlag] = Field(default_factory=list)
    yellow_warnings: list[ValidationFlag] = Field(default_factory=list)
    message: str = ""


class OprExportMeta(BaseModel):
    """CSV/XLSX보내기 공통 메타."""

    file_stem: str = "opr_data_mgmt_export"
