"""
투입 에너지·수자원 유형. DB에는 StrEnum 값(varchar) 저장.
유형 선택 시 표준 단위는 `standard_unit_for()` / `INPUT_ENERGY_STANDARD_UNIT` 로 결정.
"""
from __future__ import annotations

import enum
from typing import Final


class InputEnergyResourceCategory(enum.StrEnum):
    """UI 대분류 (수자원 / 에너지)."""

    WATER = "water"  # 수자원
    ENERGY = "energy"  # 에너지


class InputEnergyType(enum.StrEnum):
    """
    세부 유형 (DB 저장값). 괄호: 표준 단위.
    수자원: kg / 에너지(연료류): kg / 스팀: MJ / 전기: kWh
    """

    # --- 수자원 (kg) ---
    INDUSTRIAL_WATER = "industrial_water"  # 공업용수
    TAP_WATER = "tap_water"  # 상수

    # --- 에너지 — kg ---
    DIESEL = "diesel"  # 경유
    KEROSENE = "kerosene"  # 등유
    ANTHRACITE = "anthracite"  # 무연탄
    BUNKER_C = "bunker_c"  # 벙커C유
    COAL = "coal"  # 석탄
    LPG = "lpg"  # 액화석유가스
    HEAVY_OIL = "heavy_oil"  # 중유
    NATURAL_GAS = "natural_gas"  # 천연가스
    GASOLINE = "gasoline"  # 휘발유

    # --- 에너지 — MJ ---
    STEAM_CHP = "steam_chp"  # 스팀(열병합발전)

    # --- 에너지 — kWh ---
    ELECTRICITY = "electricity"  # 전기


# 유형 → 표준 단위 (자동 매핑)
INPUT_ENERGY_STANDARD_UNIT: Final[dict[str, str]] = {
    InputEnergyType.INDUSTRIAL_WATER: "kg",
    InputEnergyType.TAP_WATER: "kg",
    InputEnergyType.DIESEL: "kg",
    InputEnergyType.KEROSENE: "kg",
    InputEnergyType.ANTHRACITE: "kg",
    InputEnergyType.BUNKER_C: "kg",
    InputEnergyType.COAL: "kg",
    InputEnergyType.LPG: "kg",
    InputEnergyType.HEAVY_OIL: "kg",
    InputEnergyType.NATURAL_GAS: "kg",
    InputEnergyType.GASOLINE: "kg",
    InputEnergyType.STEAM_CHP: "MJ",
    InputEnergyType.ELECTRICITY: "kWh",
}

_INPUT_ENERGY_CATEGORY: Final[dict[str, InputEnergyResourceCategory]] = {
    InputEnergyType.INDUSTRIAL_WATER: InputEnergyResourceCategory.WATER,
    InputEnergyType.TAP_WATER: InputEnergyResourceCategory.WATER,
    **{k: InputEnergyResourceCategory.ENERGY for k in (
        InputEnergyType.DIESEL,
        InputEnergyType.KEROSENE,
        InputEnergyType.ANTHRACITE,
        InputEnergyType.BUNKER_C,
        InputEnergyType.COAL,
        InputEnergyType.LPG,
        InputEnergyType.HEAVY_OIL,
        InputEnergyType.NATURAL_GAS,
        InputEnergyType.GASOLINE,
        InputEnergyType.STEAM_CHP,
        InputEnergyType.ELECTRICITY,
    )},
}

# 한글 라벨 (UI·문서)
INPUT_ENERGY_TYPE_LABEL_KO: Final[dict[str, str]] = {
    InputEnergyType.INDUSTRIAL_WATER: "공업용수",
    InputEnergyType.TAP_WATER: "상수",
    InputEnergyType.DIESEL: "경유",
    InputEnergyType.KEROSENE: "등유",
    InputEnergyType.ANTHRACITE: "무연탄",
    InputEnergyType.BUNKER_C: "벙커C유",
    InputEnergyType.COAL: "석탄",
    InputEnergyType.LPG: "액화석유가스(LPG)",
    InputEnergyType.HEAVY_OIL: "중유",
    InputEnergyType.NATURAL_GAS: "천연가스",
    InputEnergyType.GASOLINE: "휘발유",
    InputEnergyType.STEAM_CHP: "스팀(열병합발전)",
    InputEnergyType.ELECTRICITY: "전기",
}


def category_for_input_energy_type(energy_type: InputEnergyType | str) -> InputEnergyResourceCategory:
    key = energy_type.value if isinstance(energy_type, InputEnergyType) else energy_type
    return _INPUT_ENERGY_CATEGORY[key]


def standard_unit_for_input_energy(energy_type: InputEnergyType | str) -> str:
    key = energy_type.value if isinstance(energy_type, InputEnergyType) else energy_type
    return INPUT_ENERGY_STANDARD_UNIT[key]
