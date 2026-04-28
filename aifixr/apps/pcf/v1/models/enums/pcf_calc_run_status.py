"""배치 산정 실행 (pcf_calculation_runs.status)."""
from enum import StrEnum


class PcfCalcRunStatus(StrEnum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
