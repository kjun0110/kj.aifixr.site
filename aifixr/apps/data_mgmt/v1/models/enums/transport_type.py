"""
수송 대분류. transport_means 는 반드시 해당 타입 하위만 선택 가능 (앱·API 검증).
표준 활동 단위: ton.km — `TRANSPORT_STANDARD_UNIT`.
"""
from __future__ import annotations

import enum
from typing import Final


class TransportType(enum.StrEnum):
    LAND = "land"  # 육상수송
    AIR = "air"  # 항공수송
    SEA = "sea"  # 해상수송


TRANSPORT_TYPE_LABEL_KO: Final[dict[str, str]] = {
    TransportType.LAND: "육상수송",
    TransportType.AIR: "항공수송",
    TransportType.SEA: "해상수송",
}

TRANSPORT_STANDARD_UNIT: Final[str] = "ton.km"
