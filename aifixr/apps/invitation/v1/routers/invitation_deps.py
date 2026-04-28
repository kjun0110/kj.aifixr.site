"""
초대 API FastAPI Depends — 헤더·DB에서 InvitationActorContext 조립.
"""
from __future__ import annotations

from collections.abc import Sequence

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.iam.v1.models.bases import IamUser
from aifixr.apps.iam.v1.models.bases.sup_profile import IamSupplierProfile
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.core.database import get_db


def _supplier_id_for_project(
    profiles: Sequence[IamSupplierProfile],
    project_id: int | None,
) -> int | None:
    """협력사 1:N 프로젝트: URL/헤더의 프로젝트와 일치하는 sup_profiles.supplier_id 선택."""
    if not profiles:
        return None
    if project_id is not None and project_id >= 1:
        for p in profiles:
            if int(p.project_id) == int(project_id):
                return int(p.supplier_id)
    return int(profiles[0].supplier_id)


async def get_invitation_actor(
    x_actor_user_id: int | None = Header(None, alias="X-Actor-User-Id"),
    x_actor_project_id: int | None = Header(None, alias="X-Actor-Project-Id"),
    db: AsyncSession = Depends(get_db),
) -> InvitationActorContext:
    if x_actor_user_id is None or x_actor_user_id < 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Actor-User-Id 헤더가 필요합니다. (JWT 연동 후 제거 예정)",
        )
    q = (
        select(IamUser)
        .where(IamUser.id == x_actor_user_id)
        .options(
            selectinload(IamUser.opr_profile),
            selectinload(IamUser.supplier_profiles),
        )
    )
    r = await db.execute(q)
    user = r.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")

    dept = user.opr_profile.department if user.opr_profile else None
    # 협력사는 여러 프로젝트 참여 가능 (1:N). 기본은 첫 프로필이나,
    # 프론트가 X-Actor-Project-Id(예: /projects/1)를 보내면 해당 프로젝트의 supplier_id 사용(PCF·공급망 노드 일치).
    sup_id = _supplier_id_for_project(
        list(user.supplier_profiles),
        x_actor_project_id,
    )
    return InvitationActorContext(
        user_id=user.id,
        user_type=user.user_type,
        opr_department=dept,
        supplier_id=sup_id,
    )
