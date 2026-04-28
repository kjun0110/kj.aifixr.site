"""
원청 포털 — 데이터뷰 Tier0「담당자 정보」: 로그인 본인 + 동일 법인 구매팀.
인증: 게이트웨이·프론트와 동일하게 X-Actor-User-Id (+ Bearer).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from aifixr.apps.iam.v1.models.bases import IamOprProfile, IamUser
from aifixr.apps.iam.v1.models.enums import IamOprDepartment, IamUserType
from aifixr.apps.iam.v1.models.transfers.opr_data_view_contacts import (
    OprDataViewContactRow,
    OprDataViewContactsResponse,
)
from aifixr.core.database import get_db

router = APIRouter(prefix="/opr", tags=["iam-opr-profile"])


@router.get(
    "/data-view/contacts",
    response_model=OprDataViewContactsResponse,
    summary="데이터뷰 담당자 — 본인 + 구매팀",
    description=(
        "로그인 원청 사용자(opr_profiles) 1행 후, 같은 opr_company_org_id 의 "
        "department=purchase 인 프로필을 이름순으로 붙입니다(본인은 구매팀 목록에서 제외)."
    ),
)
async def get_opr_data_view_contacts(
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> OprDataViewContactsResponse:
    user_r = await db.execute(select(IamUser).where(IamUser.id == x_actor_user_id))
    user = user_r.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    if user.user_type != IamUserType.OPR.value:
        raise HTTPException(status_code=403, detail="원청 계정만 조회할 수 있습니다.")

    prof_r = await db.execute(
        select(IamOprProfile).where(IamOprProfile.user_id == x_actor_user_id)
    )
    self_p = prof_r.scalar_one_or_none()
    if self_p is None:
        return OprDataViewContactsResponse(rows=[])

    def row_from(p: IamOprProfile, *, is_self: bool) -> OprDataViewContactRow:
        return OprDataViewContactRow(
            user_id=p.user_id,
            employee_id=(p.employee_id or "").strip() or None,
            department_name=(p.department_name or "").strip() or None,
            position=(p.position or "").strip() or None,
            name=(p.name or "").strip() or f"사용자 #{p.user_id}",
            email=(p.email or "").strip() or None,
            contact=(p.contact or "").strip() or None,
            is_self=is_self,
        )

    rows: list[OprDataViewContactRow] = [row_from(self_p, is_self=True)]

    pur_r = await db.execute(
        select(IamOprProfile)
        .where(
            IamOprProfile.opr_company_org_id == self_p.opr_company_org_id,
            IamOprProfile.department == IamOprDepartment.PURCHASE.value,
            IamOprProfile.user_id != x_actor_user_id,
        )
        .order_by(IamOprProfile.name, IamOprProfile.id)
    )
    for p in pur_r.scalars().all():
        rows.append(row_from(p, is_self=False))

    return OprDataViewContactsResponse(rows=rows)
