"""
데이터컨트랙트 API HTTP 가드 — 규칙 모듈 결과를 HTTPException으로 매핑.
"""
from __future__ import annotations

from fastapi import HTTPException, status

from aifixr.apps.data_contract.v1.spokes.services.data_contract_access_rules import (
    denial_opr_for_data_contract,
)
from aifixr.apps.invitation.v1.models.transfers import InvitationActorContext


def require_opr_for_data_contract(actor: InvitationActorContext) -> None:
    msg = denial_opr_for_data_contract(actor)
    if msg:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=msg)
