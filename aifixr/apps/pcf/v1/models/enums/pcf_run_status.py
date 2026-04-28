"""제품 PCF 산정 결과 상태 (pcf_product_results.run_status)."""
from enum import StrEnum


class PcfRunStatus(StrEnum):
    DRAFT = "draft"  # 작성 중
    BLOCKED = "blocked"  # 필수 하위 미전송 등
    READY = "ready"  # 산정 완료(미확정)
    FINALIZED = "finalized"  # 확정
    SUPERSEDED = "superseded"  # 재산정으로 대체
