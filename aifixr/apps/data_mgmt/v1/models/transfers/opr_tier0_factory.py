"""Tier0 공장 입력 탭(4~7) — 엑셀 미리보기·조회·저장 DTO."""

from __future__ import annotations

from pydantic import BaseModel, Field


class OprTier0WorkplaceContactRowDto(BaseModel):
    site_name: str = Field("", description="사업장명(export 열)")
    department: str = ""
    position: str = Field("", description="직급(export); UI 직급·직책 합칠 때 상위")
    job_title: str = Field("", description="직책(export)")
    name: str = ""
    email: str = ""
    phone: str = ""


class OprTier0MaterialRowDto(BaseModel):
    detail_product_name: str = ""
    process_name: str = ""
    input_material_name: str = ""
    input_amount: str = ""
    input_amount_unit: str = ""
    material_emission_factor: str = ""
    material_emission_factor_unit: str = ""
    mineral_type: str = ""
    mineral_amount: str = ""
    mineral_amount_unit: str = ""
    mineral_origin: str = ""
    mineral_emission_factor: str = ""
    mineral_emission_factor_unit: str = ""


class OprTier0EnergyRowDto(BaseModel):
    detail_product_name: str = ""
    process_name: str = ""
    energy_type: str = ""
    energy_usage: str = ""
    energy_unit: str = ""
    energy_emission_factor: str = ""
    energy_emission_factor_unit: str = ""


class OprTier0ProductionRowDto(BaseModel):
    detail_product_name: str = ""
    site_name: str = ""
    delivery_day: str = Field(
        "",
        description="협력사 생산 시트 납품일 열: 해당 조회 월의 일(1~31) 문자열",
    )
    production_qty: str = ""
    production_qty_unit: str = Field("EA", description="Tier0 생산량 단위 고정")
    product_unit_capacity_kg: str = ""
    # 하위호환: 프론트/게이트웨이 경로에서 camelCase가 들어와도 수신
    productUnitCapacityKg: str = ""
    defective_qty: str = ""
    waste_qty: str = ""
    waste_qty_unit: str = ""
    waste_emission_factor: str = ""
    waste_emission_factor_unit: str = ""


class OprTier0TransportRowDto(BaseModel):
    detail_product_name: str = ""
    origin_country: str = ""
    origin_address_detail: str = ""
    destination_country: str = ""
    destination_address_detail: str = ""
    transport_mode: str = ""
    transport_fuel_type: str = ""
    transport_fuel_qty: str = ""
    transport_fuel_qty_unit: str = ""
    transport_qty: str = ""
    transport_qty_unit: str = ""
    transport_emission_factor: str = ""
    transport_emission_factor_unit: str = ""


class OprTier0ImportPreviewResponse(BaseModel):
    """엑셀 파싱만(DB 미반영). 다운로드 파일과 동일 레이아웃(시트 4~7)."""

    warnings: list[str] = Field(default_factory=list)
    workplace_contacts: list[OprTier0WorkplaceContactRowDto] = Field(default_factory=list)
    materials: list[OprTier0MaterialRowDto] = Field(default_factory=list)
    energy_rows: list[OprTier0EnergyRowDto] = Field(default_factory=list)
    production_rows: list[OprTier0ProductionRowDto] = Field(default_factory=list)
    transport_rows: list[OprTier0TransportRowDto] = Field(default_factory=list)


class OprTier0FactoryDataResponse(OprTier0ImportPreviewResponse):
    """DB에서 조회한 동일 구조."""

    pass


class OprTier0FactoryDataSaveRequest(BaseModel):
    workplace_contacts: list[OprTier0WorkplaceContactRowDto] = Field(default_factory=list)
    materials: list[OprTier0MaterialRowDto] = Field(default_factory=list)
    energy_rows: list[OprTier0EnergyRowDto] = Field(default_factory=list)
    production_rows: list[OprTier0ProductionRowDto] = Field(default_factory=list)
    transport_rows: list[OprTier0TransportRowDto] = Field(default_factory=list)


class OprTier0FactoryDataSaveResponse(BaseModel):
    saved: bool = True
    message: str = "저장되었습니다."
    warnings: list[str] = Field(default_factory=list)
