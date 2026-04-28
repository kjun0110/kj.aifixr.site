"""집계 내역 기여 유형 (pcf_result_contributions.source_type)."""
from enum import StrEnum


class PcfContributionSource(StrEnum):
    OWN = "own"
    """해당 주체 자사 활동·직접 산정분."""

    UPSTREAM_SHARE = "upstream_share"
    """하위 차사가 공유한 PCF/데이터 반영분."""
