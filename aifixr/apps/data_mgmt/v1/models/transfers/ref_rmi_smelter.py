"""RMI 스멜터 참조 API DTO."""
from __future__ import annotations

from pydantic import BaseModel


class RefRmiSmelterItem(BaseModel):
    id: int
    report_type: str
    metal: str
    smelter_reference: str
    standard_smelter_name: str
    country: str
    smelter_id: str
    city: str
    state_province: str


class RefRmiSmelterListResponse(BaseModel):
    items: list[RefRmiSmelterItem]
    total: int
