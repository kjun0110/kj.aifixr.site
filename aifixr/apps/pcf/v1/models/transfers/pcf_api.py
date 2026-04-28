"""PCF API DTO (transfers)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


class BomNodeItem(BaseModel):
    id: int
    product_variant_id: int
    supplier_id: int
    supplier_name: str | None = None
    tier: int
    parent_supply_chain_node_id: int | None = None
    status: str


class BomPreviewOut(BaseModel):
    product_variant_id: int
    product_variant_name: str
    product_variant_code: str | None = None
    bom_id: int | None = None
    bom_code: str | None = None
    material_summary: str | None = Field(
        None,
        description="UI용 요약 (예: 자재 N개, 매칭률 — 실제는 BOM 품목 연동 후)",
    )
    nodes: list[BomNodeItem]


class ReadinessSupplierItem(BaseModel):
    supplier_id: int
    supplier_name: str | None = None
    supply_chain_node_id: int
    sup_submission_status: str | None = Field(
        None,
        description="sup_data_submissions.status (참고용; 준비도 ready 는 원청→1차 전송 완료 여부)",
    )
    ready: bool = Field(..., description="해당 1차 노드가 원청으로 PCF 전송(shared) 완료")


class PcfReadinessOprOut(BaseModel):
    scope: str = "opr_esg"
    project_id: int
    product_id: int
    product_variant_id: int
    reporting_year: int
    reporting_month: int
    tier1_supplier_total: int
    tier1_transfer_complete_count: int = Field(
        ...,
        description="1차 노드 중 원청으로 전송(pcf_upstream_shares SHARED·parent NULL) 완료 수",
    )
    all_tier1_transferred_to_opr: bool = Field(
        ...,
        description="모든 1차 노드가 원청으로 전송 완료",
    )
    can_run_calculation: bool
    data_coverage_pct: float = Field(..., description="1차 전송 완료 비율(%) 근사")
    avg_dqr: float = Field(..., description="플레이스홀더 품질지수")
    suppliers: list[ReadinessSupplierItem]


class ChildShareItem(BaseModel):
    child_supply_chain_node_id: int
    supplier_id: int
    supplier_name: str | None = None
    share_status: str
    ready: bool


class PcfReadinessSupplierOut(BaseModel):
    scope: str = "supplier"
    project_id: int
    product_id: int
    product_variant_id: int
    supply_chain_node_id: int
    reporting_year: int
    reporting_month: int
    sup_submission_status: str | None = Field(
        None,
        description="sup_data_submissions.status (draft/submitted 등)",
    )
    own_pcf_input_ready: bool = Field(
        ...,
        description="자사 저장·이상치 단계 완료(after_outlier) — PCF 산정 입력 준비됨",
    )
    child_total: int
    child_shared_count: int
    all_children_shared: bool
    has_pcf_result: bool
    can_run_calculation: bool
    data_coverage_pct: float
    avg_dqr: float
    children: list[ChildShareItem]


class PcfRunExecuteIn(BaseModel):
    project_id: int
    product_id: int | None = Field(
        default=None,
        description="선택. supply_chain_node_id만 있으면 노드에서 유도",
    )
    product_variant_id: int | None = Field(
        default=None,
        description="선택. supply_chain_node_id만 있으면 노드에서 유도",
    )
    reporting_year: int = Field(..., ge=2000, le=2100)
    reporting_month: int = Field(..., ge=1, le=12)
    calculation_mode: str = Field(
        default="final",
        description="partial | final",
    )
    supply_chain_node_id: int | None = Field(
        default=None,
        description="본인 공급망 노드 ID — 있으면 제품·세부제품 없이 산정 가능",
    )

    @model_validator(mode="after")
    def _product_or_node(self) -> PcfRunExecuteIn:
        if self.supply_chain_node_id is not None:
            return self
        if self.product_id is None or self.product_variant_id is None:
            raise ValueError(
                "supply_chain_node_id가 없으면 product_id와 product_variant_id가 필요합니다."
            )
        return self


class PcfScopeEmissionItem(BaseModel):
    scope: str = Field(
        ...,
        description="material | mineral | energy | waste | transport",
    )
    co2e_kg: float | None = Field(None, description="기능단위당 CO2e (kg)")


class PcfRunListItem(BaseModel):
    id: int
    display_id: str
    project_id: int
    product_id: int
    product_name: str | None = None
    product_variant_id: int | None = None
    bom_label: str | None = None
    reporting_year: int
    reporting_month: int
    run_kind: str
    status: str
    subject_supply_chain_node_id: int | None = None
    data_coverage_pct: float | None = None
    total_co2e_kg: float | None = None
    pcf_per_declared_unit_kg: float | None = None
    pcf_per_product_mass_kg: float | None = None
    triggered_by_user_id: int | None = None
    executed_by_name: str | None = None
    scopes: list[PcfScopeEmissionItem] = Field(
        default_factory=list,
        description="해당 실행의 첫 제품 결과 분야별 배출(있을 때)",
    )
    created_at: datetime | None = None
    finished_at: datetime | None = None


class PcfLogisticsSegmentOut(BaseModel):
    sup_transport_info_id: int | None = Field(
        None,
        description="협력사 운송 행 ID; 원청 구간이면 null",
    )
    opr_transport_info_id: int | None = Field(
        None,
        description="원청 운송 행 ID; 협력사 구간이면 null",
    )
    product_name: str | None = None
    co2e_kg: float | None = None
    distance_km: float | None = None
    cargo_tonnes: float | None = None
    co2e_calculation_method: str | None = None
    data_source: str | None = None


class PcfLogisticsSegmentsOut(BaseModel):
    supply_chain_node_id: int
    reporting_year: int
    reporting_month: int
    segments: list[PcfLogisticsSegmentOut] = Field(default_factory=list)
    logistics_total_co2e_kg: float = Field(
        0.0,
        description="해당 노드·연월 구간 배출 합계(kg CO2e)",
    )


class PcfRunExecuteOut(BaseModel):
    calculation_run_id: int
    display_id: str
    status: str
    total_co2e_kg: float | None = None
    pcf_per_declared_unit_kg: float | None = Field(
        None,
        description="제품 1단위 기준 PCF (kgCO2e/declared unit)",
    )
    pcf_per_product_mass_kg: float | None = Field(
        None,
        description="kg 기준 PCF (kgCO2e/kg)",
    )
    executed_by_name: str | None = Field(
        None,
        description="산정 실행자 표시명",
    )
    product_result_id: int | None = Field(
        None,
        description="저장된 pcf_product_results.id",
    )
    scopes: list[PcfScopeEmissionItem] = Field(
        default_factory=list,
        description="분야별 배출 스냅샷",
    )
    logistics_total_co2e_kg: float | None = Field(
        None,
        description="이번 실행에서 산정한 운송 구간 합계(kg); 운송 행 없으면 None",
    )
    logistics_segments: list[PcfLogisticsSegmentOut] = Field(default_factory=list)
    message: str | None = None
    opr_own_total_co2e_kg: float | None = Field(
        None,
        description=(
            "원청: 자사 구간 총배출(부분산정과 동일, kg CO2e). "
            "협력사: 해당 노드 자사 입력만의 스코프 합(직하위 반영 전, kg CO2e)."
        ),
    )
    opr_tier1_upstream_total_co2e_kg: float | None = Field(
        None,
        description=(
            "원청 최종 산정: 전송 완료된 1차 협력사 배출 합(kg CO2e). "
            "협력사 최종 산정: 직하위 노드에서 합산해 반영한 배출(kg CO2e); "
            "부분 산정·직하위 미반영 시 0. "
            "총배출 ≈ 자사(opr_own) + 본 필드(협력사 최종일 때)."
        ),
    )


class PcfRunDetailOut(BaseModel):
    """단일 산정 실행 상세(분야 분해 포함)."""

    id: int
    display_id: str
    project_id: int
    product_id: int
    product_name: str | None = None
    product_variant_id: int | None = None
    bom_label: str | None = None
    reporting_year: int
    reporting_month: int
    run_kind: str
    status: str
    subject_supply_chain_node_id: int | None = None
    product_result_id: int | None = None
    total_co2e_kg: float | None = None
    scopes: list[PcfScopeEmissionItem] = Field(default_factory=list)
    created_at: datetime | None = None
    finished_at: datetime | None = None


class TransferReadinessOut(BaseModel):
    project_id: int
    product_id: int
    product_variant_id: int
    supply_chain_node_id: int
    reporting_year: int
    reporting_month: int
    own_pcf_input_ready: bool = Field(
        ...,
        description="자사 after_outlier 등 PCF 산정·전송 전 입력 준비 완료",
    )
    all_children_transferred: bool = Field(
        ...,
        description="직접 하위 노드가 모두 직상위(자사)로 전송(shared) 완료",
    )
    child_total: int = Field(
        default=0,
        description="해당 공급망 노드의 직접 하위 협력사 총 수",
    )
    child_transferred_count: int = Field(
        default=0,
        description="직접 하위 협력사 중 전송(shared) 완료 수",
    )
    pcf_calculation_done: bool
    can_transfer: bool
    has_direct_request_pending: bool = Field(
        default=False,
        description="해당 월·노드로 수신된 미처리 direct 데이터요청 존재 여부",
    )
    direct_request_pending_count: int = Field(
        default=0,
        description="해당 월·노드 미처리 direct 데이터요청 건수",
    )
    already_transferred: bool = Field(
        default=False,
        description="해당 월에 직상위로 전송(shared) 완료한 상태인지 여부",
    )
    package_summary: list[str] = Field(
        default_factory=lambda: [
            "자사 입력 데이터",
            "하위 협력사 데이터",
            "PCF 산정 결과",
        ],
    )


class TransferShareIn(BaseModel):
    project_id: int
    product_id: int | None = Field(
        default=None,
        description="선택. supply_chain_node_id만 있으면 노드에서 유도",
    )
    product_variant_id: int | None = Field(
        default=None,
        description="선택. supply_chain_node_id만 있으면 노드에서 유도",
    )
    reporting_year: int
    reporting_month: int
    result_kind: str = Field(
        default="final",
        description="전송 결과 유형(partial | final)",
    )
    supply_chain_node_id: int | None = Field(
        default=None,
        description="전송 주체 공급망 노드 ID — 있으면 제품·세부제품 없이 전송 가능",
    )

    @model_validator(mode="after")
    def _product_or_node(self) -> TransferShareIn:
        if self.supply_chain_node_id is not None:
            return self
        if self.product_id is None or self.product_variant_id is None:
            raise ValueError(
                "supply_chain_node_id가 없으면 product_id와 product_variant_id가 필요합니다."
            )
        return self


class TransferShareOut(BaseModel):
    upstream_share_id: int
    status: str
    shared_at: datetime | None = None
    shared_result_kind: str | None = None
