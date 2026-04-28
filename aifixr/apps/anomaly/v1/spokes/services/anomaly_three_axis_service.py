"""
규칙기반: 물리(s1) · 시계열 전력(s2) · 관계(s3) 이진(0/1) 판정.
최종: 0.2*s1 + 0.1*s2 + 0.7*s3 >= θ → 이상치.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from decimal import Decimal
from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly


def _f(x: Decimal | float | None) -> float | None:
    if x is None:
        return None
    return float(x)


def _stdev_p(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    return float(statistics.pstdev(xs))


def _mean(xs: list[float]) -> float:
    return float(sum(xs) / len(xs)) if xs else 0.0


@dataclass(frozen=True)
class AxisHits:
    """축별 세부 히트(규칙 로그용)."""

    phy_contract: bool
    phy_facility: bool
    phy_low30: bool
    ts_mom: bool
    ts_yoy: bool
    ts_3m: bool
    rel_ratio: bool

    @property
    def s1(self) -> int:
        return 1 if (self.phy_contract or self.phy_facility or self.phy_low30) else 0

    @property
    def s2(self) -> int:
        return 1 if (self.ts_mom or self.ts_yoy or self.ts_3m) else 0

    @property
    def s3(self) -> int:
        return 1 if self.rel_ratio else 0


def evaluate_physical(row: AnomalyElectricityMonthly) -> tuple[bool, bool, bool]:
    """전력 사용량 vs 계약·설비·30% 하한."""
    e = _f(row.electricity_mwh)
    if e is None:
        return False, False, False
    cp = _f(row.contract_power_mwh)
    fc = _f(row.facility_capacity_mwh)
    over_contract = cp is not None and e > cp
    over_facility = fc is not None and e > fc
    low30 = cp is not None and e < 0.3 * cp
    return over_contract, over_facility, low30


def evaluate_timeseries_electricity(
    history: list[AnomalyElectricityMonthly],
    current: AnomalyElectricityMonthly,
) -> tuple[bool, bool, bool]:
    """
    전력(electricity_mwh)만 사용. history는 동일 사업장, 연·월 오름차순, current 포함.
    """
    ecur = _f(current.electricity_mwh)
    if ecur is None or not history:
        return False, False, False

    # (y, m) -> row
    by_ym: dict[tuple[int, int], AnomalyElectricityMonthly] = {}
    for r in history:
        by_ym[(r.reporting_year, r.reporting_month)] = r

    sorted_keys = sorted(by_ym.keys())
    if (current.reporting_year, current.reporting_month) not in by_ym:
        return False, False, False
    idx = sorted_keys.index((current.reporting_year, current.reporting_month))
    if idx < 1:
        return False, False, False

    # --- MoM: 직전 전월 대비, σ는 그 이전까지의 월간 증감들 ---
    prev = by_ym[sorted_keys[idx - 1]]
    eprev = _f(prev.electricity_mwh)
    if eprev is None:
        mom_hit = False
    else:
        deltas_hist: list[float] = []
        for j in range(1, idx):
            a = by_ym[sorted_keys[j]]
            b = by_ym[sorted_keys[j - 1]]
            ea, eb = _f(a.electricity_mwh), _f(b.electricity_mwh)
            if ea is not None and eb is not None:
                deltas_hist.append(ea - eb)
        if len(deltas_hist) > 36:
            deltas_hist = deltas_hist[-36:]
        if len(deltas_hist) >= 2:
            sig = _stdev_p(deltas_hist)
            cur_d = ecur - eprev
            mom_hit = sig > 1e-9 and abs(cur_d) > 3.0 * sig
        else:
            mom_hit = False

    # --- YoY: 전년 동월 ---
    yoy_hit = False
    yk = (current.reporting_year - 1, current.reporting_month)
    if yk in by_ym:
        ey = _f(by_ym[yk].electricity_mwh)
        if ey is not None:
            yoy_deltas: list[float] = []
            for (yy, mm) in sorted_keys:
                if yy == current.reporting_year and mm == current.reporting_month:
                    break
                pk = (yy - 1, mm)
                if pk in by_ym:
                    ea = _f(by_ym[(yy, mm)].electricity_mwh)
                    eb = _f(by_ym[pk].electricity_mwh)
                    if ea is not None and eb is not None:
                        yoy_deltas.append(ea - eb)
            if len(yoy_deltas) > 36:
                yoy_deltas = yoy_deltas[-36:]
            if len(yoy_deltas) >= 2:
                sigy = _stdev_p(yoy_deltas)
                cur_y = ecur - ey
                yoy_hit = sigy > 1e-9 and abs(cur_y) > 3.0 * sigy

    # --- 최근 3개월 평균 대비 (전 3개월 평균·σ는 그 3개월 값의 표준편차) ---
    three_m_hit = False
    if idx >= 3:
        e1 = _f(by_ym[sorted_keys[idx - 3]].electricity_mwh)
        e2 = _f(by_ym[sorted_keys[idx - 2]].electricity_mwh)
        e3 = _f(by_ym[sorted_keys[idx - 1]].electricity_mwh)
        if e1 is not None and e2 is not None and e3 is not None:
            window = [e1, e2, e3]
            m3 = _mean(window)
            sig3 = _stdev_p(window)
            if sig3 <= 1e-9:
                three_m_hit = abs(ecur - m3) > 1e-6
            else:
                three_m_hit = abs(ecur - m3) > 3.0 * sig3

    return mom_hit, yoy_hit, three_m_hit


def evaluate_relation_production_ratio(
    history: list[AnomalyElectricityMonthly],
    current: AnomalyElectricityMonthly,
) -> bool:
    """전력/생산량 비율이 과거 분포 대비 3σ 이탈이면 1."""
    ecur = _f(current.electricity_mwh)
    pcur = _f(current.production_qty)
    if ecur is None or pcur is None or pcur <= 0:
        return False
    rcur = ecur / pcur

    ratios: list[float] = []
    for r in history:
        if r.reporting_year == current.reporting_year and r.reporting_month == current.reporting_month:
            continue
        e = _f(r.electricity_mwh)
        p = _f(r.production_qty)
        if e is not None and p is not None and p > 0:
            ratios.append(e / p)

    if len(ratios) < 3:
        return False
    mu = _mean(ratios)
    sig = _stdev_p(ratios)
    if sig <= 1e-12:
        return abs(rcur - mu) > 1e-9
    return abs(rcur - mu) > 3.0 * sig


def compute_axis_hits(
    row: AnomalyElectricityMonthly,
    history_sorted: list[AnomalyElectricityMonthly],
) -> AxisHits:
    pc, pf, pl = evaluate_physical(row)
    mom, yoy, t3 = evaluate_timeseries_electricity(history_sorted, row)
    rel = evaluate_relation_production_ratio(history_sorted, row)
    return AxisHits(
        phy_contract=pc,
        phy_facility=pf,
        phy_low30=pl,
        ts_mom=mom,
        ts_yoy=yoy,
        ts_3m=t3,
        rel_ratio=rel,
    )


def weighted_final(s1: int, s2: int, s3: int) -> float:
    return 0.2 * float(s1) + 0.1 * float(s2) + 0.7 * float(s3)
