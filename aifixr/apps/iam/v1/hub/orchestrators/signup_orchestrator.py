"""
회원가입 플로우 오케스트레이터.
라우터 → 오케스트레이터 → 서비스(spokes). DB 세션은 라우터에서 주입.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.transfers.signup import (
    DataContractConsentRequest,
    DataContractConsentResponse,
    GoogleSignupSubmitRequest,
    SignupContextResponse,
    SignupSubmitRequest,
    SignupSubmitResponse,
)
from aifixr.apps.iam.v1.spokes.services import SignupService


class SignupOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._service = SignupService(db)

    async def get_signup_context(self, invite_token: str) -> SignupContextResponse:
        return await self._service.get_signup_context(invite_token)

    async def contract_consent(
        self,
        invite_token: str,
        body: DataContractConsentRequest,
    ) -> DataContractConsentResponse:
        return await self._service.contract_consent(invite_token, body)

    async def submit_signup(
        self,
        invite_token: str,
        body: SignupSubmitRequest,
    ) -> SignupSubmitResponse:
        return await self._service.submit_signup(invite_token, body)

    async def submit_google_signup(
        self,
        invite_token: str,
        body: GoogleSignupSubmitRequest,
    ) -> SignupSubmitResponse:
        return await self._service.submit_google_signup(invite_token, body)
