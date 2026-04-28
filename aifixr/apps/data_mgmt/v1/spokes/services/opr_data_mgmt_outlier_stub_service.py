"""
이상치 검정 — 향후 전용 모듈로 교체 예정.
현재는 경고 없음(노란 플래그 미발생).
"""
from __future__ import annotations

from dataclasses import dataclass

from aifixr.apps.data_mgmt.v1.models.transfers.opr_data_mgmt import OprProcessActivityItem, ValidationFlag


@dataclass(frozen=True)
class OprOutlierStubResult:
    yellow_warnings: list[ValidationFlag]


class OprDataMgmtOutlierStubService:
    def evaluate(
        self,
        _rows: list[OprProcessActivityItem],
    ) -> OprOutlierStubResult:
        return OprOutlierStubResult(yellow_warnings=[])
