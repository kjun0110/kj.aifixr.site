"""매일 리마인드 job (APScheduler). 비활성: DISABLE_NOTIFICATION_SCHEDULER=1"""
from __future__ import annotations

import logging
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore[import-untyped]

from aifixr.apps.notification.v1.hub.orchestrators.notification_orchestrator import (
    notification_orchestrator,
)
from aifixr.core.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)
_scheduler: AsyncIOScheduler | None = None


async def _run_reminder_job() -> None:
    if os.getenv("DISABLE_NOTIFICATION_SCHEDULER", "").strip().lower() in ("1", "true", "yes"):
        return
    async with AsyncSessionLocal() as db:
        try:
            n = await notification_orchestrator.run_reminders(db, target_date=None)
            await db.commit()
            if n:
                logger.info("리마인드 알림 생성: %s건", n)
        except Exception as e:
            await db.rollback()
            logger.exception("리마인드 스케줄 실행 실패: %s", e)


def start_reminder_scheduler() -> None:
    global _scheduler
    if os.getenv("DISABLE_NOTIFICATION_SCHEDULER", "").strip().lower() in ("1", "true", "yes"):
        logger.info("DISABLE_NOTIFICATION_SCHEDULER 설정됨 — 스케줄러 미기동")
        return
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _run_reminder_job,
        "cron",
        hour=0,
        minute=5,
        id="kj_notification_reminder_daily",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("알림 리마인드 스케줄러 시작 (매일 00:05 로컬)")


def stop_reminder_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        return
    _scheduler.shutdown(wait=False)
    _scheduler = None
    logger.info("알림 리마인드 스케줄러 종료")
