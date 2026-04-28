"""
협력사 프로필 조회.
'기존 회사명 + 담당자 이메일' 2개가 일치하면 컨트랙트만 플로우(need_full_signup=False).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.bases import IamSupplierProfile


class SupProfileRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_user_id(self, user_id: int) -> IamSupplierProfile | None:
        q = select(IamSupplierProfile).where(IamSupplierProfile.user_id == user_id).limit(1)
        result = await self._db.execute(q)
        return result.scalar_one_or_none()

    async def list_by_user_id(self, user_id: int) -> list[IamSupplierProfile]:
        """사용자가 참여 중인 모든 프로젝트의 프로필 목록 조회"""
        q = select(IamSupplierProfile).where(IamSupplierProfile.user_id == user_id)
        result = await self._db.execute(q)
        return list(result.scalars().all())

    async def find_existing_for_invitation(
        self,
        project_id: int,
        invitee_email: str | None,
        invitee_company_hint: str | None,
        invitee_name: str | None,
    ) -> IamSupplierProfile | None:
        """
        회사명·담당자 이메일 **2개**가 초대와 일치하는 프로필이 있으면 반환 (모든 프로젝트 검색).
        2개가 일치하면 컨트랙트만 맺고 직상위 승인/반려 알림으로 보냄 (need_full_signup=False).
        하나라도 없거나 다르면 신규로 보고 회원가입 폼 필요.
        담당자명(invitee_name)은 매칭에 사용하지 않음 (동일 회사·이메일이면 담당자가 바뀌어도 기존 사용자로 간주).
        
        NOTE: project_id는 참조용으로만 받고 WHERE 조건에는 사용하지 않음 (멀티 프로젝트 지원).
        """
        if not invitee_email or not invitee_company_hint:
            return None
        q = (
            select(IamSupplierProfile)
            .where(IamSupplierProfile.company_name == invitee_company_hint)
            .where(IamSupplierProfile.email == invitee_email)
            .limit(1)
        )
        result = await self._db.execute(q)
        return result.scalar_one_or_none()

    async def create_profile(
        self,
        *,
        user_id: int,
        project_id: int,
        supplier_id: int,
        sup_signup_request_id: int | None,
        business_reg_no: str,
        company_name: str,
        department_name: str | None,
        position: str | None,
        name: str,
        email: str | None,
        contact: str | None,
        data_contract_revision_id: int | None,
    ) -> IamSupplierProfile:
        row = IamSupplierProfile(
            user_id=user_id,
            project_id=project_id,
            supplier_id=supplier_id,
            sup_signup_request_id=sup_signup_request_id,
            business_reg_no=business_reg_no,
            company_name=company_name,
            department_name=department_name,
            position=position,
            name=name,
            email=email,
            contact=contact,
            data_contract_revision_id=data_contract_revision_id,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row
