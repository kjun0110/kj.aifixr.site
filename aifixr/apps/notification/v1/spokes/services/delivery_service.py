"""
Slack Incoming Webhook + 초대와 동일한 이메일 포트(로깅/Gmail)로 알림 전달.
설정에 슬랙·이메일이 모두 있으면 둘 다 시도.
"""
from __future__ import annotations

import logging
import os

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.invitation.v1.spokes.services.email.invitation_email_sender import (
    get_invitation_email_sender,
)
from aifixr.apps.notification.v1.hub.repositories import DeliveryLogRepository, DeliverySettingRepository
from aifixr.apps.notification.v1.models.bases import NtUserNotification
from aifixr.apps.iam.v1.models.bases import IamUser

logger = logging.getLogger(__name__)

CHANNEL_SLACK = "slack"
CHANNEL_EMAIL = "email"


def _notification_email_sending_enabled() -> bool:
    """알림 메일(Gmail 등) 전송 여부. 기본 꺼짐 — 로컬에서 만료 토큰 스팸·지연 방지.

    켤 때만 ``NOTIFICATION_EMAIL_ENABLED=1`` (또는 true/yes/on) 설정.
    """
    v = (os.getenv("NOTIFICATION_EMAIL_ENABLED") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


async def _resolve_email_for_user(db: AsyncSession, user_id: int) -> str | None:
    r = await db.execute(
        select(IamUser)
        .where(IamUser.id == user_id)
        .options(selectinload(IamUser.opr_profile), selectinload(IamUser.supplier_profiles))
    )
    user = r.scalar_one_or_none()
    if user is None:
        return None
    # 협력사는 여러 프로젝트 참여 가능 (1:N) — 첫 번째 프로필의 이메일 사용
    if user.supplier_profiles and user.supplier_profiles[0].email:
        return user.supplier_profiles[0].email.strip()
    if user.opr_profile and user.opr_profile.email:
        return user.opr_profile.email.strip()
    if "@" in (user.login_id or ""):
        return user.login_id.strip().lower()
    return None


async def _send_slack(webhook_url: str, title: str, body: str | None) -> None:
    text = f"*{title}*\n{body or ''}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(webhook_url, json={"text": text})
        resp.raise_for_status()


async def deliver_nt_notification(db: AsyncSession, notification: NtUserNotification) -> None:
    """설정·프로필 기준 Slack/메일 전송 + nt_delivery_logs."""
    setting_repo = DeliverySettingRepository(db)
    log_repo = DeliveryLogRepository(db)
    setting = await setting_repo.get_by_user(notification.recipient_user_id)

    global_slack = os.getenv("SLACK_NOTIFICATION_WEBHOOK_URL", "").strip()
    webhook = (setting.slack_webhook_url if setting else None) or global_slack or None

    if webhook:
        log = await log_repo.create(
            notification_id=notification.id,
            user_id=notification.recipient_user_id,
            channel=CHANNEL_SLACK,
            provider="slack_webhook",
            target=webhook[:200],
            status="queued",
        )
        try:
            await _send_slack(webhook, notification.title, notification.body)
            log.status = "sent"
        except Exception as e:
            logger.warning("슬랙 알림 실패: %s", e)
            log.status = "failed"
            log.error_message = str(e)[:4000]
        await db.flush()

    override = (setting.notification_email if setting else None) or ""
    to_addr = override.strip() or (await _resolve_email_for_user(db, notification.recipient_user_id) or "")

    if to_addr and _notification_email_sending_enabled():
        log = await log_repo.create(
            notification_id=notification.id,
            user_id=notification.recipient_user_id,
            channel=CHANNEL_EMAIL,
            provider=os.getenv("NOTIFICATION_MAIL_PROVIDER", "logging"),
            target=to_addr[:200],
            status="queued",
        )
        try:
            sender = get_invitation_email_sender()
            await sender.send_invitation_email(
                to_email=to_addr,
                subject=notification.title,
                text_body=notification.body or "",
            )
            log.status = "sent"
        except Exception as e:
            logger.warning("알림 메일 실패: %s", e)
            log.status = "failed"
            log.error_message = str(e)[:4000]
        await db.flush()

    if not webhook and not to_addr:
        logger.debug("알림 %s: 슬랙·이메일 대상 없음, 스킵", notification.id)


async def deliver_nt_notification_safe(db: AsyncSession, notification: NtUserNotification) -> None:
    """외부 전달 실패가 가입 플로우를 깨지 않도록 삼킴."""
    try:
        await deliver_nt_notification(db, notification)
    except Exception:
        logger.exception("deliver_nt_notification_safe 실패 (무시)")
