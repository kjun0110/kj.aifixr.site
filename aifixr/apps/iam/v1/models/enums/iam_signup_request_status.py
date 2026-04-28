"""sup_signup_requests.status."""
from enum import StrEnum


class IamSignupRequestStatus(StrEnum):
    """데이터계약 동의 전(임시 저장) → 제출 후 직상위 승인 대기 → 승인/반려."""
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
