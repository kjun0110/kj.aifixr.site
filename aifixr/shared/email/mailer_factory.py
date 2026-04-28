"""
MAIL_PROVIDER 환경 변수로 Gmail / SMTP 메일러 선택.
초대 앱의 INVITATION_MAIL_PROVIDER 와 별도로, 공통 발송에 직접 쓸 때 사용.
"""
from __future__ import annotations

import os
from typing import Protocol

from .gmail_mailer import GmailMailer, GmailSettings
from .smtp_mailer import SmtpMailer, SmtpSettings


class Mailer(Protocol):
    async def send(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str: ...


def get_mailer() -> Mailer:
    """
    MAIL_PROVIDER 값에 따라 메일러 선택.
    - gmail: Gmail API (OAuth refresh + gmail.send)
    - smtp (default): SMTP
    """
    provider = os.getenv("MAIL_PROVIDER", "smtp").strip().lower()
    if provider in {"gmail", "gmail_api", "gmailapi"}:
        return GmailMailer(GmailSettings.from_env())
    return SmtpMailer(SmtpSettings.from_env())
