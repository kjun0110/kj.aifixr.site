"""
월별 이상치 탭ular 모델 공통 특성.

CSV/ API 는 원시 6개(년·월·전력·폐기물·생산·온도)만 두고,
학습·추론 직전에 **전력/생산·폐기물/생산** 파생 2개를 붙여 (n,8) 로 쓴다.
비율이 깨지는 이상(에너지 집약도 이탈 등)을 신경망이 잡기 쉬워진다.
"""
from __future__ import annotations

import numpy as np

FEATURE_NAMES_EXTENDED = [
    "reporting_year",
    "reporting_month",
    "electricity_mwh",
    "waste_ton",
    "production_qty",
    "temperature_c",
    "electricity_per_production",
    "waste_per_production",
]


def augment_features_6_to_8(X: np.ndarray) -> np.ndarray:
    """(n,6) → (n,8). 생산량 0·음수 방지로 분모는 max(production, 1)."""
    if X.ndim != 2 or X.shape[1] != 6:
        raise ValueError(f"expected array shape (n, 6), got {X.shape}")
    electricity = X[:, 2]
    waste = X[:, 3]
    prod = np.maximum(X[:, 4], 1.0)
    elec_per_prod = electricity / prod
    waste_per_prod = waste / prod
    return np.column_stack([X, elec_per_prod, waste_per_prod]).astype(np.float64, copy=False)


def augment_single_row_6_to_8(
    reporting_year: int,
    reporting_month: int,
    electricity_mwh: float,
    waste_ton: float | None,
    production_qty: float | None,
    temperature_c: float | None,
) -> np.ndarray:
    """evaluate API 한 건 → (1,8)."""
    w = float(waste_ton) if waste_ton is not None else 0.0
    p = float(production_qty) if production_qty is not None else 0.0
    t = float(temperature_c) if temperature_c is not None else 0.0
    x6 = np.asarray(
        [[float(reporting_year), float(reporting_month), float(electricity_mwh), w, p, t]],
        dtype=np.float64,
    )
    return augment_features_6_to_8(x6)
