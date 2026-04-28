"""inv_invitation_events.event_type — 감사 로그."""
from enum import StrEnum


class InvitationEventType(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    EMAIL_QUEUED = "email_queued"
    EMAIL_SENT = "email_sent"
    EMAIL_FAILED = "email_failed"
    LINK_OPENED = "link_opened"
    CLAIM_ESTABLISHED = "claim_established"
    """첫 유효 링크 오픈으로 브라우저 클레임(쿠키) 고정."""
    LINK_CLAIM_DENIED = "link_claim_denied"
    """다른 브라우저/세션에서 이미 클레임된 링크 접근 시도."""
    AGREEMENT_VIEWED = "agreement_viewed"
    AGREEMENT_ACCEPTED = "agreement_accepted"
    SIGNUP_STARTED = "signup_started"
    """sup_signup_requests 와 연결된 시점 등."""
    REDEMPTION_INCREMENTED = "redemption_incremented"
    REVOKED = "revoked"
    EXPIRED = "expired"
