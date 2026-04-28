"""산정 실행이 다루는 범위 (pcf_calculation_runs.run_kind)."""
from enum import StrEnum


class PcfCalcRunKind(StrEnum):
    """말단·중간 노드 롤업 vs 일괄 재산정."""

    NODE_ROLLUP = "node_rollup"  # 한 노드: 자사 + 직접 하위(공유분) 반영
    BATCH = "batch"  # 여러 노드/원청까지 동시 재계산 등
