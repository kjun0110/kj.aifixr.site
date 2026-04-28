"""inv_invitations.purpose — 초대 목적(확장용)."""
from enum import StrEnum


class InvitationPurpose(StrEnum):
    SUPPLIER_SIGNUP = "supplier_signup"
    """협력사 회원가입 + 공급망 노드 부착."""
