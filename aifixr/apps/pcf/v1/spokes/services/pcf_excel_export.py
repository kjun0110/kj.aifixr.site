"""PCF 산정 이력 엑셀보내기 (openpyxl)."""
from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font

from aifixr.apps.pcf.v1.models.transfers.pcf_api import PcfRunListItem

_SCOPE_EXPORT_KEYS = ("material", "mineral", "energy", "waste", "transport")


def runs_to_workbook_bytes(runs: list[PcfRunListItem]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "PCF 이력"
    headers = [
        "PCF 계산 ID",
        "프로젝트",
        "제품",
        "BOM",
        "산정 기간",
        "데이터 커버리지(%)",
        "총 배출량(kg CO2e)",
        "자재(material)",
        "광물(mineral)",
        "에너지(energy)",
        "폐기물(waste)",
        "운송(transport)",
        "실행 종류",
        "상태",
        "노드 산정 시 노드 ID",
        "완료 시각",
    ]
    for col, h in enumerate(headers, start=1):
        c = ws.cell(row=1, column=col, value=h)
        c.font = Font(bold=True)
    for row_idx, r in enumerate(runs, start=2):
        period = f"{r.reporting_year}-{r.reporting_month:02d}"
        by_scope = {x.scope: x.co2e_kg for x in r.scopes}
        scope_cells = [by_scope.get(k, "") for k in _SCOPE_EXPORT_KEYS]
        row: list[Any] = [
            r.display_id,
            r.project_id,
            r.product_name or r.product_id,
            r.bom_label or "",
            period,
            r.data_coverage_pct if r.data_coverage_pct is not None else "",
            r.total_co2e_kg if r.total_co2e_kg is not None else "",
            *scope_cells,
            r.run_kind,
            r.status,
            r.subject_supply_chain_node_id or "",
            r.finished_at.isoformat() if r.finished_at else "",
        ]
        for col, val in enumerate(row, start=1):
            ws.cell(row=row_idx, column=col, value=val)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
