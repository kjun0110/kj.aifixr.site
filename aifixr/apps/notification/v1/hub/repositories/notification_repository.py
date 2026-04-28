from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.notification.v1.models.bases import NtUserNotification
from aifixr.apps.notification.v1.models.enums import NotificationType


class NotificationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        *,
        recipient_user_id: int,
        notification_type: str,
        title: str,
        body: str | None = None,
        invitation_id: int | None = None,
        signup_request_id: int | None = None,
        sup_data_submission_id: int | None = None,
        reference_type: str | None = None,
        reference_id: str | None = None,
    ) -> NtUserNotification:
        row = NtUserNotification(
            recipient_user_id=recipient_user_id,
            notification_type=notification_type,
            title=title,
            body=body,
            invitation_id=invitation_id,
            signup_request_id=signup_request_id,
            sup_data_submission_id=sup_data_submission_id,
            reference_type=reference_type,
            reference_id=reference_id,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def get_by_id(self, notification_id: int) -> NtUserNotification | None:
        r = await self._db.execute(select(NtUserNotification).where(NtUserNotification.id == notification_id))
        return r.scalar_one_or_none()

    async def list_for_recipient(
        self,
        recipient_user_id: int,
        *,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[NtUserNotification]:
        q: Select[tuple[NtUserNotification]] = select(NtUserNotification).where(
            NtUserNotification.recipient_user_id == recipient_user_id,
        )
        if unread_only:
            q = q.where(NtUserNotification.read_at.is_(None))
        if notification_type:
            q = q.where(NtUserNotification.notification_type == notification_type)
        q = q.order_by(NtUserNotification.id.desc()).limit(limit).offset(offset)
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def mark_read(self, notification_id: int, recipient_user_id: int) -> NtUserNotification | None:
        row = await self.get_by_id(notification_id)
        if row is None or row.recipient_user_id != recipient_user_id:
            return None
        if row.read_at is None:
            row.read_at = datetime.now(timezone.utc)
            await self._db.flush()
            await self._db.refresh(row)
        return row

    async def mark_signup_submitted_read_by_signup_request(self, signup_request_id: int) -> int:
        """승인/반려 후 직상위 수신함의 미읽음·액션 알림을 정리하기 위해 읽음 처리."""
        now = datetime.now(timezone.utc)
        r = await self._db.execute(
            select(NtUserNotification).where(
                NtUserNotification.signup_request_id == signup_request_id,
                NtUserNotification.notification_type == NotificationType.SIGNUP_SUBMITTED_FOR_REVIEW.value,
            )
        )
        rows = list(r.scalars().all())
        n = 0
        for row in rows:
            if row.read_at is None:
                row.read_at = now
                n += 1
        if n:
            await self._db.flush()
        return n
