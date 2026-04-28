"""원청 데이터 관리 — 기간·월 목록 유틸."""
from __future__ import annotations

from datetime import date


def months_in_inclusive_range(start: date, end: date) -> list[tuple[int, int]]:
    """시작·종료일이 포함하는 (연, 월) 목록 (오름차순)."""
    if start > end:
        return []
    y, m = start.year, start.month
    out: list[tuple[int, int]] = []
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def intersect_month_lists(
    a: list[tuple[int, int]],
    b: list[tuple[int, int]],
) -> list[tuple[int, int]]:
    sa = set(a)
    sb = set(b)
    return sorted(sa & sb)
