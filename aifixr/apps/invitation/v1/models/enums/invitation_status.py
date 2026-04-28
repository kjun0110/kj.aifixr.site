"""inv_invitations.status — DB 값과 동일."""
from enum import StrEnum


class InvitationStatus(StrEnum):
    """초대 생명주기."""

    DRAFT = "draft"
    """작성 중(미발송)."""

    SENT = "sent"
    """발송됨·링크 유효(만료·소진 전)."""

    IN_PROGRESS = "in_progress"
    """수신자가 링크로 들와 가입 신청 초안 등 진행 중."""

    COMPLETED = "completed"
    """가입 승인 등 초대 목적 달성(소진)."""

    EXPIRED = "expired"
    """기한 만료."""

    REVOKED = "revoked"
    """발송자/관리자 취소."""
