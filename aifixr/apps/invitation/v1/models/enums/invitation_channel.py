"""inv_invitations.channel — 발송 경로."""
from enum import StrEnum


class InvitationChannel(StrEnum):
    EMAIL = "email"
    MANUAL_LINK = "manual_link"
    """이메일 없이 링크만 복사 전달."""
