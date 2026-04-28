"""
협력사 데이터 저장 검증 — 밸리데이션 룰(레드)만. 실패 시 저장 API가 DB에 쓰지 않음.
이상치(노랑)·`before_outlier` / `after_outlier` 는 원청과 동일 정책으로 추후 확장 가능.
직상위 열람은 PCF 전송.
"""
from __future__ import annotations

import re
from typing import Any

from aifixr.apps.data_mgmt.v1.models.enums import (
    InputEnergyType,
    SupTransportMode,
    resolve_sup_transport_mode_from_payload,
)


class SupDataMgmtValidationService:
    @staticmethod
    def _normalize_energy_type(raw: Any) -> str:
        s = str(raw or "").strip()
        if not s:
            return ""
        # 1) 이미 enum 저장값이면 그대로 사용
        try:
            return InputEnergyType(s).value
        except ValueError:
            pass

        # 2) 한글/영문 동의어를 표준 enum 값으로 정규화
        key = s.lower().replace(" ", "")
        alias_map = {
            "전기": InputEnergyType.ELECTRICITY.value,
            "전력": InputEnergyType.ELECTRICITY.value,
            "산업용전력": InputEnergyType.ELECTRICITY.value,
            "electricity": InputEnergyType.ELECTRICITY.value,
            "스팀": InputEnergyType.STEAM_CHP.value,
            "steam": InputEnergyType.STEAM_CHP.value,
            "천연가스": InputEnergyType.NATURAL_GAS.value,
            "naturalgas": InputEnergyType.NATURAL_GAS.value,
            "natural_gas": InputEnergyType.NATURAL_GAS.value,
            "lng": InputEnergyType.NATURAL_GAS.value,
            "경유": InputEnergyType.DIESEL.value,
            "diesel": InputEnergyType.DIESEL.value,
            "휘발유": InputEnergyType.GASOLINE.value,
            "gasoline": InputEnergyType.GASOLINE.value,
            "등유": InputEnergyType.KEROSENE.value,
            "kerosene": InputEnergyType.KEROSENE.value,
            "무연탄": InputEnergyType.ANTHRACITE.value,
            "anthracite": InputEnergyType.ANTHRACITE.value,
            "벙커c유": InputEnergyType.BUNKER_C.value,
            "bunkerc": InputEnergyType.BUNKER_C.value,
            "석탄": InputEnergyType.COAL.value,
            "coal": InputEnergyType.COAL.value,
            "액화석유가스(lpg)": InputEnergyType.LPG.value,
            "액화석유가스": InputEnergyType.LPG.value,
            "lpg": InputEnergyType.LPG.value,
            "중유": InputEnergyType.HEAVY_OIL.value,
            "heavyoil": InputEnergyType.HEAVY_OIL.value,
            "공업용수": InputEnergyType.INDUSTRIAL_WATER.value,
            "industrialwater": InputEnergyType.INDUSTRIAL_WATER.value,
            "상수": InputEnergyType.TAP_WATER.value,
            "tapwater": InputEnergyType.TAP_WATER.value,
        }
        return alias_map.get(key, "")

    def validate_material_row(self, idx: int, row: dict[str, Any]) -> list[dict[str, Any]]:
        return []

    def validate_energy_row(self, idx: int, row: dict[str, Any]) -> list[dict[str, Any]]:
        red: list[dict[str, Any]] = []
        et = row.get("energy_type") or row.get("input_energy_type")
        if et:
            normalized = self._normalize_energy_type(et)
            if not normalized:
                red.append(
                    {
                        "code": "energy_type_invalid",
                        "message": (
                            f"알 수 없는 에너지 유형: {et} "
                            "(예: 전기/산업용 전력, 스팀, 천연가스/LNG, 경유, LPG)"
                        ),
                        "section": "energy",
                        "row_index": idx,
                    }
                )
        return red

    def validate_transport_row(self, idx: int, row: dict[str, Any]) -> list[dict[str, Any]]:
        red: list[dict[str, Any]] = []
        for key in ("origin_country_code", "dest_country_code"):
            v = row.get(key)
            if v is None or str(v).strip() == "":
                continue
            s = str(v).strip().upper()
            if not re.fullmatch(r"[A-Z]{2}", s):
                red.append(
                    {
                        "code": "transport_country_code_invalid",
                        "message": f"{key}는 ISO 3166-1 alpha-2 대문자 2자여야 합니다 (예: KR).",
                        "section": "transport",
                        "row_index": idx,
                    }
                )
        resolved = resolve_sup_transport_mode_from_payload(row)
        if resolved is None:
            return red
        try:
            SupTransportMode(resolved)
        except ValueError:
            allowed = ", ".join(m.value for m in SupTransportMode)
            red.append(
                {
                    "code": "transport_mode_invalid",
                    "message": f"운송 수단은 다음 중 하나여야 합니다: {allowed} (육운·해운·항공·철도)",
                    "section": "transport",
                    "row_index": idx,
                }
            )
        return red
