"""협력사 제출(sup_data_submissions) 상태 — DB status 컬럼 값과 동일 문자열."""
from enum import StrEnum


class SupSubmissionStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    REVISION_REQUESTED = "revision_requested"
    APPROVED = "approved"


class SupSubmissionActorType(StrEnum):
    """sup_submission_status_logs.actor_type"""

    SUP = "sup"
    UPPER_TIER = "upper_tier"
