"""
동일 부모·동일 협력사에 대한 중복 opr_supply_chain_nodes 행을 한 건으로 합친다.

프로젝트 공급망 API, 원청 데이터 관리 월별 overview 등에서 공통 사용.
"""
from __future__ import annotations

from collections import defaultdict

from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus


def _status_rank(status: str) -> int:
    return {
        SupplyChainNodeStatus.APPROVED.value: 4,
        SupplyChainNodeStatus.SIGNED_UP.value: 3,
        SupplyChainNodeStatus.INVITED.value: 2,
        SupplyChainNodeStatus.ADDED.value: 1,
    }.get(status, 0)


def dedupe_supply_chain_nodes_for_tree(
    nodes: list[SupplyChainNode],
) -> tuple[list[SupplyChainNode], dict[int, int | None]]:
    """
    동일 공급망 슬롯(같은 부모 협력사 아래 같은 협력사)에 행이 여러 개면 가입·승인 진행도가 높은 노드만 남긴다.

    부모를 노드 PK가 아니라 **부모 협력사 ID**로 식별한다. 세부제품(BOM)이 여러 개일 때 부모 노드 PK가
    BOM마다 달라도 같은 트리 위치면 한 건으로 합쳐진다. (등록만 + 가입완료 중복, 다이어그램 전체 보기)

    제거된 노드를 부모로 가리키던 자식은 부모 ID를 승인(우선) 노드로 리맵한다.
    """
    by_id: dict[int, SupplyChainNode] = {n.id: n for n in nodes}

    def _group_key(n: SupplyChainNode) -> tuple:
        if n.supply_chain_node_id is None:
            return (0, n.supplier_id)
        p = by_id.get(n.supply_chain_node_id)
        if p is None:
            return ("orphan", n.supply_chain_node_id, n.supplier_id)
        return (p.supplier_id, n.supplier_id)

    groups: dict[tuple, list[SupplyChainNode]] = defaultdict(list)
    for n in nodes:
        groups[_group_key(n)].append(n)

    id_remap: dict[int, int] = {}
    survivors: list[SupplyChainNode] = []
    for group in groups.values():
        if len(group) == 1:
            survivors.append(group[0])
            continue
        winner = max(group, key=lambda n: (_status_rank(n.status), n.id))
        for n in group:
            if n.id != winner.id:
                id_remap[n.id] = winner.id
        survivors.append(winner)

    def _resolve_parent(pid: int | None) -> int | None:
        while pid is not None and pid in id_remap:
            pid = id_remap[pid]
        return pid

    parent_by_node_id: dict[int, int | None] = {
        n.id: _resolve_parent(n.supply_chain_node_id) for n in survivors
    }
    survivors.sort(key=lambda n: (n.tier or 0, n.id))
    return survivors, parent_by_node_id


def _display_name_for_dedupe(n: SupplyChainNode) -> str:
    """동일 부모 아래 같은 표시명이면 다른 supplier_id 행으로 중복될 수 있음 — 이름 기준 2차 병합용."""
    sup = n.supplier
    if sup is not None:
        name = (sup.name or "").strip().lower()
        if name:
            return name
        code = (sup.code or "").strip().lower()
        if code:
            return code
    return f"#{n.supplier_id}"


def dedupe_supply_chain_nodes_same_parent_same_display_name(
    nodes: list[SupplyChainNode],
) -> tuple[list[SupplyChainNode], dict[int, int | None]]:
    """
    동일 부모 노드 PK + 동일 협력사 표시명인데 supplier_id만 다른 중복 행을 한 건으로 합친다.
    (data_mgmt 월별 트리 등 — 1차 dedupe 이후에 호출)
    """
    groups: dict[tuple[int | None, str], list[SupplyChainNode]] = defaultdict(list)
    for n in nodes:
        key = (n.supply_chain_node_id, _display_name_for_dedupe(n))
        groups[key].append(n)

    id_remap: dict[int, int] = {}
    survivors: list[SupplyChainNode] = []
    for group in groups.values():
        if len(group) == 1:
            survivors.append(group[0])
            continue
        winner = max(group, key=lambda n: (_status_rank(n.status), n.id))
        for n in group:
            if n.id != winner.id:
                id_remap[n.id] = winner.id
        survivors.append(winner)

    def _resolve_parent(pid: int | None) -> int | None:
        while pid is not None and pid in id_remap:
            pid = id_remap[pid]
        return pid

    parent_by_node_id: dict[int, int | None] = {
        n.id: _resolve_parent(n.supply_chain_node_id) for n in survivors
    }
    survivors.sort(key=lambda n: (n.tier or 0, n.id))
    return survivors, parent_by_node_id
