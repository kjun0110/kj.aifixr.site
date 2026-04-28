"""PCF API — 원청은 ESG만, 협력사는 SUP만."""
from __future__ import annotations

from fastapi import HTTPException, status

from aifixr.apps.iam.v1.models.enums import IamOprDepartment, IamUserType
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext


def require_pcf_esg_or_supplier(actor: InvitationActorContext) -> None:
    if actor.user_type == IamUserType.OPR.value:
        if actor.opr_department != IamOprDepartment.ESG.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="PCF 산정·조회는 원청 ESG 팀만 사용할 수 있습니다. (구매 팀 제외)",
            )
        return
    if actor.user_type == IamUserType.SUP.value:
        if actor.supplier_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="협력사 프로필(supplier_id)이 없습니다.",
            )
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="PCF 기능에 접근할 수 없는 사용자 유형입니다.",
    )


def require_pcf_supplier(actor: InvitationActorContext) -> None:
    if actor.user_type != IamUserType.SUP.value or actor.supplier_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="협력사 전용 기능입니다.",
        )


def require_pcf_esg(actor: InvitationActorContext) -> None:
    if actor.user_type != IamUserType.OPR.value:
        raise HTTPException(status_code=403, detail="원청만 사용할 수 있습니다.")
    if actor.opr_department != IamOprDepartment.ESG.value:
        raise HTTPException(
            status_code=403,
            detail="원청 ESG 팀만 사용할 수 있습니다.",
        )
