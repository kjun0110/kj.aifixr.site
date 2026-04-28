"""공급 계약 API 응답·요청 DTO."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class OprSupplyContractItem(BaseModel):
    """원청–1차 공급 계약 한 건 (조회)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    product_variant_id: int
    tier1_supplier_id: int
    supplied_item_name: str
    supplied_item_code: str | None
    contract_start: date
    contract_end: date
    monthly_planned_qty: Decimal
    unit: str | None
