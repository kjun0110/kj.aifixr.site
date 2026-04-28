"""
초대 API 접근 규칙 (순수). HTTP/FastAPI 없음 — 거절 사유 문자열만 반환.
"""
from __future__ import annotations

from aifixr.apps.iam.v1.models.enums import IamOprDepartment, IamUserType
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext


def denial_opr_purchase_for_send(actor: InvitationActorContext) -> str | None:
    """발송 불가 시 한글 사유, 허용이면 None."""
    if actor.user_type != IamUserType.OPR.value:
        return "원청 사용자만 초대를 발송할 수 있습니다."
    if actor.opr_department != IamOprDepartment.PURCHASE.value:
        return "초대 발송은 구매(purchase) 부서만 가능합니다."
    return None


def denial_opr_for_read(actor: InvitationActorContext) -> str | None:
    if actor.user_type != IamUserType.OPR.value:
        return "원청 사용자만 해당 이력을 조회할 수 있습니다."
    return None


def denial_opr_purchase_or_esg_for_read(actor: InvitationActorContext) -> str | None:
    if actor.user_type != IamUserType.OPR.value:
        return "원청 사용자만 조회할 수 있습니다."
    if actor.opr_department not in (
        IamOprDepartment.PURCHASE.value,
        IamOprDepartment.ESG.value,
    ):
        return "구매 또는 ESG 부서만 조회할 수 있습니다."
    return None


def denial_invitation_history_or_events_read(actor: InvitationActorContext) -> str | None:
    """이력·이벤트 조회: 원청 구매/ESG 또는 협력사(본인 발송분)."""
    if actor.user_type == IamUserType.SUP.value:
        if actor.supplier_id is None:
            return "협력사 프로필(supplier_id)이 없습니다."
        return None
    if actor.user_type == IamUserType.OPR.value:
        if actor.opr_department in (
            IamOprDepartment.PURCHASE.value,
            IamOprDepartment.ESG.value,
        ):
            return None
        return "구매 또는 ESG 부서만 조회할 수 있습니다."
    return "조회 권한이 없습니다."


def denial_supplier_actor(actor: InvitationActorContext) -> str | None:
    if actor.user_type != IamUserType.SUP.value:
        return "협력사 사용자만 하위 초대를 발송할 수 있습니다."
    if actor.supplier_id is None:
        return "협력사 프로필(supplier_id)이 없습니다."
    return None


def denial_invitation_attachment_revision_preview(actor: InvitationActorContext) -> str | None:
    """초대 첨부용 현재 개정 메타: 구매·ESG(원청) 또는 협력사 (발송 이력 조회와 동일 범위)."""
    if actor.user_type == IamUserType.SUP.value:
        if actor.supplier_id is None:
            return "협력사 프로필(supplier_id)이 없습니다."
        return None
    if actor.user_type == IamUserType.OPR.value:
        if actor.opr_department in (
            IamOprDepartment.PURCHASE.value,
            IamOprDepartment.ESG.value,
        ):
            return None
        return "초대 첨부 동의서 정보는 구매 또는 ESG 부서만 조회할 수 있습니다."
    return "조회 권한이 없습니다."
