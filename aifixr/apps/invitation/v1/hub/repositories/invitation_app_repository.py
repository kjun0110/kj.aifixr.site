"""
invitation 앱용 초대·이벤트·첨부 CRUD.
"""
from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.invitation.v1.models.bases import (
    InvInvitation,
    InvInvitationAttachment,
    InvInvitationEvent,
)
from aifixr.apps.invitation.v1.models.enums import InvitationStatus


class InvitationAppRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, invitation_id: int) -> InvInvitation | None:
        q = (
            select(InvInvitation)
            .where(InvInvitation.id == invitation_id)
            .options(selectinload(InvInvitation.attachments))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_by_public_token_unscoped(self, public_token: str) -> InvInvitation | None:
        q = select(InvInvitation).where(InvInvitation.public_token == public_token)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_by_public_token(
        self,
        public_token: str,
        *,
        allowed_statuses: tuple[str, ...] = (
            InvitationStatus.SENT.value,
            InvitationStatus.IN_PROGRESS.value,
        ),
    ) -> InvInvitation | None:
        q = select(InvInvitation).where(
            InvInvitation.public_token == public_token,
            InvInvitation.status.in_(allowed_statuses),
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def add_invitation(self, row: InvInvitation) -> InvInvitation:
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def add_event(self, row: InvInvitationEvent) -> InvInvitationEvent:
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def add_attachment(self, row: InvInvitationAttachment) -> InvInvitationAttachment:
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def list_history_for_inviter(
        self,
        inviter_user_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[InvInvitation]:
        q = (
            select(InvInvitation)
            .where(InvInvitation.inviter_user_id == inviter_user_id)
            .order_by(desc(InvInvitation.created_at))
            .offset(offset)
            .limit(limit)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_history_for_project(
        self,
        project_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[InvInvitation]:
        q = (
            select(InvInvitation)
            .where(InvInvitation.project_id == project_id)
            .order_by(desc(InvInvitation.created_at))
            .offset(offset)
            .limit(limit)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_events(self, invitation_id: int) -> list[InvInvitationEvent]:
        q = (
            select(InvInvitationEvent)
            .where(InvInvitationEvent.invitation_id == invitation_id)
            .order_by(InvInvitationEvent.created_at.asc())
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def public_token_exists(self, token: str) -> bool:
        q = select(InvInvitation.id).where(InvInvitation.public_token == token).limit(1)
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None
