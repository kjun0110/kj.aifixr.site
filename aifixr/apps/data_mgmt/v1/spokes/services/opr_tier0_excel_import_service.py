"""Tier0 export와 동일한 xlsx를 파싱해 미리보기 DTO로 만듭니다(DB 없음)."""

from __future__ import annotations

from typing import Any

from aifixr.apps.data_mgmt.v1.models.transfers.opr_tier0_factory import (
    OprTier0EnergyRowDto,
    OprTier0ImportPreviewResponse,
    OprTier0MaterialRowDto,
    OprTier0ProductionRowDto,
    OprTier0TransportRowDto,
    OprTier0WorkplaceContactRowDto,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_tier0_excel_layout import (
    HEADERS_ENERGY,
    HEADERS_MATERIAL,
    HEADERS_PRODUCTION,
    HEADERS_PRODUCTION_LEGACY,
    HEADERS_PRODUCTION_LEGACY_NO_DEFECTIVE,
    SUP_HEADERS_PRODUCTION,
    SUP_HEADERS_PRODUCTION_LEGACY,
    SUP_HEADERS_MATERIAL,
    SUP_HEADERS_ENERGY,
    HEADERS_TRANSPORT,
    SUP_HEADERS_TRANSPORT,
    HEADERS_TRANSPORT_LEGACY,
    HEADERS_WORKPLACE_CONTACT,
    TIER0_EDITABLE_TAB_IDS,
    tab_id_for_sheet_title,
)


def _cell_str(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        if v == int(v):
            return str(int(v))
        return str(v).strip()
    if isinstance(v, int):
        return str(v)
    return str(v).strip()


def _row_values(row: tuple[Any, ...], n: int) -> list[str]:
    out: list[str] = []
    for i in range(n):
        out.append(_cell_str(row[i]) if i < len(row) else "")
    return out


def _is_empty_row(vals: list[str]) -> bool:
    return not any(x.strip() for x in vals)


def _headers_match(actual: list[str], expected: tuple[str, ...]) -> bool:
    if len(actual) < len(expected):
        return False
    for i, h in enumerate(expected):
        if (actual[i] or "").strip() != h:
            return False
    return True


def parse_tier0_import_xlsx_bytes(data: bytes) -> OprTier0ImportPreviewResponse:
    try:
        from io import BytesIO

        from openpyxl import load_workbook
    except ImportError as e:
        raise RuntimeError("openpyxl 패키지가 필요합니다.") from e

    warnings: list[str] = []
    contacts: list[OprTier0WorkplaceContactRowDto] = []
    materials: list[OprTier0MaterialRowDto] = []
    energy: list[OprTier0EnergyRowDto] = []
    production: list[OprTier0ProductionRowDto] = []
    transport: list[OprTier0TransportRowDto] = []

    bio = BytesIO(data)
    wb = load_workbook(bio, read_only=True, data_only=True)

    for ws in wb.worksheets:
        tid = tab_id_for_sheet_title(ws.title)
        if tid is None or tid not in TIER0_EDITABLE_TAB_IDS:
            continue

        rows_iter = ws.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            warnings.append(f"시트 '{ws.title}': 빈 시트입니다.")
            continue

        header_vals = _row_values(tuple(header_row), 32)

        if tid == 4:
            if not _headers_match(header_vals, HEADERS_WORKPLACE_CONTACT):
                warnings.append(
                    f"시트 '{ws.title}': 헤더가 예상과 다릅니다. 건너뜁니다."
                )
                continue
            for row in rows_iter:
                t = tuple(row)
                vals = _row_values(t, len(HEADERS_WORKPLACE_CONTACT))
                if _is_empty_row(vals):
                    continue
                contacts.append(
                    OprTier0WorkplaceContactRowDto(
                        site_name=vals[0],
                        department=vals[1],
                        position=vals[2],
                        job_title=vals[3],
                        name=vals[4],
                        email=vals[5],
                        phone=vals[6],
                    )
                )
        elif tid == 5:
            if _headers_match(header_vals, HEADERS_MATERIAL):
                material_mode = "default"
            elif _headers_match(header_vals, SUP_HEADERS_MATERIAL):
                material_mode = "supplier"
            else:
                warnings.append(
                    f"시트 '{ws.title}': 헤더가 예상과 다릅니다. 건너뜁니다."
                )
                continue
            for row in rows_iter:
                t = tuple(row)
                vals = _row_values(
                    t,
                    len(HEADERS_MATERIAL)
                    if material_mode == "default"
                    else len(SUP_HEADERS_MATERIAL),
                )
                if _is_empty_row(vals):
                    continue
                if material_mode == "supplier":
                    materials.append(
                        OprTier0MaterialRowDto(
                            detail_product_name=vals[0],
                            process_name="",
                            input_material_name=vals[1],
                            input_amount=vals[2],
                            input_amount_unit=vals[3],
                            material_emission_factor=vals[4],
                            material_emission_factor_unit=vals[5],
                            mineral_type=vals[6],
                            mineral_amount=vals[7],
                            mineral_amount_unit=vals[8],
                            mineral_origin=vals[9],
                            mineral_emission_factor=vals[10],
                            mineral_emission_factor_unit=vals[11],
                        )
                    )
                else:
                    materials.append(
                        OprTier0MaterialRowDto(
                            detail_product_name=vals[0],
                            process_name=vals[1],
                            input_material_name=vals[2],
                            input_amount=vals[3],
                            input_amount_unit=vals[4],
                            material_emission_factor=vals[5],
                            material_emission_factor_unit=vals[6],
                            mineral_type=vals[7],
                            mineral_amount=vals[8],
                            mineral_amount_unit=vals[9],
                            mineral_origin=vals[10],
                            mineral_emission_factor=vals[11],
                            mineral_emission_factor_unit=vals[12],
                        )
                    )
        elif tid == 6:
            if _headers_match(header_vals, HEADERS_ENERGY):
                energy_mode = "default"
            elif _headers_match(header_vals, SUP_HEADERS_ENERGY):
                energy_mode = "supplier"
            else:
                warnings.append(
                    f"시트 '{ws.title}': 헤더가 예상과 다릅니다. 건너뜁니다."
                )
                continue
            for row in rows_iter:
                t = tuple(row)
                vals = _row_values(
                    t,
                    len(HEADERS_ENERGY)
                    if energy_mode == "default"
                    else len(SUP_HEADERS_ENERGY),
                )
                if _is_empty_row(vals):
                    continue
                if energy_mode == "supplier":
                    energy.append(
                        OprTier0EnergyRowDto(
                            detail_product_name=vals[0],
                            process_name="",
                            energy_type=vals[1],
                            energy_usage=vals[2],
                            energy_unit=vals[3],
                            energy_emission_factor=vals[4],
                            energy_emission_factor_unit=vals[5],
                        )
                    )
                else:
                    energy.append(
                        OprTier0EnergyRowDto(
                            detail_product_name=vals[0],
                            process_name=vals[1],
                            energy_type=vals[2],
                            energy_usage=vals[3],
                            energy_unit=vals[4],
                            energy_emission_factor=vals[5],
                            energy_emission_factor_unit=vals[6],
                        )
                    )
        elif tid == 7:
            if _headers_match(header_vals, HEADERS_PRODUCTION):
                production_mode = "new"
            elif _headers_match(header_vals, SUP_HEADERS_PRODUCTION) or _headers_match(
                header_vals, SUP_HEADERS_PRODUCTION_LEGACY
            ):
                production_mode = "supplier_new"
            elif _headers_match(header_vals, HEADERS_PRODUCTION_LEGACY):
                production_mode = "legacy_with_defective"
            elif _headers_match(header_vals, HEADERS_PRODUCTION_LEGACY_NO_DEFECTIVE):
                production_mode = "legacy_no_defective"
            else:
                warnings.append(
                    f"시트 '{ws.title}': 헤더가 예상과 다릅니다. 건너뜁니다."
                )
                continue
            for row in rows_iter:
                t = tuple(row)
                if production_mode == "legacy_no_defective":
                    vals = _row_values(t, len(HEADERS_PRODUCTION_LEGACY_NO_DEFECTIVE))
                    if _is_empty_row(vals):
                        continue
                    production.append(
                        OprTier0ProductionRowDto(
                            detail_product_name=vals[0],
                            site_name=vals[1],
                            production_qty=vals[2],
                            production_qty_unit=vals[3] or "EA",
                            product_unit_capacity_kg="",
                            defective_qty="",
                            waste_qty=vals[4],
                            waste_qty_unit=vals[5],
                            waste_emission_factor=vals[6],
                            waste_emission_factor_unit=vals[7],
                        )
                    )
                elif production_mode == "legacy_with_defective":
                    vals = _row_values(t, len(HEADERS_PRODUCTION_LEGACY))
                    if _is_empty_row(vals):
                        continue
                    production.append(
                        OprTier0ProductionRowDto(
                            detail_product_name=vals[0],
                            site_name=vals[1],
                            production_qty=vals[2],
                            production_qty_unit=vals[3] or "EA",
                            product_unit_capacity_kg="",
                            defective_qty=vals[4],
                            waste_qty=vals[5],
                            waste_qty_unit=vals[6],
                            waste_emission_factor=vals[7],
                            waste_emission_factor_unit=vals[8],
                        )
                    )
                elif production_mode == "supplier_new":
                    vals = _row_values(t, len(SUP_HEADERS_PRODUCTION))
                    if _is_empty_row(vals):
                        continue
                    production.append(
                        OprTier0ProductionRowDto(
                            detail_product_name=vals[0],
                            site_name="",
                            delivery_day=(vals[1] or "").strip(),
                            production_qty=vals[2],
                            production_qty_unit=vals[3] or "EA",
                            product_unit_capacity_kg=vals[4],
                            defective_qty=vals[5],
                            waste_qty=vals[6],
                            waste_qty_unit=vals[7],
                            waste_emission_factor=vals[8],
                            waste_emission_factor_unit=vals[9],
                        )
                    )
                else:
                    vals = _row_values(t, len(HEADERS_PRODUCTION))
                    if _is_empty_row(vals):
                        continue
                    production.append(
                        OprTier0ProductionRowDto(
                            detail_product_name=vals[0],
                            site_name=vals[1],
                            production_qty=vals[2],
                            production_qty_unit=vals[3] or "EA",
                            product_unit_capacity_kg=vals[4],
                            defective_qty=vals[5],
                            waste_qty=vals[6],
                            waste_qty_unit=vals[7],
                            waste_emission_factor=vals[8],
                            waste_emission_factor_unit=vals[9],
                        )
                    )
        elif tid == 9:
            if _headers_match(header_vals, HEADERS_TRANSPORT) or _headers_match(
                header_vals, SUP_HEADERS_TRANSPORT
            ):
                tr_legacy = False
            elif _headers_match(header_vals, HEADERS_TRANSPORT_LEGACY):
                tr_legacy = True
            else:
                warnings.append(
                    f"시트 '{ws.title}': 헤더가 예상과 다릅니다. 건너뜁니다."
                )
                continue
            for row in rows_iter:
                t = tuple(row)
                if tr_legacy:
                    vals = _row_values(t, len(HEADERS_TRANSPORT_LEGACY))
                    if _is_empty_row(vals):
                        continue
                    transport.append(
                        OprTier0TransportRowDto(
                            detail_product_name=vals[0],
                            origin_country=vals[1],
                            origin_address_detail=vals[2],
                            destination_country=vals[3],
                            destination_address_detail=vals[4],
                            transport_mode=vals[5],
                            transport_fuel_type="",
                            transport_fuel_qty="",
                            transport_fuel_qty_unit="",
                            transport_qty=vals[6],
                            transport_qty_unit=vals[7],
                            transport_emission_factor=vals[8],
                            transport_emission_factor_unit=vals[9],
                        )
                    )
                else:
                    vals = _row_values(t, len(HEADERS_TRANSPORT))
                    if _is_empty_row(vals):
                        continue
                    transport.append(
                        OprTier0TransportRowDto(
                            detail_product_name=vals[0],
                            origin_country=vals[1],
                            origin_address_detail=vals[2],
                            destination_country=vals[3],
                            destination_address_detail=vals[4],
                            transport_mode=vals[5],
                            transport_fuel_type=vals[6],
                            transport_fuel_qty=vals[7],
                            transport_fuel_qty_unit=vals[8],
                            transport_qty=vals[9],
                            transport_qty_unit=vals[10],
                            transport_emission_factor=vals[11],
                            transport_emission_factor_unit=vals[12],
                        )
                    )

    wb.close()
    return OprTier0ImportPreviewResponse(
        warnings=warnings,
        workplace_contacts=contacts,
        materials=materials,
        energy_rows=energy,
        production_rows=production,
        transport_rows=transport,
    )
