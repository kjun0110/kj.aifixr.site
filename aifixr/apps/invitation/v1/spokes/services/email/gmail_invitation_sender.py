"""
초대 메일: Gmail API (OAuth refresh token + gmail.send).
구현은 aifixr.shared.email.GmailMailer 에 위임.
"""
from __future__ import annotations

from aifixr.shared.email import GmailMailer, GmailSettings


class GmailInvitationEmailSender:
    def __init__(self) -> None:
        self._mailer = GmailMailer(GmailSettings.from_env())

    async def send_invitation_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str | None:
        return await self._mailer.send(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            attachments=attachments,
        )
