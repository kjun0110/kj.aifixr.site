from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.notification.v1.models.bases import NtDeliverySetting


class DeliverySettingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_user(self, user_id: int) -> NtDeliverySetting | None:
        r = await self._db.execute(select(NtDeliverySetting).where(NtDeliverySetting.user_id == user_id))
        return r.scalar_one_or_none()

    async def upsert(
        self,
        user_id: int,
        *,
        slack_webhook_url: str | None = None,
        notification_email: str | None = None,
    ) -> NtDeliverySetting:
        row = await self.get_by_user(user_id)
        if row is None:
            row = NtDeliverySetting(user_id=user_id)
            self._db.add(row)
        if slack_webhook_url is not None:
            row.slack_webhook_url = slack_webhook_url
        if notification_email is not None:
            row.notification_email = notification_email
        await self._db.flush()
        await self._db.refresh(row)
        return row
