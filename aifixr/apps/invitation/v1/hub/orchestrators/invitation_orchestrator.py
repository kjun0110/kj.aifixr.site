from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.invitation.v1.models.transfers.invitation_dto import (
    OprInviteCreateRequest,
    PublicAgreementAcceptResponse,
    PublicInvitePreviewResponse,
    SupInviteCreateRequest,
)
from aifixr.apps.invitation.v1.spokes.services.invitation_domain_service import InvitationDomainService


class InvitationOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._svc = InvitationDomainService(db)

    async def send_opr_invitation(
        self,
        body: OprInviteCreateRequest,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        return await self._svc.create_and_send_opr(body, actor)

    async def send_sup_invitation(
        self,
        body: SupInviteCreateRequest,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        return await self._svc.create_and_send_sup(body, actor)

    async def preview_public(
        self,
        public_token: str,
        *,
        claim_cookie: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> tuple[PublicInvitePreviewResponse, dict | None]:
        return await self._svc.preview_public_invite(
            public_token,
            claim_cookie=claim_cookie,
            client_ip=client_ip,
            user_agent=user_agent,
        )

    async def accept_agreement_public(
        self,
        public_token: str,
        *,
        claim_cookie: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> tuple[int, PublicAgreementAcceptResponse]:
        iid, agreed_at, existing = await self._svc.accept_agreement(
            public_token,
            claim_cookie=claim_cookie,
            client_ip=client_ip,
            user_agent=user_agent,
        )
        return iid, PublicAgreementAcceptResponse(
            invitation_id=iid,
            contract_agreed_at=agreed_at,
            existing_user_skip_signup=existing,
        )

    async def revoke_invitation(
        self,
        invitation_id: int,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        return await self._svc.revoke_invitation_as_inviter(invitation_id, actor)
