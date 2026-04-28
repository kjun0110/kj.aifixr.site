"""
Gmail API 발송 (OAuth refresh token + gmail.send 스코프).

- 토큰에 연결된 계정의 주소를 `users.getProfile(userId="me")` 로 자동 조회해서 발신자로 사용.
"""
from __future__ import annotations

import asyncio
import base64
import os
import threading
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr


_DEFAULT_SENDER_NAME = "KJ"


@dataclass(frozen=True)
class GmailSettings:
    client_id: str
    client_secret: str
    refresh_token: str
    sender_name: str = _DEFAULT_SENDER_NAME
    sender_email: str | None = None

    @staticmethod
    def from_env() -> "GmailSettings":
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()
        sender_name = (
            os.getenv("GOOGLE_SENDER_NAME", _DEFAULT_SENDER_NAME).strip()
            or _DEFAULT_SENDER_NAME
        )
        sender_email = os.getenv("GOOGLE_SENDER_EMAIL", "").strip() or None

        if not client_id:
            raise ValueError("GOOGLE_CLIENT_ID is required")
        if not client_secret:
            raise ValueError("GOOGLE_CLIENT_SECRET is required")
        if not refresh_token:
            raise ValueError("GOOGLE_REFRESH_TOKEN is required")

        return GmailSettings(
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
            sender_name=sender_name,
            sender_email=sender_email,
        )


class GmailMailer:
    """
    Gmail API 기반 메일 발송.
    - Gmail '보낸편지함'에 발송 기록이 남는다.
    - 반환값은 Gmail messageId (DB의 gmail_message_id에 저장하기 적합)
    """

    _SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

    def __init__(self, settings: GmailSettings) -> None:
        self._settings = settings
        self._cached_profile_email: str | None = None
        self._profile_lock = threading.Lock()

    def _build_service(self):
        try:
            from google.oauth2.credentials import Credentials  # type: ignore[import-not-found]
            from googleapiclient.discovery import build  # type: ignore[import-not-found]
        except Exception as e:
            raise RuntimeError(
                "Failed to import Google API libraries. "
                "Please verify google-auth/google-api-python-client/cryptography installation."
            ) from e

        creds = Credentials(
            token=None,
            refresh_token=self._settings.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self._settings.client_id,
            client_secret=self._settings.client_secret,
            scopes=self._SCOPES,
        )
        return build("gmail", "v1", credentials=creds, cache_discovery=False)

    def _resolve_sender_email(self, service) -> str:
        if self._settings.sender_email:
            return self._settings.sender_email

        with self._profile_lock:
            if self._cached_profile_email:
                return self._cached_profile_email

        prof = service.users().getProfile(userId="me").execute()
        email = (prof.get("emailAddress") or "").strip()
        if not email:
            raise RuntimeError(
                "Gmail getProfile did not return emailAddress. "
                "Use a refresh token for a valid Gmail user."
            )
        with self._profile_lock:
            self._cached_profile_email = email
        return email

    def _send_sync(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None,
    ) -> str:
        """google-api-python-client 호출은 동기·블로킹 → 이벤트 루프 밖에서 실행."""
        service = self._build_service()
        from_addr = self._resolve_sender_email(service)

        msg = EmailMessage()
        msg["From"] = formataddr((self._settings.sender_name, from_addr))
        msg["To"] = to_email
        msg["Subject"] = subject
        # HTML 형식으로 본문 설정 (링크가 클릭 가능하도록)
        msg.set_content(text_body, subtype='html')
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

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        resp = (
            service.users()
            .messages()
            .send(userId="me", body={"raw": raw})
            .execute()
        )
        message_id = resp.get("id")
        if not message_id:
            raise RuntimeError("Gmail send succeeded but no message id returned")
        return str(message_id)

    async def send(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        attachments: list[tuple[str, bytes]] | None = None,
    ) -> str:
        return await asyncio.to_thread(
            self._send_sync,
            to_email,
            subject,
            text_body,
            attachments,
        )
