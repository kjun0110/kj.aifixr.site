"""
초대 정보 조회. invitation 앱 모델 사용.
링크 검증(IP·암호화)은 향후 초대 쪽에서 구현.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.invitation.v1.models.enums import InvitationStatus


class InvitationRepository:
    """초대 by public_token (링크 식별자)."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, invitation_id: int) -> InvInvitation | None:
        r = await self._db.execute(select(InvInvitation).where(InvInvitation.id == invitation_id))
        return r.scalar_one_or_none()

    async def get_by_public_token(
        self,
        public_token: str,
        *,
        allow_statuses: tuple[str, ...] = (InvitationStatus.SENT.value, InvitationStatus.IN_PROGRESS.value),
    ) -> InvInvitation | None:
        """public_token으로 초대 1건 조회. 허용 status만."""
        q = select(InvInvitation).where(
            InvInvitation.public_token == public_token,
            InvInvitation.status.in_(allow_statuses),
        )
        result = await self._db.execute(q)
        return result.scalar_one_or_none()
