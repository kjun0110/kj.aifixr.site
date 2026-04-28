"""
협력사 운송 정보 탭 — 운송 수단 단일 선택 (4종).
원청 공정활동의 TransportType/TransportMeans 쌍과 별도.
"""
from __future__ import annotations

import enum
from typing import Any, Final, Mapping


class SupTransportMode(enum.StrEnum):
    LAND = "land"  # 육운
    SEA = "sea"  # 해운
    AIR = "air"  # 항공
    RAIL = "rail"  # 철도


SUP_TRANSPORT_MODE_LABEL_KO: Final[dict[str, str]] = {
    SupTransportMode.LAND: "육운",
    SupTransportMode.SEA: "해운",
    SupTransportMode.AIR: "항공",
    SupTransportMode.RAIL: "철도",
}


def resolve_sup_transport_mode_from_payload(row: Mapping[str, Any]) -> str | None:
    """API 행에서 저장·검증용 운송 수단 코드 1개. transport_mode 우선, 구 필드 호환."""
    def _s(v: Any) -> str | None:
        if v is None:
            return None
        t = str(v).strip()
        return t if t else None

    m = _s(row.get("transport_mode"))
    if m:
        return m
    if _s(row.get("transport_means")) == "train":
        return SupTransportMode.RAIL.value
    tt = _s(row.get("transport_type"))
    if tt in (
        SupTransportMode.LAND.value,
        SupTransportMode.SEA.value,
        SupTransportMode.AIR.value,
    ):
        return tt
    return None
