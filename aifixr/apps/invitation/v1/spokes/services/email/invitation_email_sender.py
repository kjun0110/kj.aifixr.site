"""
초대 메일 발송 포트. 운영: Gmail API 구현체 연결.
"""
from __future__ import annotations

import logging
import os
from typing import Protocol, runtime_checkable


@runtime_checkable
class InvitationEmailSender(Protocol):
    async def send_invitation_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str | None:
        """성공 시 메시지 ID 등 문자열, 실패 시 예외."""


class _SharedMailerInvitationAdapter:
    """shared.email Mailer → InvitationEmailSender 프로토콜."""

    def __init__(self, mailer: object) -> None:
        self._mailer = mailer

    async def send_invitation_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str | None:
        send = getattr(self._mailer, "send", None)
        if send is None:
            raise TypeError("mailer must have async send()")
        return await send(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            attachments=attachments,
        )


class LoggingInvitationEmailSender:
    """개발용: 로그만 남기고 가짜 message_id 반환."""

    async def send_invitation_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str | None:
        logging.getLogger(__name__).info(
            "[invitation-email] to=%s subject=%s attachments=%s\n%s",
            to_email,
            subject,
            len(attachments or []),
            text_body[:500],
        )
        return "logging-noop-message-id"


def get_invitation_email_sender() -> InvitationEmailSender:
    provider = os.getenv("INVITATION_MAIL_PROVIDER", "logging").strip().lower()
    if provider == "gmail":
        try:
            from aifixr.apps.invitation.v1.spokes.services.email.gmail_invitation_sender import (
                GmailInvitationEmailSender,
            )

            return GmailInvitationEmailSender()
        except Exception as e:
            logging.getLogger(__name__).warning(
                "Gmail sender unavailable (%s), using logging", e
            )
    elif provider == "smtp":
        try:
            from aifixr.shared.email import SmtpMailer, SmtpSettings

            return _SharedMailerInvitationAdapter(SmtpMailer(SmtpSettings.from_env()))
        except Exception as e:
            logging.getLogger(__name__).warning(
                "SMTP invitation sender unavailable (%s), using logging", e
            )
    return LoggingInvitationEmailSender()
