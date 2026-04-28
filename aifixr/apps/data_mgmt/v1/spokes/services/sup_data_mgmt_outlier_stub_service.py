"""
협력사 이상치 검정 스텁 — 실 알고리즘은 별도 담당. 구조만 OPR 과 동일.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SupOutlierStubResult:
    yellow_warnings: list[dict[str, Any]]


class SupDataMgmtOutlierStubService:
    def evaluate(
        self,
        _material_rows: list[dict[str, Any]],
        _energy_rows: list[dict[str, Any]],
        _transport_rows: list[dict[str, Any]],
    ) -> SupOutlierStubResult:
        return SupOutlierStubResult(yellow_warnings=[])
