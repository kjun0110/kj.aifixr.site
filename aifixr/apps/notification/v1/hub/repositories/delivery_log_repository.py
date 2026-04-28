from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.notification.v1.models.bases import NtDeliveryLog


class DeliveryLogRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        *,
        notification_id: int,
        user_id: int,
        channel: str,
        provider: str,
        target: str | None,
        status: str,
    ) -> NtDeliveryLog:
        row = NtDeliveryLog(
            notification_id=notification_id,
            user_id=user_id,
            channel=channel,
            provider=provider,
            target=target,
            status=status,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def mark_sent(self, log_id: int) -> None:
        row = await self._db.get(NtDeliveryLog, log_id)
        if row:
            row.status = "sent"
            await self._db.flush()

    async def mark_failed(self, log_id: int, message: str) -> None:
        row = await self._db.get(NtDeliveryLog, log_id)
        if row:
            row.status = "failed"
            row.error_message = message[:4000]
            await self._db.flush()
