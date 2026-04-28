from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.notification.v1.models.bases import NtReminderRun


class ReminderRunRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def exists(self, dedupe_key: str) -> bool:
        r = await self._db.execute(
            select(NtReminderRun.id).where(NtReminderRun.dedupe_key == dedupe_key).limit(1)
        )
        return r.scalar() is not None

    async def record(self, dedupe_key: str) -> NtReminderRun:
        row = NtReminderRun(dedupe_key=dedupe_key)
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row
