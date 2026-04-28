from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class DataRequestCreateBody(BaseModel):
    project_id: int = Field(..., ge=1)
    product_id: int = Field(..., ge=1)
    product_variant_id: int = Field(..., ge=1)
    reporting_year: int = Field(..., ge=2000, le=2100)
    reporting_month: int = Field(..., ge=1, le=12)
    requester_supply_chain_node_id: int | None = Field(default=None, ge=1)
    requested_by_user_id: int | None = Field(default=None, ge=1)
    request_mode: str = Field(default="chain", description="chain | direct")
    message: str | None = None
    due_date: date | None = None
    target_supply_chain_node_ids: list[int] = Field(default_factory=list, min_length=1)


class DataRequestCreateResponse(BaseModel):
    request_id: int
    status: str
    target_count: int
    message: str


class DataRequestTargetCompleteBody(BaseModel):
    response_message: str | None = None
    sup_data_submission_id: int | None = Field(default=None, ge=1)
    pcf_calculation_run_id: int | None = Field(default=None, ge=1)
    pcf_product_result_id: int | None = Field(default=None, ge=1)


class DataRequestTargetCompleteResponse(BaseModel):
    target_id: int
    target_status: str
    request_id: int
    request_status: str
    completed_at: datetime


class DataRequestTargetNavigationResponse(BaseModel):
    """알림(data_request_target) 수신자 → 해당 연·월 데이터 관리 화면으로 이동할 때 사용."""

    project_id: int
    product_id: int
    product_variant_id: int
    reporting_year: int
    reporting_month: int
    target_supply_chain_node_id: int
