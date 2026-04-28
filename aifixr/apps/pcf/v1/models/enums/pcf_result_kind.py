"""PCF 결과 행의 의미: 노드 부분 vs 체인 최종 등 (pcf_product_results.result_kind)."""

from enum import StrEnum


class PcfResultKind(StrEnum):
    """협력사 노드 산정은 partial, 원청 집계는 final."""

    PARTIAL = "partial"
    FINAL = "final"
    ROLLUP = "rollup"
