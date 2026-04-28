"""
협력사 가입 신청 CRUD.
생성(초안/미니멀/풀), 조회, 상태 변경.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.iam.v1.models.bases import IamSupplierSignupRequest
from aifixr.apps.iam.v1.models.enums import IamSignupRequestStatus


class SignupRequestRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def map_pending_signup_id_by_invitation_ids(
        self,
        invitation_ids: list[int],
    ) -> dict[int, int]:
        """초대별 승인 대기(pending_approval) 가입 신청 id. 여러 건이면 가장 최근 id."""
        if not invitation_ids:
            return {}
        q = (
            select(
                IamSupplierSignupRequest.invitation_id,
                func.max(IamSupplierSignupRequest.id).label("max_id"),
            )
            .where(
                IamSupplierSignupRequest.invitation_id.in_(invitation_ids),
                IamSupplierSignupRequest.status == IamSignupRequestStatus.PENDING_APPROVAL.value,
            )
            .group_by(IamSupplierSignupRequest.invitation_id)
        )
        result = await self._db.execute(q)
        return {int(row.invitation_id): int(row.max_id) for row in result.all()}

    async def get_by_invitation_id(
        self,
        invitation_id: int,
        *,
        status: str | None = None,
    ) -> IamSupplierSignupRequest | None:
        """해당 초대에 대한 신청 1건 (옵션: status 필터)."""
        q = select(IamSupplierSignupRequest).where(
            IamSupplierSignupRequest.invitation_id == invitation_id,
        )
        if status is not None:
            q = q.where(IamSupplierSignupRequest.status == status)
        q = q.order_by(IamSupplierSignupRequest.id.desc()).limit(1)
        result = await self._db.execute(q)
        return result.scalar_one_or_none()

    async def create_minimal_for_existing_company(
        self,
        invitation_id: int,
        *,
        login_id: str,
        company_name: str,
        name: str,
        email: str,
        data_contract_revision_id: Optional[int],
        data_contract_consented_at: datetime,
    ) -> IamSupplierSignupRequest:
        """이미 DB에 있는 회사: 컨트랙트만 맺고 직상위 알림용 미니멀 신청 행 생성. login_id는 승인 시 필요."""
        row = IamSupplierSignupRequest(
            invitation_id=invitation_id,
            status=IamSignupRequestStatus.PENDING_APPROVAL.value,
            login_id=login_id,
            company_name=company_name,
            name=name,
            email=email,
            data_contract_revision_id=data_contract_revision_id,
            data_contract_consented_at=data_contract_consented_at,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def create_draft_with_contract(
        self,
        invitation_id: int,
        *,
        signature_name: str,
        data_contract_revision_id: Optional[int],
        data_contract_consented_at: datetime,
    ) -> IamSupplierSignupRequest:
        """신규 회사: 컨트랙트만 동의한 초안. 다음 단계에서 회원가입 폼 제출 시 채움."""
        row = IamSupplierSignupRequest(
            invitation_id=invitation_id,
            status=IamSignupRequestStatus.DRAFT.value,
            name=signature_name,
            data_contract_revision_id=data_contract_revision_id,
            data_contract_consented_at=data_contract_consented_at,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def update_to_submitted(
        self,
        signup_request_id: int,
        *,
        login_id: str,
        password_hash: str,
        company_name: str,
        rep_name: str,
        business_reg_no: str,
        address: str,
        name: str,
        contact: str,
        email: str,
        department_name: str | None = None,
        position: str | None = None,
        country_location: str | None = None,
    ) -> IamSupplierSignupRequest | None:
        """초안 행을 회원가입 폼 값으로 채우고 pending_approval 로 전환."""
        result = await self._db.execute(
            select(IamSupplierSignupRequest).where(
                IamSupplierSignupRequest.id == signup_request_id,
                IamSupplierSignupRequest.status == IamSignupRequestStatus.DRAFT.value,
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        row.login_id = login_id
        row.password_hash = password_hash
        row.company_name = company_name
        row.rep_name = rep_name
        row.business_reg_no = business_reg_no
        row.address = address
        row.country_location = country_location
        row.name = name
        row.contact = contact
        row.email = email
        row.department_name = department_name
        row.position = position
        row.status = IamSignupRequestStatus.PENDING_APPROVAL.value
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def create_full_submitted(
        self,
        invitation_id: int,
        *,
        login_id: str,
        password_hash: str,
        company_name: str,
        rep_name: str,
        business_reg_no: str,
        address: str,
        name: str,
        contact: str,
        email: str,
        department_name: str | None = None,
        position: str | None = None,
        country_location: str | None = None,
        data_contract_revision_id: Optional[int],
        data_contract_consented_at: datetime,
    ) -> IamSupplierSignupRequest:
        """컨트랙트 단계를 건너뛴 경우(또는 직접 제출): 풀 정보로 pending_approval 행 생성."""
        row = IamSupplierSignupRequest(
            invitation_id=invitation_id,
            status=IamSignupRequestStatus.PENDING_APPROVAL.value,
            login_id=login_id,
            password_hash=password_hash,
            company_name=company_name,
            rep_name=rep_name,
            business_reg_no=business_reg_no,
            address=address,
            country_location=country_location,
            name=name,
            contact=contact,
            email=email,
            department_name=department_name,
            position=position,
            data_contract_revision_id=data_contract_revision_id,
            data_contract_consented_at=data_contract_consented_at,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def update_to_submitted_with_oauth(
        self,
        signup_request_id: int,
        *,
        login_id: str,
        company_name: str,
        rep_name: str,
        business_reg_no: str,
        address: str,
        name: str,
        contact: str,
        email: str,
        department_name: str | None,
        position: str | None,
        country_location: str | None = None,
        oauth_provider: str,
        oauth_provider_user_id: str,
        oauth_provider_email: str,
        oauth_scope: str | None,
        oauth_refresh_token_encrypted: str,
    ) -> IamSupplierSignupRequest | None:
        """초안 행을 Google OAuth 회원가입 폼 값으로 채우고 pending_approval 로 전환."""
        result = await self._db.execute(
            select(IamSupplierSignupRequest).where(
                IamSupplierSignupRequest.id == signup_request_id,
                IamSupplierSignupRequest.status == IamSignupRequestStatus.DRAFT.value,
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        row.login_id = login_id
        row.password_hash = None
        row.company_name = company_name
        row.rep_name = rep_name
        row.business_reg_no = business_reg_no
        row.address = address
        row.country_location = country_location
        row.name = name
        row.contact = contact
        row.email = email
        row.department_name = department_name
        row.position = position
        row.oauth_provider = oauth_provider
        row.oauth_provider_user_id = oauth_provider_user_id
        row.oauth_provider_email = oauth_provider_email
        row.oauth_scope = oauth_scope
        row.oauth_refresh_token_encrypted = oauth_refresh_token_encrypted
        row.status = IamSignupRequestStatus.PENDING_APPROVAL.value
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def create_full_submitted_with_oauth(
        self,
        invitation_id: int,
        *,
        login_id: str,
        company_name: str,
        rep_name: str,
        business_reg_no: str,
        address: str,
        name: str,
        contact: str,
        email: str,
        department_name: str | None,
        position: str | None,
        country_location: str | None = None,
        data_contract_revision_id: Optional[int],
        data_contract_consented_at: datetime,
        oauth_provider: str,
        oauth_provider_user_id: str,
        oauth_provider_email: str,
        oauth_scope: str | None,
        oauth_refresh_token_encrypted: str,
    ) -> IamSupplierSignupRequest:
        """컨트랙트 단계를 건너뛴 경우: Google OAuth 풀 정보로 pending_approval 행 생성."""
        row = IamSupplierSignupRequest(
            invitation_id=invitation_id,
            status=IamSignupRequestStatus.PENDING_APPROVAL.value,
            login_id=login_id,
            password_hash=None,
            company_name=company_name,
            rep_name=rep_name,
            business_reg_no=business_reg_no,
            address=address,
            country_location=country_location,
            name=name,
            contact=contact,
            email=email,
            department_name=department_name,
            position=position,
            data_contract_revision_id=data_contract_revision_id,
            data_contract_consented_at=data_contract_consented_at,
            oauth_provider=oauth_provider,
            oauth_provider_user_id=oauth_provider_user_id,
            oauth_provider_email=oauth_provider_email,
            oauth_scope=oauth_scope,
            oauth_refresh_token_encrypted=oauth_refresh_token_encrypted,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def get_by_id(self, signup_request_id: int) -> IamSupplierSignupRequest | None:
        result = await self._db.execute(
            select(IamSupplierSignupRequest).where(IamSupplierSignupRequest.id == signup_request_id)
        )
        return result.scalar_one_or_none()

    async def get_earliest_pending_signup_id_for_review_slot(
        self,
        *,
        inviter_user_id: int,
        product_variant_id: int,
        parent_supply_chain_node_id: int | None,
    ) -> int | None:
        """
        동일 초대 발송자·동일 세부제품·동일 부모 노드(1차면 NULL) 슬롯에서
        승인 대기(PENDING_APPROVAL) 중 가장 먼저 큐에 온 신청의 id.

        승인 API는 이 id와 일치할 때만 처리하도록 해 제출(대기) 순서를 강제한다.
        반려는 순서 제한 없음.
        """
        inv = InvInvitation
        req = IamSupplierSignupRequest
        if parent_supply_chain_node_id is None:
            parent_cond = inv.parent_supply_chain_node_id.is_(None)
        else:
            parent_cond = inv.parent_supply_chain_node_id == parent_supply_chain_node_id

        q = (
            select(req.id)
            .join(inv, req.invitation_id == inv.id)
            .where(
                req.status == IamSignupRequestStatus.PENDING_APPROVAL.value,
                inv.inviter_user_id == inviter_user_id,
                inv.product_variant_id == product_variant_id,
                parent_cond,
            )
            .order_by(req.id.asc())
            .limit(1)
        )
        result = await self._db.execute(q)
        return result.scalar_one_or_none()

    async def mark_approved(
        self,
        signup_request_id: int,
        *,
        reviewed_by_user_id: int,
        reviewed_at: datetime,
    ) -> IamSupplierSignupRequest | None:
        row = await self.get_by_id(signup_request_id)
        if row is None or row.status != IamSignupRequestStatus.PENDING_APPROVAL.value:
            return None
        row.status = IamSignupRequestStatus.APPROVED.value
        row.reviewed_by_user_id = reviewed_by_user_id
        row.reviewed_at = reviewed_at
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def get_status_map_for_ids(self, signup_request_ids: list[int]) -> dict[int, str]:
        """알림 목록 등에서 가입 신청 처리 여부를 조인할 때 사용."""
        if not signup_request_ids:
            return {}
        q = select(IamSupplierSignupRequest.id, IamSupplierSignupRequest.status).where(
            IamSupplierSignupRequest.id.in_(signup_request_ids)
        )
        result = await self._db.execute(q)
        return {int(i): str(s) for i, s in result.all()}

    async def mark_rejected(
        self,
        signup_request_id: int,
        *,
        reviewed_by_user_id: int,
        reviewed_at: datetime,
        rejection_reason: str | None,
    ) -> IamSupplierSignupRequest | None:
        row = await self.get_by_id(signup_request_id)
        if row is None or row.status != IamSignupRequestStatus.PENDING_APPROVAL.value:
            return None
        row.status = IamSignupRequestStatus.REJECTED.value
        row.reviewed_by_user_id = reviewed_by_user_id
        row.reviewed_at = reviewed_at
        row.rejection_reason = rejection_reason
        await self._db.flush()
        await self._db.refresh(row)
        return row
