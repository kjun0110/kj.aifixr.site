"""
데이터 해당 월. DB 컬럼은 int(1~12) 그대로 두고, 검증·드롭다운·API 스키마에서 사용.
"""
from __future__ import annotations

import enum


class ReportingMonth(enum.IntEnum):
    """1~12. `reporting_month` 컬럼 값과 동일."""

    JAN = 1
    FEB = 2
    MAR = 3
    APR = 4
    MAY = 5
    JUN = 6
    JUL = 7
    AUG = 8
    SEP = 9
    OCT = 10
    NOV = 11
    DEC = 12

    @classmethod
    def is_valid(cls, month: int) -> bool:
        return month in cls._value2member_map_
