"""원청 월별 데이터 이상치 검정 단계 — opr_monthly_data_states.outlier_review_phase."""
from enum import StrEnum


class OprOutlierReviewPhase(StrEnum):
    """이상치 검정 진행도 (원청 월별).

    - 레드(밸리데이션 룰) 실패: 저장 자체 없음.
    - 노랑(이상치)만 있는 첫 저장: DB 반영되나 BEFORE_OUTLIER = 이상치 검증 미완.
    - 이상치 없음 또는 확인 후 재저장: AFTER_OUTLIER = 이상치 검증 완료 = PCF 산정 직전 저장 완료 상태.
    """

    NONE = "none"
    BEFORE_OUTLIER = "before_outlier"
    AFTER_OUTLIER = "after_outlier"
