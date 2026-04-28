"""
데이터컨트랙트 API 접근 규칙 (순수). HTTP/FastAPI 없음.
"""
from __future__ import annotations

from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.invitation.v1.models.transfers import InvitationActorContext


def denial_opr_for_data_contract(actor: InvitationActorContext) -> str | None:
    """원청만 허용. 거절 시 사유, 허용이면 None."""
    if actor.user_type != IamUserType.OPR.value:
        return "데이터컨트랙트는 원청 사용자만 조회할 수 있습니다."
    return None
