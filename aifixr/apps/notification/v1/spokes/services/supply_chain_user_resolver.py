"""
공급망 노드 조상 체인 → (project_id, supplier_id)별 협력사 사용자 ID 수집.
원청(Opr) 사용자는 NOTIFY_BROADCAST_INCLUDE_OPR=true 일 때만 포함.

규칙 기반 알림 대상 해석 — spokes/services.
"""
from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.iam.v1.models.bases import IamSupplierProfile, IamUser
from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode


async def _load_node(db: AsyncSession, node_id: int) -> SupplyChainNode | None:
    r = await db.execute(
        select(SupplyChainNode)
        .where(SupplyChainNode.id == node_id)
        .options(selectinload(SupplyChainNode.parent)),
    )
    return r.scalar_one_or_none()


async def list_ancestor_nodes(db: AsyncSession, start_node_id: int) -> list[SupplyChainNode]:
    """start_node_id 노드부터 루트(상위 없음)까지 포함한 리스트."""
    out: list[SupplyChainNode] = []
    cur_id: int | None = start_node_id
    seen: set[int] = set()
    while cur_id is not None and cur_id not in seen:
        seen.add(cur_id)
        node = await _load_node(db, cur_id)
        if node is None:
            break
        out.append(node)
        cur_id = node.supply_chain_node_id
    return out


async def list_user_ids_for_supplier_project(
    db: AsyncSession,
    project_id: int,
    supplier_id: int,
) -> list[int]:
    q = select(IamSupplierProfile.user_id).where(
        IamSupplierProfile.project_id == project_id,
        IamSupplierProfile.supplier_id == supplier_id,
    )
    r = await db.execute(q)
    return [row[0] for row in r.all()]


async def list_all_upstream_user_ids_for_pcf_transfer(
    db: AsyncSession,
    *,
    project_id: int,
    child_supply_chain_node_id: int,
) -> set[int]:
    """
    하위 노드가 전송 완료했을 때 알림 대상: 직상위 체인의 협력사 사용자 + 활성 원청(OPR) 사용자.
    1차(부모 NULL)는 협력사 조상 없이 원청만(및 동일 프로젝트 상위가 없음).
    """
    uids: set[int] = set()
    child = await _load_node(db, child_supply_chain_node_id)
    if child is None:
        return uids
    parent_id = child.supply_chain_node_id
    if parent_id is not None:
        for node in await list_ancestor_nodes(db, parent_id):
            for uid in await list_user_ids_for_supplier_project(db, project_id, node.supplier_id):
                uids.add(uid)
    opr_q = select(IamUser.id).where(
        IamUser.user_type == IamUserType.OPR.value,
        IamUser.is_active.is_(True),
    )
    r = await db.execute(opr_q)
    for row in r.all():
        uids.add(row[0])
    return uids


async def list_active_opr_user_ids(db: AsyncSession) -> set[int]:
    """활성 원청(Opr) 사용자 id — 협력사 공급망 진입 브로드캐스트 등에서 상류 알림용."""
    q = select(IamUser.id).where(
        IamUser.user_type == IamUserType.OPR.value,
        IamUser.is_active.is_(True),
    )
    r = await db.execute(q)
    return {int(row[0]) for row in r.all()}


async def list_upstream_user_ids_for_invitation_parent(
    db: AsyncSession,
    *,
    project_id: int,
    parent_supply_chain_node_id: int | None,
) -> set[int]:
    """
    초대의 parent_supply_chain_node_id 기준 조상 체인에 있는 협력사 사용자.
    parent 가 NULL(1차 자리 초대)이면 조상 협력사 없음 → OPR 옵션만.
    """
    uids: set[int] = set()
    if parent_supply_chain_node_id is not None:
        for node in await list_ancestor_nodes(db, parent_supply_chain_node_id):
            for uid in await list_user_ids_for_supplier_project(db, project_id, node.supplier_id):
                uids.add(uid)
    if os.getenv("NOTIFY_BROADCAST_INCLUDE_OPR", "").strip().lower() in ("1", "true", "yes"):
        q = select(IamUser.id).where(
            IamUser.user_type == IamUserType.OPR.value,
            IamUser.is_active.is_(True),
        )
        r = await db.execute(q)
        for row in r.all():
            uids.add(row[0])
    return uids


async def list_user_ids_for_supplier_descendants(
    db: AsyncSession,
    project_id: int,
    root_supplier_id: int,
) -> list[int]:
    """같은 project에서 supplier_id 가 root 인 모든 협력사 사용자."""
    q = select(IamSupplierProfile.user_id).where(
        IamSupplierProfile.project_id == project_id,
        IamSupplierProfile.supplier_id == root_supplier_id,
    )
    r = await db.execute(q)
    return [row[0] for row in r.all()]


async def list_all_reminder_candidate_user_ids(db: AsyncSession) -> list[int]:
    """매월 1일 등: 활성 협력사 사용자 + 활성 원청 사용자."""
    sup_q = (
        select(IamSupplierProfile.user_id)
        .join(IamUser, IamUser.id == IamSupplierProfile.user_id)
        .where(IamUser.is_active.is_(True))
    )
    opr_q = select(IamUser.id).where(
        IamUser.user_type == IamUserType.OPR.value,
        IamUser.is_active.is_(True),
    )
    ids: set[int] = set()
    r1 = await db.execute(sup_q)
    for row in r1.all():
        ids.add(row[0])
    r2 = await db.execute(opr_q)
    for row in r2.all():
        ids.add(row[0])
    return list(ids)
