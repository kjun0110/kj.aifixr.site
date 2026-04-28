"""
초대 API HTTP 가드 — 규칙 모듈 결과를 HTTPException으로 매핑.
"""
from __future__ import annotations

from fastapi import HTTPException

from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.apps.invitation.v1.spokes.services.invitation_access_rules import (
    denial_invitation_attachment_revision_preview,
    denial_invitation_history_or_events_read,
    denial_opr_for_read,
    denial_opr_purchase_for_send,
    denial_opr_purchase_or_esg_for_read,
    denial_supplier_actor,
)


def require_opr_purchase_for_send(actor: InvitationActorContext) -> None:
    msg = denial_opr_purchase_for_send(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)


def require_opr_for_read(actor: InvitationActorContext) -> None:
    msg = denial_opr_for_read(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)


def require_opr_purchase_or_esg_for_read(actor: InvitationActorContext) -> None:
    msg = denial_opr_purchase_or_esg_for_read(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)


def require_invitation_history_or_events_read(actor: InvitationActorContext) -> None:
    msg = denial_invitation_history_or_events_read(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)


def require_supplier_actor(actor: InvitationActorContext) -> None:
    msg = denial_supplier_actor(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)


def require_invitation_attachment_revision_preview(actor: InvitationActorContext) -> None:
    msg = denial_invitation_attachment_revision_preview(actor)
    if msg:
        raise HTTPException(status_code=403, detail=msg)
