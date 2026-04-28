"""참조 탄소발자국 계수 API DTO."""
from __future__ import annotations

from pydantic import BaseModel, Field


class RefEprCo2eFactorItem(BaseModel):
    id: int
    dataset_key: str
    major_category: str
    sub_category: str
    item_name: str
    activity_unit: str
    co2e_factor: str = Field(description="Decimal 문자열")


class RefEprCo2eFactorListResponse(BaseModel):
    items: list[RefEprCo2eFactorItem]
    total: int


class RefEprCo2eDatasetItem(BaseModel):
    dataset_key: str
    row_count: int


class RefEprCo2eDatasetListResponse(BaseModel):
    items: list[RefEprCo2eDatasetItem]
    default_dataset_key: str | None = None
