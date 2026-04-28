"""SMTP 비동기 발송 (aiosmtplib). og shared 이전본 — KJ 기본 발신자 표시명 KJ."""
from __future__ import annotations

import os
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Optional

import aiosmtplib

_DEFAULT_FROM_NAME = "KJ"


@dataclass(frozen=True)
class SmtpSettings:
    host: str
    port: int
    username: Optional[str]
    password: Optional[str]
    use_tls: bool
    from_email: str
    from_name: str = _DEFAULT_FROM_NAME

    @staticmethod
    def from_env() -> "SmtpSettings":
        host = os.getenv("SMTP_HOST", "").strip()
        port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
        username = os.getenv("SMTP_USERNAME")
        password = os.getenv("SMTP_PASSWORD")
        use_tls = os.getenv("SMTP_TLS", "true").strip().lower() in {"1", "true", "yes", "y"}
        from_email = os.getenv("SMTP_FROM", "").strip()
        from_name = (
            os.getenv("SMTP_FROM_NAME", _DEFAULT_FROM_NAME).strip() or _DEFAULT_FROM_NAME
        )

        if not host:
            raise ValueError("SMTP_HOST is required")
        if not from_email:
            raise ValueError("SMTP_FROM is required")

        return SmtpSettings(
            host=host,
            port=port,
            username=username.strip() if isinstance(username, str) and username.strip() else None,
            password=password if isinstance(password, str) and password else None,
            use_tls=use_tls,
            from_email=from_email,
            from_name=from_name,
        )


class SmtpMailer:
    def __init__(self, settings: SmtpSettings) -> None:
        self._settings = settings

    async def send(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str:
        msg = EmailMessage()
        msg["From"] = formataddr((self._settings.from_name, self._settings.from_email))
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Message-ID"] = make_msgid()
        msg.set_content(text_body)
        if attachments:
            for filename, data in attachments:
                if not data:
                    continue
                safe_name = (filename or "attachment.pdf").strip() or "attachment.pdf"
                msg.add_attachment(
                    data,
                    maintype="application",
                    subtype="pdf",
                    filename=safe_name,
                )

        await aiosmtplib.send(
            msg,
            hostname=self._settings.host,
            port=self._settings.port,
            username=self._settings.username,
            password=self._settings.password,
            start_tls=self._settings.use_tls,
            timeout=30,
        )

        return str(msg["Message-ID"])
