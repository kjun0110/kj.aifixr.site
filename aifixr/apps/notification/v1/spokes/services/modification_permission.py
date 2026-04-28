"""
수정요청 권한: 직상위→직하위, 1차(tier1)는 하위 전체, 원청(OPR)은 트리 내 전체.

규칙 기반 검증 — spokes/services.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode


async def _nodes_for_product_variant(
    db: AsyncSession, product_variant_id: int
) -> list[SupplyChainNode]:
    r = await db.execute(
        select(SupplyChainNode)
        .where(SupplyChainNode.product_variant_id == product_variant_id)
        .options(selectinload(SupplyChainNode.supplier))
    )
    return list(r.scalars().unique().all())


def _collect_descendant_supplier_ids(
    nodes: list[SupplyChainNode],
    root_id: int,
) -> set[int]:
    by_parent: dict[int | None, list[SupplyChainNode]] = {}
    for n in nodes:
        by_parent.setdefault(n.supply_chain_node_id, []).append(n)
    out: set[int] = set()
    stack = list(by_parent.get(root_id, []))
    while stack:
        cur = stack.pop()
        out.add(cur.supplier_id)
        stack.extend(by_parent.get(cur.id, []))
    return out


async def can_send_modification_request(
    db: AsyncSession,
    *,
    product_variant_id: int,
    from_supplier_id: int | None,
    to_supplier_id: int,
    actor_is_opr: bool,
) -> bool:
    nodes = await _nodes_for_product_variant(db, product_variant_id)
    if not nodes:
        return False

    if actor_is_opr:
        return any(n.supplier_id == to_supplier_id for n in nodes)

    if from_supplier_id is None:
        return False

    by_id = {n.id: n for n in nodes}

    # 직상위 → 직하위
    for n in nodes:
        if n.supplier_id != to_supplier_id:
            continue
        pid = n.supply_chain_node_id
        if pid is not None and pid in by_id and by_id[pid].supplier_id == from_supplier_id:
            return True

    # 1차(tier==1) 협력사: 해당 노드 하위 전체
    for n in nodes:
        if n.tier == 1 and n.supplier_id == from_supplier_id:
            desc = _collect_descendant_supplier_ids(nodes, n.id)
            if to_supplier_id in desc:
                return True

    return False
