"""
협력사용 프로젝트 목록 조회 API.
협력사 사용자가 참여 중인 프로젝트 목록을 조회합니다.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.iam.v1.hub.repositories import SupProfileRepository
from aifixr.apps.iam.v1.models.bases import IamOprProfile, IamUser
from aifixr.apps.supply_chain.v1.models.bases import (
    Branch,
    Customer,
    Organization,
    OprSupplyContract,
    Product,
    ProductVariant,
    Project,
    Supplier,
    SupSupplyContract,
    SupplyChainNode,
)
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.supply_chain.v1.spokes.services.supply_chain_node_code_service import (
    SupplyChainNodeCodeService,
)
from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.invitation.v1.models.enums import InvitationStatus
from aifixr.core.database import get_db

router = APIRouter(prefix="/supplier-projects", tags=["supplier-projects"])


def _format_ui_contract_period(start: date, end: date) -> str:
    """프로젝트 선택 카드 등: YYYY.MM ~ YYYY.MM"""
    return f"{start.year:04d}.{start.month:02d} ~ {end.year:04d}.{end.month:02d}"


async def _get_tier1_opr_supply_contract(
    db: AsyncSession,
    *,
    project_id: int,
    tier1_supplier_id: int,
    product_variant_id: int | None,
) -> OprSupplyContract | None:
    """원청–1차 협력사 계약 1건 (세부제품·협력사 ID 일치)."""
    if product_variant_id is None:
        return None
    r = await db.execute(
        select(OprSupplyContract).where(
            OprSupplyContract.project_id == project_id,
            OprSupplyContract.product_variant_id == product_variant_id,
            OprSupplyContract.tier1_supplier_id == tier1_supplier_id,
        ).limit(1)
    )
    return r.scalar_one_or_none()


async def _get_sup_supply_contract_for_node(
    db: AsyncSession,
    *,
    supply_chain_node_id: int | None,
) -> SupSupplyContract | None:
    """직상위 협력사가 직하위 등록 시 저장한 sup_supply_contracts (노드 1:1)."""
    if supply_chain_node_id is None:
        return None
    r = await db.execute(
        select(SupSupplyContract).where(
            SupSupplyContract.supply_chain_node_id == supply_chain_node_id,
        ).limit(1)
    )
    return r.scalar_one_or_none()


async def _resolve_sup_supply_contract_for_ui(
    db: AsyncSession,
    *,
    project_id: int,
    supplier_id: int,
    my_supply_chain_node_id: int | None,
    product_variant_id: int | None,
) -> SupSupplyContract | None:
    """
    협력사 카드/상세용 sup 공급계약.
    1) 내 노드 ID 1:1 매핑 우선
    2) 없으면 프로젝트+협력사(+변형) 기준으로 최근 노드의 계약 fallback
    """
    direct = await _get_sup_supply_contract_for_node(
        db, supply_chain_node_id=my_supply_chain_node_id
    )
    if direct is not None:
        return direct

    if product_variant_id is not None:
        r = await db.execute(
            select(SupSupplyContract)
            .join(
                SupplyChainNode,
                SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
            )
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supplier_id == supplier_id,
                SupplyChainNode.product_variant_id == product_variant_id,
            )
            .order_by(SupplyChainNode.id.desc())
            .limit(1)
        )
        row = r.scalar_one_or_none()
        if row is not None:
            return row

    r2 = await db.execute(
        select(SupSupplyContract)
        .join(
            SupplyChainNode,
            SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
        )
        .where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.supplier_id == supplier_id,
        )
        .order_by(SupplyChainNode.id.desc())
        .limit(1)
    )
    return r2.scalar_one_or_none()


async def _resolve_sup_supply_contract_from_invitation(
    db: AsyncSession,
    *,
    project_id: int,
    supplier_id: int,
    parent_supply_chain_node_id: int | None,
    product_variant_id: int | None,
) -> SupSupplyContract | None:
    """
    초대 컨텍스트(parent node) 기준으로 현재 협력사(child) 노드의 계약을 찾는다.
    직상위가 등록한 수주물품을 카드에 반영하기 위한 최우선 경로.
    """
    if parent_supply_chain_node_id is None:
        return None

    # 1) parent + supplier + variant 정확 매칭
    if product_variant_id is not None:
        q1 = (
            select(SupSupplyContract)
            .join(
                SupplyChainNode,
                SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
            )
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supply_chain_node_id == parent_supply_chain_node_id,
                SupplyChainNode.supplier_id == supplier_id,
                SupplyChainNode.product_variant_id == product_variant_id,
            )
            .order_by(SupplyChainNode.id.desc())
            .limit(1)
        )
        r1 = await db.execute(q1)
        row1 = r1.scalar_one_or_none()
        if row1 is not None:
            return row1

    # 2) parent + supplier (variant 불일치/누락 대비)
    q2 = (
        select(SupSupplyContract)
        .join(
            SupplyChainNode,
            SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
        )
        .where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.supply_chain_node_id == parent_supply_chain_node_id,
            SupplyChainNode.supplier_id == supplier_id,
        )
        .order_by(SupplyChainNode.id.desc())
        .limit(1)
    )
    r2 = await db.execute(q2)
    row2 = r2.scalar_one_or_none()
    if row2 is not None:
        return row2

    # 3) parent + variant (supplier 매핑 꼬임 대비 최후 fallback)
    if product_variant_id is not None:
        q3 = (
            select(SupSupplyContract)
            .join(
                SupplyChainNode,
                SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
            )
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supply_chain_node_id == parent_supply_chain_node_id,
                SupplyChainNode.product_variant_id == product_variant_id,
            )
            .order_by(SupplyChainNode.id.desc())
            .limit(1)
        )
        r3 = await db.execute(q3)
        row3 = r3.scalar_one_or_none()
        if row3 is not None:
            return row3

    return None


def _dedupe_int_ids_preserve_order(*ids: int | None) -> list[int]:
    out: list[int] = []
    seen: set[int] = set()
    for x in ids:
        if x is None or x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


async def _resolve_tier1_opr_contract_for_ui(
    db: AsyncSession,
    *,
    project_id: int,
    tier1_supplier_id: int,
    node_product_variant_id: int | None,
    hint_product_variant_id: int | None,
) -> OprSupplyContract | None:
    """
    카드/상세용 원청–1차 계약.
    노드 변형 → 초대 힌트 순으로 정확 매칭 후, 그래도 없으면 동일 프로젝트·협력사의 첫 계약 행.
    """
    for pv in _dedupe_int_ids_preserve_order(node_product_variant_id, hint_product_variant_id):
        c = await _get_tier1_opr_supply_contract(
            db,
            project_id=project_id,
            tier1_supplier_id=tier1_supplier_id,
            product_variant_id=pv,
        )
        if c is not None:
            return c
    r = await db.execute(
        select(OprSupplyContract)
        .where(
            OprSupplyContract.project_id == project_id,
            OprSupplyContract.tier1_supplier_id == tier1_supplier_id,
        )
        .order_by(OprSupplyContract.id.asc())
        .limit(1)
    )
    return r.scalar_one_or_none()


async def _resolve_contract_period_label(
    db: AsyncSession,
    *,
    project: Project,
    tier1_supplier_id: int,
    product_variant_id: int | None,
) -> str:
    """1차 공급 계약(세부제품·협력사 매칭) 우선, 없으면 프로젝트 기간."""
    row = await _get_tier1_opr_supply_contract(
        db,
        project_id=project.id,
        tier1_supplier_id=tier1_supplier_id,
        product_variant_id=product_variant_id,
    )
    if row is not None:
        return _format_ui_contract_period(row.contract_start, row.contract_end)
    return _format_ui_contract_period(project.start_date, project.end_date)


def _supplier_project_card_title(
    parent_company_name: str,
    supplied_item_name: str | None,
    *,
    tier_ui: str = "tier1",
) -> str:
    """
    협력사 포털 프로젝트 카드 제목.
    납품 품목명(sup_supply_contracts 등)이 있으면 `[직상위] {품목} 납품`.
    2·3차에서 품목을 못 찾을 때만 `[직상위] 직상위차사 수주제품 납품` placeholder.
    """
    parent = (parent_company_name or "").strip() or "알 수 없음"
    item = (supplied_item_name or "").strip()
    if item:
        return f"[{parent}] {item} 납품"
    if tier_ui in ("tier2", "tier3"):
        return f"[{parent}] 직상위차사 수주제품 납품"
    return f"[{parent}] 납품"


async def _resolve_supplied_item_name_for_card(
    db: AsyncSession,
    *,
    project: Project,
    tier1_supplier_id: int,
    product_variant_id: int | None,
    my_supply_chain_node_id: int | None,
) -> str | None:
    """원청–1차 계약(opr) 우선, 없으면 내 노드 직하위 계약(sup)."""
    opr = await _get_tier1_opr_supply_contract(
        db,
        project_id=project.id,
        tier1_supplier_id=tier1_supplier_id,
        product_variant_id=product_variant_id,
    )
    if opr is not None and (opr.supplied_item_name or "").strip():
        return opr.supplied_item_name.strip()
    if my_supply_chain_node_id is not None:
        r2 = await db.execute(
            select(SupSupplyContract.supplied_item_name).where(
                SupSupplyContract.supply_chain_node_id == my_supply_chain_node_id,
            ).limit(1)
        )
        raw2 = r2.scalar_one_or_none()
        if raw2 is not None:
            s2 = str(raw2).strip()
            if s2:
                return s2
    return None


async def _resolve_sup_item_under_same_parent_as_my_node(
    db: AsyncSession,
    *,
    project_id: int,
    profile_supplier_id: int,
    my_supply_chain_node_id: int | None,
    product_variant_id: int | None,
) -> str | None:
    """
    직상위 공급망 노드 아래에 매달린 '나'의 노드(중복 행 포함)에 붙은 sup_supply_contracts.supplied_item_name.
    직하위 등록 시 계약은 자식 노드 id에 1:1로 붙는데, 승인/재초대로 노드 id가 바뀌면
    현재 승인 노드에는 계약이 없고 예전 노드에만 있는 경우가 있어 parent_id로 묶어 찾는다.
    """
    if my_supply_chain_node_id is None:
        return None
    my_row = await db.get(SupplyChainNode, my_supply_chain_node_id)
    if my_row is None or my_row.project_id != project_id:
        return None
    parent_id = my_row.supply_chain_node_id
    if parent_id is None:
        return None

    def _q(with_variant: bool):
        q = (
            select(SupSupplyContract.supplied_item_name)
            .join(
                SupplyChainNode,
                SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
            )
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supplier_id == profile_supplier_id,
                SupplyChainNode.supply_chain_node_id == parent_id,
            )
        )
        if with_variant and product_variant_id is not None:
            q = q.where(SupplyChainNode.product_variant_id == product_variant_id)
        return q.order_by(SupplyChainNode.id.desc()).limit(1)

    for with_variant in (True, False):
        if with_variant and product_variant_id is None:
            continue
        r = await db.execute(_q(with_variant))
        raw = r.scalar_one_or_none()
        if raw is not None:
            s = str(raw).strip()
            if s:
                return s
    return None


async def _resolve_supplied_item_name_for_supplier_portal(
    db: AsyncSession,
    *,
    tier_ui: str,
    project: Project,
    profile_supplier_id: int,
    product_variant_id: int | None,
    my_supply_chain_node_id: int | None,
    sup_contract: SupSupplyContract | None,
    opr_contract: OprSupplyContract | None,
) -> str | None:
    """
    카드 제목·요약용 납품 품목명(예: 황산니켈).
    2·3차는 원청–1차 OPR 계약이 아니라 sup_supply_contracts(직상위 등록)만 쓴다.
    OPR 분기를 섞으면 tier1_supplier_id 오조회로 품목이 비는 경우가 있다.
    """
    if tier_ui in ("tier2", "tier3"):
        if sup_contract is not None and (sup_contract.supplied_item_name or "").strip():
            return sup_contract.supplied_item_name.strip()
        if my_supply_chain_node_id is not None:
            direct = await _get_sup_supply_contract_for_node(
                db, supply_chain_node_id=my_supply_chain_node_id
            )
            if direct is not None and (direct.supplied_item_name or "").strip():
                return direct.supplied_item_name.strip()
        parent_scope = await _resolve_sup_item_under_same_parent_as_my_node(
            db,
            project_id=project.id,
            profile_supplier_id=profile_supplier_id,
            my_supply_chain_node_id=my_supply_chain_node_id,
            product_variant_id=product_variant_id,
        )
        if parent_scope:
            return parent_scope
        q = (
            select(SupSupplyContract.supplied_item_name)
            .join(
                SupplyChainNode,
                SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
            )
            .where(
                SupplyChainNode.project_id == project.id,
                SupplyChainNode.supplier_id == profile_supplier_id,
            )
        )
        if product_variant_id is not None:
            q = q.where(SupplyChainNode.product_variant_id == product_variant_id)
        q = q.order_by(SupplyChainNode.id.desc()).limit(1)
        r = await db.execute(q)
        raw = r.scalar_one_or_none()
        if raw is not None:
            s = str(raw).strip()
            if s:
                return s
        if product_variant_id is not None:
            r2 = await db.execute(
                select(SupSupplyContract.supplied_item_name)
                .join(
                    SupplyChainNode,
                    SupplyChainNode.id == SupSupplyContract.supply_chain_node_id,
                )
                .where(
                    SupplyChainNode.project_id == project.id,
                    SupplyChainNode.supplier_id == profile_supplier_id,
                )
                .order_by(SupplyChainNode.id.desc())
                .limit(1)
            )
            raw2 = r2.scalar_one_or_none()
            if raw2 is not None:
                s2 = str(raw2).strip()
                if s2:
                    return s2
        return None

    if opr_contract is not None and (opr_contract.supplied_item_name or "").strip():
        return opr_contract.supplied_item_name.strip()
    if sup_contract is not None and (sup_contract.supplied_item_name or "").strip():
        return sup_contract.supplied_item_name.strip()
    return await _resolve_supplied_item_name_for_card(
        db,
        project=project,
        tier1_supplier_id=profile_supplier_id,
        product_variant_id=product_variant_id,
        my_supply_chain_node_id=my_supply_chain_node_id,
    )


def _opr_org_company_name(opr: IamOprProfile | None) -> str:
    """원청 사용자 프로필이 가리키는 법인(opr_company_orgs) 표시명."""
    if not opr or not opr.company_org:
        return ""
    return (opr.company_org.company_name or "").strip()


def _tier_num_to_ui(tier_num: int | None) -> str:
    """UI 탭 분기: tier1 | tier2 | tier3 (4차 이상도 tier3 UI로 묶음)."""
    if tier_num is None or tier_num <= 1:
        return "tier1"
    if tier_num == 2:
        return "tier2"
    return "tier3"


async def _resolve_supply_chain_context(
    db: AsyncSession,
    *,
    project_id: int,
    supplier_id: int,
    product_variant_id: int | None,
) -> tuple[str, int | None, int | None, int | None]:
    """
    승인된 공급망 노드 기준으로 차수·내 노드 ID·유효 세부제품 ID·노드에 부착된 변형 ID.
    프로젝트 선택 후 화면 차수는 로그인 시가 아니라 이 노드의 tier에 따름.
    """
    node = None
    if product_variant_id is not None:
        r = await db.execute(
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supplier_id == supplier_id,
                SupplyChainNode.product_variant_id == product_variant_id,
                SupplyChainNode.status == SupplyChainNodeStatus.APPROVED.value,
            )
            .limit(1)
        )
        node = r.scalar_one_or_none()
    if node is None:
        r2 = await db.execute(
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.supplier_id == supplier_id,
                SupplyChainNode.status == SupplyChainNodeStatus.APPROVED.value,
            )
            .limit(1)
        )
        node = r2.scalar_one_or_none()
    if node is None:
        return "tier1", None, product_variant_id, None
    eff_pv = product_variant_id if product_variant_id is not None else node.product_variant_id
    node_pv = node.product_variant_id
    return _tier_num_to_ui(node.tier), node.id, eff_pv, node_pv


async def _resolve_inviter_company_name(
    db: AsyncSession,
    *,
    inviter_user_id: int | None,
    project_id: int,
) -> str:
    """
    초대 발신자 표시명: 원청(Opr) 법인(opr_company_orgs) 회사명 우선, 없으면 동일 프로젝트 sup_profiles.company_name.
    """
    if not inviter_user_id:
        return "알 수 없음"

    from aifixr.apps.iam.v1.models.bases import IamSupplierProfile

    opr_r = await db.execute(
        select(IamOprProfile)
        .options(selectinload(IamOprProfile.company_org))
        .where(IamOprProfile.user_id == inviter_user_id)
    )
    opr = opr_r.scalar_one_or_none()
    on = _opr_org_company_name(opr)
    if on:
        return on

    sup_r = await db.execute(
        select(IamSupplierProfile).where(
            IamSupplierProfile.user_id == inviter_user_id,
            IamSupplierProfile.project_id == project_id,
        ).limit(1)
    )
    sup_prof = sup_r.scalar_one_or_none()
    if sup_prof and (sup_prof.company_name or "").strip():
        return sup_prof.company_name.strip()

    return "알 수 없음"


async def _resolve_immediate_parent_supplier_name(
    db: AsyncSession,
    *,
    my_supply_chain_node_id: int | None,
    project_id: int,
) -> str | None:
    """내 공급망 노드의 직상위 노드 협력사명 (2·3차 '요청 기업'에 원청 고객사 대신 사용)."""
    if my_supply_chain_node_id is None:
        return None
    my_r = await db.execute(
        select(SupplyChainNode).where(
            SupplyChainNode.id == my_supply_chain_node_id,
            SupplyChainNode.project_id == project_id,
        ).limit(1)
    )
    my_node = my_r.scalar_one_or_none()
    if my_node is None or my_node.supply_chain_node_id is None:
        return None
    parent_r = await db.execute(
        select(SupplyChainNode)
        .options(selectinload(SupplyChainNode.supplier))
        .where(SupplyChainNode.id == my_node.supply_chain_node_id)
        .limit(1)
    )
    parent_node = parent_r.scalar_one_or_none()
    if parent_node is None:
        return None
    sup = parent_node.supplier
    if sup is None:
        sup = await db.get(Supplier, parent_node.supplier_id)
    if sup is None:
        return None
    s = (sup.name or "").strip()
    return s if s else None


async def _resolve_customer_company_name_from_project(
    db: AsyncSession,
    *,
    project_id: int,
) -> str | None:
    """프로젝트(opr_projects) → 지사 → 고객사(opr_customers.name)."""
    r = await db.execute(
        select(Customer.name)
        .select_from(Project)
        .join(Branch, Branch.id == Project.cust_branch_id)
        .join(Customer, Customer.id == Branch.customer_id)
        .where(Project.id == project_id)
        .limit(1)
    )
    raw = r.scalar_one_or_none()
    if raw is None:
        return None
    s = str(raw).strip()
    return s if s else None


async def _batch_customer_company_names_from_projects(
    db: AsyncSession,
    project_ids: list[int],
) -> dict[int, str]:
    """project_id -> 고객사명 (목록 API용 일괄 조회)."""
    if not project_ids:
        return {}
    uniq = list({int(x) for x in project_ids})
    r = await db.execute(
        select(Project.id, Customer.name)
        .select_from(Project)
        .join(Branch, Branch.id == Project.cust_branch_id)
        .join(Customer, Customer.id == Branch.customer_id)
        .where(Project.id.in_(uniq))
    )
    out: dict[int, str] = {}
    for pid, cname in r.all():
        if cname is None:
            continue
        s = str(cname).strip()
        if s:
            out[int(pid)] = s
    return out


async def _resolve_client_company_name_for_supplier_ui(
    db: AsyncSession,
    *,
    inviter_user_id: int | None,
    project_id: int,
    tier_ui: str = "tier1",
    my_supply_chain_node_id: int | None = None,
    customer_name_fallback: str | None = None,
) -> str:
    """
    협력사 포털 '요청 기업' 표시.
    2·3차: 공급망 직상위 협력사명 우선(협력사 11 등), 다음 초대 발신자, 마지막 고객사(opr_customers).
    1차: 초대 발신자 → 고객사.
    """
    if tier_ui in ("tier2", "tier3"):
        parent_nm = await _resolve_immediate_parent_supplier_name(
            db,
            my_supply_chain_node_id=my_supply_chain_node_id,
            project_id=project_id,
        )
        if parent_nm:
            return parent_nm
    primary = await _resolve_inviter_company_name(
        db, inviter_user_id=inviter_user_id, project_id=project_id
    )
    if primary != "알 수 없음":
        return primary
    if (customer_name_fallback or "").strip():
        return customer_name_fallback.strip()
    fb = await _resolve_customer_company_name_from_project(db, project_id=project_id)
    return fb if fb else "알 수 없음"


@router.get(
    "/my-projects",
    summary="협력사 사용자가 참여 중인 프로젝트 목록",
    description=(
        "로그인한 협력사 사용자가 참여 중인 프로젝트 목록입니다. "
        "직상위 승인 전에는 sup_profiles 가 없을 수 있어 빈 배열([])이 나올 수 있습니다 "
        "(로그인 가능 여부와 별개)."
    ),
)
async def list_my_projects(
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """협력사 사용자가 참여 중인 프로젝트 목록 조회 (최적화: 일괄 조회)"""
    # 사용자 정보 먼저 조회
    user_q = select(IamUser).where(IamUser.id == x_actor_user_id)
    user_result = await db.execute(user_q)
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")
    
    profile_repo = SupProfileRepository(db)
    profiles = await profile_repo.list_by_user_id(x_actor_user_id)

    if not profiles:
        return []

    # 모든 ID를 수집
    project_ids = [p.project_id for p in profiles]
    supplier_ids = [p.supplier_id for p in profiles]
    
    # 프로젝트 일괄 조회
    projects_q = select(Project).where(Project.id.in_(project_ids))
    projects_result = await db.execute(projects_q)
    projects_map = {p.id: p for p in projects_result.scalars().all()}
    
    # 협력사 일괄 조회
    suppliers_q = select(Supplier).where(Supplier.id.in_(supplier_ids))
    suppliers_result = await db.execute(suppliers_q)
    suppliers_map = {s.id: s for s in suppliers_result.scalars().all()}
    
    # 공급망 노드 조회 (프로필의 supplier_id로 초대 정보 찾기 위함)
    supply_chain_nodes_q = select(SupplyChainNode).where(
        SupplyChainNode.project_id.in_(project_ids),
        SupplyChainNode.supplier_id.in_(supplier_ids),
        SupplyChainNode.status == SupplyChainNodeStatus.APPROVED.value,
    )
    supply_chain_nodes_result = await db.execute(supply_chain_nodes_q)
    supply_chain_nodes_list = supply_chain_nodes_result.scalars().all()
    
    # (project_id, supplier_id) → 노드 리스트 매핑
    from collections import defaultdict
    project_supplier_to_nodes = defaultdict(list)
    for node in supply_chain_nodes_list:
        if node.invitation_id:
            project_supplier_to_nodes[(node.project_id, node.supplier_id)].append(node)
    
    # 초대 정보 일괄 조회 (노드에 연결된 초대만)
    all_invitation_ids = [node.invitation_id for nodes in project_supplier_to_nodes.values() for node in nodes if node.invitation_id]
    invitations_map = {}
    if all_invitation_ids:
        invitations_q = select(InvInvitation).where(
            InvInvitation.id.in_(all_invitation_ids)
        )
        invitations_result = await db.execute(invitations_q)
        invitations_list = invitations_result.scalars().all()
        invitations_map = {inv.id: inv for inv in invitations_list}
    
    # 제품 ID 수집 및 일괄 조회
    product_ids = [inv.product_id for inv in invitations_map.values() if inv.product_id]
    products_map = {}
    if product_ids:
        products_q = select(Product).where(Product.id.in_(product_ids))
        products_result = await db.execute(products_q)
        products_map = {p.id: p for p in products_result.scalars().all()}

    cust_project_names = await _batch_customer_company_names_from_projects(db, project_ids)

    # 결과 조립: 각 노드마다 별도의 카드 생성
    result = []
    for profile in profiles:
        project = projects_map.get(profile.project_id)
        if not project:
            continue
        
        # 이 프로필에 해당하는 모든 노드 가져오기
        nodes = project_supplier_to_nodes.get((profile.project_id, profile.supplier_id), [])
        
        for node in nodes:
            invitation_id = node.invitation_id
            invitation = invitations_map.get(invitation_id) if invitation_id else None
            product = None
            if invitation and invitation.product_id:
                product = products_map.get(invitation.product_id)

            # 노드의 정보 직접 사용
            pv_id = node.product_variant_id
            tier_ui = _tier_num_to_ui(node.tier)
            my_node_id = node.id
            eff_pv = pv_id
            node_pv = pv_id

            client_company_name = await _resolve_client_company_name_for_supplier_ui(
                db,
                inviter_user_id=invitation.inviter_user_id if invitation else None,
                project_id=project.id,
                tier_ui=tier_ui,
                my_supply_chain_node_id=my_node_id,
                customer_name_fallback=cust_project_names.get(project.id),
            )

            opr_contract = await _resolve_tier1_opr_contract_for_ui(
                db,
                project_id=project.id,
                tier1_supplier_id=profile.supplier_id,
                node_product_variant_id=node_pv,
                hint_product_variant_id=eff_pv,
            )

            actual_parent_id: int | None = None
            if my_node_id is not None:
                my_row_for_parent = await db.get(SupplyChainNode, my_node_id)
                if my_row_for_parent is not None:
                    actual_parent_id = my_row_for_parent.supply_chain_node_id

            sup_contract: SupSupplyContract | None = await _resolve_sup_supply_contract_from_invitation(
                db,
                project_id=project.id,
                supplier_id=profile.supplier_id,
                parent_supply_chain_node_id=actual_parent_id,
                product_variant_id=(invitation.product_variant_id if invitation else None),
            )
            if sup_contract is None:
                sup_contract = await _resolve_sup_supply_contract_for_ui(
                    db,
                    project_id=project.id,
                    supplier_id=profile.supplier_id,
                    my_supply_chain_node_id=my_node_id,
                    product_variant_id=eff_pv,
                )

            prefer_sup_contract = tier_ui != "tier1"

            if prefer_sup_contract and sup_contract is not None:
                contract_period = _format_ui_contract_period(
                    sup_contract.contract_start,
                    sup_contract.contract_end,
                )
            elif opr_contract is not None:
                contract_period = _format_ui_contract_period(
                    opr_contract.contract_start,
                    opr_contract.contract_end,
                )
            elif sup_contract is not None:
                contract_period = _format_ui_contract_period(
                    sup_contract.contract_start,
                    sup_contract.contract_end,
                )
            else:
                contract_period = _format_ui_contract_period(project.start_date, project.end_date)

            supplied_item = await _resolve_supplied_item_name_for_supplier_portal(
                db,
                tier_ui=tier_ui,
                project=project,
                profile_supplier_id=profile.supplier_id,
                product_variant_id=eff_pv,
                my_supply_chain_node_id=my_node_id,
                sup_contract=sup_contract,
                opr_contract=opr_contract,
            )
            card_title = _supplier_project_card_title(
                client_company_name, supplied_item, tier_ui=tier_ui
            )

            pv_for_variant_code = (
                opr_contract.product_variant_id if opr_contract is not None else eff_pv
            )
            variant_row = await db.get(ProductVariant, pv_for_variant_code) if pv_for_variant_code else None
            variant_code = (variant_row.code or "").strip() if variant_row else None
            catalog_name = product.name if product else "제품"
            catalog_code = product.code if product else f"PROD_{project.id}"

            if prefer_sup_contract and sup_contract is not None:
                product_name_out = (sup_contract.supplied_item_name or "").strip() or catalog_name
                sic = (sup_contract.supplied_item_code or "").strip() if sup_contract.supplied_item_code else ""
                product_item_out = sic or (variant_code or catalog_code)
            elif opr_contract is not None:
                product_name_out = (opr_contract.supplied_item_name or "").strip() or catalog_name
                sic = (opr_contract.supplied_item_code or "").strip() if opr_contract.supplied_item_code else ""
                product_item_out = sic or (variant_code or catalog_code)
            elif sup_contract is not None:
                product_name_out = (sup_contract.supplied_item_name or "").strip() or catalog_name
                sic = (sup_contract.supplied_item_code or "").strip() if sup_contract.supplied_item_code else ""
                product_item_out = sic or (variant_code or catalog_code)
            else:
                product_name_out = catalog_name
                product_item_out = variant_code or catalog_code

            result.append(
                {
                    "id": f"node-{node.id}",  # 노드 기준으로 카드 생성
                    "profile_id": profile.id,  # 프론트엔드 참조용
                    "project_id": project.id,
                    "name": card_title,
                    "clientName": client_company_name,
                    "productName": product_name_out,
                    "productItemNumber": product_item_out,
                    "contractPeriod": contract_period,
                    "contractNumber": f"CT-{project.id}",
                    "lastSubmission": None,
                    "status": "진행중",
                    "company_name": profile.company_name,
                    "supplier_id": profile.supplier_id,
                    "tier": tier_ui,
                    "product_variant_id": eff_pv,
                    "my_supply_chain_node_id": my_node_id,
                }
            )

    return result


@router.get(
    "/my-projects/{project_id}",
    summary="협력사 프로젝트 상세 조회",
    description="로그인한 협력사 사용자의 특정 프로젝트 상세 정보를 반환합니다.",
)
async def get_my_project_detail(
    project_id: int,
    supplier_id: int | None = None,
    supply_chain_node_id: int | None = None,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """협력사 프로젝트 상세 조회"""
    # 사용자 정보 조회
    user_q = select(IamUser).where(IamUser.id == x_actor_user_id)
    user_result = await db.execute(user_q)
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")
    
    # 해당 프로젝트에 대한 프로필 확인
    profile_repo = SupProfileRepository(db)
    profiles = await profile_repo.list_by_user_id(x_actor_user_id)
    
    # supplier_id가 제공되면 해당 supplier_id로 프로필 필터링
    if supplier_id is not None:
        profile = next((p for p in profiles if p.project_id == project_id and p.supplier_id == supplier_id), None)
    else:
        profile = next((p for p in profiles if p.project_id == project_id), None)
    
    if not profile:
        raise HTTPException(status_code=404, detail="해당 프로젝트에 대한 권한이 없습니다")
    
    # 프로젝트 정보 조회
    project_q = select(Project).where(Project.id == project_id)
    project_result = await db.execute(project_q)
    project = project_result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="프로젝트를 찾을 수 없습니다")
    
    # 협력사 정보 조회
    supplier_q = select(Supplier).where(Supplier.id == profile.supplier_id)
    supplier_result = await db.execute(supplier_q)
    supplier = supplier_result.scalar_one_or_none()
    
    # 공급망 노드를 통해 올바른 초대 정보 조회
    if supply_chain_node_id is not None:
        supply_chain_node_q = select(SupplyChainNode).where(
            SupplyChainNode.id == supply_chain_node_id,
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.supplier_id == profile.supplier_id
        )
    else:
        supply_chain_node_q = select(SupplyChainNode).where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.supplier_id == profile.supplier_id
        ).limit(1)
    supply_chain_node_result = await db.execute(supply_chain_node_q)
    supply_chain_node = supply_chain_node_result.scalar_one_or_none()
    
    # 노드의 invitation_id로 초대 정보 조회
    invitation = None
    if supply_chain_node and supply_chain_node.invitation_id:
        invitation_q = select(InvInvitation).where(
            InvInvitation.id == supply_chain_node.invitation_id
        )
        invitation_result = await db.execute(invitation_q)
        invitation = invitation_result.scalar_one_or_none()
    
    # 제품 정보 조회
    product = None
    if invitation and invitation.product_id:
        product_q = select(Product).where(Product.id == invitation.product_id)
        product_result = await db.execute(product_q)
        product = product_result.scalar_one_or_none()

    # 노드의 product_variant_id 사용 (초대보다 정확함)
    pv_id = supply_chain_node.product_variant_id if supply_chain_node else None
    tier_ui, my_node_id, eff_pv, node_pv = await _resolve_supply_chain_context(
        db,
        project_id=project.id,
        supplier_id=profile.supplier_id,
        product_variant_id=pv_id,
    )

    client_company_name = await _resolve_client_company_name_for_supplier_ui(
        db,
        inviter_user_id=invitation.inviter_user_id if invitation else None,
        project_id=project.id,
        tier_ui=tier_ui,
        my_supply_chain_node_id=my_node_id,
    )

    opr_contract = await _resolve_tier1_opr_contract_for_ui(
        db,
        project_id=project.id,
        tier1_supplier_id=profile.supplier_id,
        node_product_variant_id=node_pv,
        hint_product_variant_id=eff_pv,
    )

    actual_parent_id_detail: int | None = None
    if my_node_id is not None:
        my_row_for_parent_detail = await db.get(SupplyChainNode, my_node_id)
        if my_row_for_parent_detail is not None:
            actual_parent_id_detail = my_row_for_parent_detail.supply_chain_node_id

    sup_contract: SupSupplyContract | None = await _resolve_sup_supply_contract_from_invitation(
        db,
        project_id=project.id,
        supplier_id=profile.supplier_id,
        parent_supply_chain_node_id=actual_parent_id_detail,
        product_variant_id=(invitation.product_variant_id if invitation else None),
    )
    if sup_contract is None:
        sup_contract = await _resolve_sup_supply_contract_for_ui(
            db,
            project_id=project.id,
            supplier_id=profile.supplier_id,
            my_supply_chain_node_id=my_node_id,
            product_variant_id=eff_pv,
        )

    prefer_sup_contract = tier_ui != "tier1"

    if prefer_sup_contract and sup_contract is not None:
        contract_period = _format_ui_contract_period(
            sup_contract.contract_start,
            sup_contract.contract_end,
        )
    elif opr_contract is not None:
        contract_period = _format_ui_contract_period(
            opr_contract.contract_start,
            opr_contract.contract_end,
        )
    elif sup_contract is not None:
        contract_period = _format_ui_contract_period(
            sup_contract.contract_start,
            sup_contract.contract_end,
        )
    else:
        contract_period = _format_ui_contract_period(project.start_date, project.end_date)

    supplied_item = await _resolve_supplied_item_name_for_supplier_portal(
        db,
        tier_ui=tier_ui,
        project=project,
        profile_supplier_id=profile.supplier_id,
        product_variant_id=eff_pv,
        my_supply_chain_node_id=my_node_id,
        sup_contract=sup_contract,
        opr_contract=opr_contract,
    )
    card_title = _supplier_project_card_title(
        client_company_name, supplied_item, tier_ui=tier_ui
    )

    pv_for_variant_code = opr_contract.product_variant_id if opr_contract is not None else eff_pv
    variant_row = await db.get(ProductVariant, pv_for_variant_code) if pv_for_variant_code else None
    variant_code = (variant_row.code or "").strip() if variant_row else None
    catalog_name = product.name if product else "제품"
    catalog_code = product.code if product else f"PROD_{project.id}"

    if prefer_sup_contract and sup_contract is not None:
        product_name_out = (sup_contract.supplied_item_name or "").strip() or catalog_name
        sic = (sup_contract.supplied_item_code or "").strip() if sup_contract.supplied_item_code else ""
        product_item_out = sic or (variant_code or catalog_code)
    elif opr_contract is not None:
        product_name_out = (opr_contract.supplied_item_name or "").strip() or catalog_name
        sic = (opr_contract.supplied_item_code or "").strip() if opr_contract.supplied_item_code else ""
        product_item_out = sic or (variant_code or catalog_code)
    elif sup_contract is not None:
        product_name_out = (sup_contract.supplied_item_name or "").strip() or catalog_name
        sic = (sup_contract.supplied_item_code or "").strip() if sup_contract.supplied_item_code else ""
        product_item_out = sic or (variant_code or catalog_code)
    else:
        product_name_out = catalog_name
        product_item_out = variant_code or catalog_code

    product_id_out: int | None = product.id if product else None
    if product_id_out is None and eff_pv is not None:
        pv_row = await db.get(ProductVariant, eff_pv)
        if pv_row is not None:
            product_id_out = pv_row.product_id

    return {
        "id": f"real-{project.id}",
        "project_id": project.id,
        "product_id": product_id_out,
        "name": card_title,
        "clientName": client_company_name,
        "productName": product_name_out,
        "productItemNumber": product_item_out,
        "contractPeriod": contract_period,
        "contractNumber": f"CT-{project.id}",
        "lastSubmission": None,
        "status": "진행중",
        "company_name": profile.company_name,
        "supplier_id": profile.supplier_id,
        "tier": tier_ui,
        "product_variant_id": eff_pv,
        "my_supply_chain_node_id": my_node_id,
    }


def _supply_node_status_to_tree_status(status: str) -> str:
    """협력사 포털 트리 아이콘용: submitted | pending | revision | failed."""
    if status == SupplyChainNodeStatus.APPROVED.value:
        return "submitted"
    return "pending"


def _node_tier_to_panel_tier(tier_val: int | None) -> str:
    """DB tier(1..n) → UI 패널 tier1..tier4."""
    t = int(tier_val) if tier_val is not None else 1
    t = max(1, min(4, t))
    return f"tier{t}"


class SupplierSubtreeParentOut(BaseModel):
    """직상위(원청 또는 상위 협력사 노드) 표시."""

    label: str
    kind: str = Field(description="opr | supplier")
    display_tier: str = Field(description="tier0 | tier1 | … 협력사 포털 트리 스타일")


class SupplierSubtreeNodeOut(BaseModel):
    """내 노드 및 하위 재귀."""

    supply_chain_node_id: int
    supplier_id: int
    company_name: str
    tier: int
    status: str
    node_code: str | None = None
    tree_status: str
    children: list["SupplierSubtreeNodeOut"] = Field(default_factory=list)


SupplierSubtreeNodeOut.model_rebuild()


def _status_rank_for_subtree_dedupe(status: str) -> int:
    """낮을수록 트리·목록에 우선 표시(승인 완료 > 초대/등록 단계)."""
    order = {
        SupplyChainNodeStatus.APPROVED.value: 0,
        SupplyChainNodeStatus.SIGNED_UP.value: 1,
        SupplyChainNodeStatus.INVITED.value: 2,
        SupplyChainNodeStatus.ADDED.value: 3,
    }
    return order.get(status, 99)


def _pick_preferred_sibling_node(a: SupplyChainNode, b: SupplyChainNode) -> SupplyChainNode:
    """동일 직상위·동일 세부제품에서 같은 협력사 노드가 둘 이상일 때 대표 1건."""
    ra = _status_rank_for_subtree_dedupe(a.status)
    rb = _status_rank_for_subtree_dedupe(b.status)
    if ra != rb:
        return a if ra < rb else b
    return a if a.id >= b.id else b


def _norm_supplier_display_name(n: SupplyChainNode) -> str:
    sup = n.supplier
    if sup is None:
        return ""
    return (sup.name or "").strip().casefold()


def _dedupe_sibling_nodes_by_supplier(rows: list[SupplyChainNode]) -> list[SupplyChainNode]:
    """
    재초대·중복 직하위 등록 등으로 동일 협력사에 노드가 여러 건이면 UI는 1행만 보이게 한다.
    - supplier_id 동일
    - 법인(org) 동일(다른 supplier 행이 생긴 경우)
    - 표기 동일(다른 org 레코드가 쪼개진 경우) — 직하위 한 화면에서만 병합
    """
    by_supplier: dict[int, SupplyChainNode] = {}
    for n in rows:
        sid = n.supplier_id
        if sid not in by_supplier:
            by_supplier[sid] = n
        else:
            by_supplier[sid] = _pick_preferred_sibling_node(by_supplier[sid], n)
    round1 = list(by_supplier.values())

    by_org: dict[int, SupplyChainNode] = {}
    for n in round1:
        sup = n.supplier
        if sup is None:
            oid = -n.id
        else:
            oid = sup.organization_id
        if oid not in by_org:
            by_org[oid] = n
        else:
            by_org[oid] = _pick_preferred_sibling_node(by_org[oid], n)
    round2 = list(by_org.values())

    by_name: dict[str, SupplyChainNode] = {}
    for n in round2:
        nm = _norm_supplier_display_name(n)
        key = nm if nm else f"sid:{n.supplier_id}"
        if key not in by_name:
            by_name[key] = n
        else:
            by_name[key] = _pick_preferred_sibling_node(by_name[key], n)
    return sorted(by_name.values(), key=lambda x: x.id)


class SupplierSubtreeResponse(BaseModel):
    parent: SupplierSubtreeParentOut
    me: SupplierSubtreeNodeOut | None = Field(
        default=None,
        description="승인된 내 공급망 노드가 없으면 null",
    )


async def _fetch_subtree_children(
    db: AsyncSession,
    *,
    parent_node_id: int,
    project_id: int,
    product_variant_id: int,
) -> list[SupplierSubtreeNodeOut]:
    r = await db.execute(
        select(SupplyChainNode)
        .options(selectinload(SupplyChainNode.supplier))
        .where(
            SupplyChainNode.supply_chain_node_id == parent_node_id,
            SupplyChainNode.project_id == project_id,
        )
        .order_by(SupplyChainNode.id)
    )
    rows = _dedupe_sibling_nodes_by_supplier(list(r.scalars().unique().all()))
    out: list[SupplierSubtreeNodeOut] = []
    for n in rows:
        ch = await _fetch_subtree_children(
            db,
            parent_node_id=n.id,
            project_id=project_id,
            product_variant_id=n.product_variant_id,
        )
        sup = n.supplier
        out.append(
            SupplierSubtreeNodeOut(
                supply_chain_node_id=n.id,
                supplier_id=n.supplier_id,
                company_name=(sup.name if sup else "") or "",
                tier=int(n.tier) if n.tier is not None else 0,
                status=n.status,
                node_code=n.node_code,
                tree_status=_supply_node_status_to_tree_status(n.status),
                children=ch,
            )
        )
    return out


@router.get(
    "/my-projects/{project_id}/my-supply-subtree",
    response_model=SupplierSubtreeResponse,
    summary="내 기준 공급망 서브트리 (직상위 + 본인 + 하위 전체)",
    description=(
        "로그인 협력사 관점: 초대해 준 직상위(원청 또는 상위 협력사)와, 승인된 내 노드 및 그 아래 등록·초대된 하위 노드 전체."
    ),
)
async def get_my_supply_subtree(
    project_id: int,
    supply_chain_node_id: int | None = None,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> SupplierSubtreeResponse:
    user_q = select(IamUser).where(IamUser.id == x_actor_user_id)
    user_result = await db.execute(user_q)
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")

    profile_repo = SupProfileRepository(db)
    profiles = await profile_repo.list_by_user_id(x_actor_user_id)
    
    # supply_chain_node_id가 제공되면 먼저 노드를 조회하고 그 노드의 supplier_id로 프로필 찾기
    supply_chain_node = None
    if supply_chain_node_id is not None:
        supply_chain_node_q = select(SupplyChainNode).where(
            SupplyChainNode.id == supply_chain_node_id,
            SupplyChainNode.project_id == project_id,
        )
        supply_chain_node_result = await db.execute(supply_chain_node_q)
        supply_chain_node = supply_chain_node_result.scalar_one_or_none()
        
        if supply_chain_node is not None:
            # 노드의 supplier_id로 프로필 찾기
            profile = next((p for p in profiles if p.project_id == project_id and p.supplier_id == supply_chain_node.supplier_id), None)
        else:
            profile = next((p for p in profiles if p.project_id == project_id), None)
    else:
        profile = next((p for p in profiles if p.project_id == project_id), None)
    
    if not profile:
        raise HTTPException(status_code=404, detail="해당 프로젝트에 대한 권한이 없습니다")

    # supply_chain_node가 아직 없으면 프로필의 supplier_id로 조회
    if supply_chain_node is None:
        supply_chain_node_q = select(SupplyChainNode).where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.supplier_id == profile.supplier_id
        ).limit(1)
        supply_chain_node_result = await db.execute(supply_chain_node_q)
        supply_chain_node = supply_chain_node_result.scalar_one_or_none()
    
    # 노드의 invitation_id로 초대 정보 조회
    invitation = None
    if supply_chain_node and supply_chain_node.invitation_id:
        invitation_q = select(InvInvitation).where(
            InvInvitation.id == supply_chain_node.invitation_id
        )
        invitation_result = await db.execute(invitation_q)
        invitation = invitation_result.scalar_one_or_none()
    
    # supply_chain_node_id가 제공되면 해당 노드를 직접 사용
    if supply_chain_node_id is not None and supply_chain_node is not None:
        my_node_id = supply_chain_node.id
        _tier_ui = _tier_num_to_ui(supply_chain_node.tier)
        eff_pv = supply_chain_node.product_variant_id
    else:
        # 노드의 product_variant_id 사용 (초대보다 정확함)
        pv_id = supply_chain_node.product_variant_id if supply_chain_node else None
        _tier_ui, my_node_id, eff_pv, _node_pv = await _resolve_supply_chain_context(
            db,
            project_id=project_id,
            supplier_id=profile.supplier_id,
            product_variant_id=pv_id,
        )

    inviter_uid = invitation.inviter_user_id if invitation else None
    opr_name = await _resolve_client_company_name_for_supplier_ui(
        db,
        inviter_user_id=inviter_uid,
        project_id=project_id,
        tier_ui=_tier_ui,
        my_supply_chain_node_id=my_node_id,
    )
    default_opr_label = (opr_name or "").strip() or "요청 기업"

    if my_node_id is None:
        return SupplierSubtreeResponse(
            parent=SupplierSubtreeParentOut(
                label=default_opr_label,
                kind="opr",
                display_tier="tier0",
            ),
            me=None,
        )

    my_row_r = await db.execute(
        select(SupplyChainNode)
        .options(selectinload(SupplyChainNode.supplier))
        .where(SupplyChainNode.id == my_node_id)
    )
    my_row = my_row_r.scalar_one_or_none()
    
    print(f"[get_my_supply_subtree] supplier_id={profile.supplier_id}, my_node_id={my_node_id}, my_row={my_row.id if my_row else None}, parent_node_id={my_row.supply_chain_node_id if my_row else None}")
    
    if my_row is None or my_row.project_id != project_id:
        return SupplierSubtreeResponse(
            parent=SupplierSubtreeParentOut(
                label=default_opr_label,
                kind="opr",
                display_tier="tier0",
            ),
            me=None,
        )

    variant_id = my_row.product_variant_id
    my_sup = my_row.supplier

    if my_row.supply_chain_node_id is None:
        parent_out = SupplierSubtreeParentOut(
            label=default_opr_label,
            kind="opr",
            display_tier="tier0",
        )
    else:
        p_row = await db.get(SupplyChainNode, my_row.supply_chain_node_id)
        p_supplier = (
            await db.get(Supplier, p_row.supplier_id)
            if p_row is not None
            else None
        )
        plabel = (p_supplier.name if p_supplier else "") or "상위 협력사"
        parent_out = SupplierSubtreeParentOut(
            label=plabel,
            kind="supplier",
            display_tier=_node_tier_to_panel_tier(p_row.tier if p_row else None),
        )

    children = await _fetch_subtree_children(
        db,
        parent_node_id=my_row.id,
        project_id=project_id,
        product_variant_id=variant_id,
    )
    me_out = SupplierSubtreeNodeOut(
        supply_chain_node_id=my_row.id,
        supplier_id=my_row.supplier_id,
        company_name=(my_sup.name if my_sup else "") or "",
        tier=int(my_row.tier) if my_row.tier is not None else 0,
        status=my_row.status,
        node_code=my_row.node_code,
        tree_status=_supply_node_status_to_tree_status(my_row.status),
        children=children,
    )
    return SupplierSubtreeResponse(parent=parent_out, me=me_out)


def _digits_only(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def _org_code_for_supplier_brn(*, product_id: int, brn_digits: str) -> str:
    raw = f"SUP{product_id}_{brn_digits}"
    return raw[:64]


class RegisterDirectChildBody(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    business_registration_number: str = Field(..., min_length=1, max_length=64)
    supplied_item_name: str = Field(..., min_length=1, description="납품받는 품목 표시명")
    supplied_item_code: str | None = Field(None, max_length=128)
    contract_start: date
    contract_end: date
    monthly_planned_qty: Decimal = Field(..., ge=0, description="매월 동일 계획 수량")
    unit: str | None = Field(None, max_length=32)

    @field_validator("supplied_item_code", "unit", mode="after")
    @classmethod
    def _strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s or None

    @model_validator(mode="after")
    def _contract_dates(self) -> RegisterDirectChildBody:
        if self.contract_end < self.contract_start:
            raise ValueError("contract_end는 contract_start 이상이어야 합니다.")
        return self


class RegisteredDirectChildOut(BaseModel):
    """직하위로 등록된 공급망 노드(added) — 초대 시 선택용."""

    id: int
    supplier_id: int
    company_name: str
    status: str
    node_code: str | None


@router.get(
    "/my-projects/{project_id}/registered-direct-children",
    response_model=list[RegisteredDirectChildOut],
    summary="내 노드 직하위로 등록한 협력사 목록",
    description=(
        "하위 협력사 초대 모달에서 선택할 후보. added/초대/가입/승인 등 모든 상태 포함 — "
        "동일 직하위 법인에 담당자 여러 명을 초대할 수 있도록 연결 완료 후에도 노출합니다."
    ),
)
async def list_registered_direct_children(
    project_id: int,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> list[RegisteredDirectChildOut]:
    user_q = select(IamUser).where(IamUser.id == x_actor_user_id)
    user_result = await db.execute(user_q)
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")

    profile_repo = SupProfileRepository(db)
    profiles = await profile_repo.list_by_user_id(x_actor_user_id)
    profile = next((p for p in profiles if p.project_id == project_id), None)
    if not profile:
        raise HTTPException(status_code=404, detail="해당 프로젝트에 대한 권한이 없습니다")

    invitation_q = select(InvInvitation).where(
        InvInvitation.project_id == project_id,
        InvInvitation.invitee_email == user.login_id,
        InvInvitation.status == InvitationStatus.COMPLETED.value,
    ).order_by(InvInvitation.created_at.desc()).limit(1)
    invitation_result = await db.execute(invitation_q)
    invitation = invitation_result.scalars().first()
    pv_id = invitation.product_variant_id if invitation else None

    _, parent_node_id, eff_pv, _node_pv = await _resolve_supply_chain_context(
        db,
        project_id=project_id,
        supplier_id=profile.supplier_id,
        product_variant_id=pv_id,
    )
    if parent_node_id is None:
        return []

    variant_id = eff_pv
    if variant_id is None:
        parent_row = await db.get(SupplyChainNode, parent_node_id)
        if parent_row is None:
            return []
        variant_id = parent_row.product_variant_id

    q = (
        select(SupplyChainNode)
        .options(selectinload(SupplyChainNode.supplier))
        .where(
            SupplyChainNode.supply_chain_node_id == parent_node_id,
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.product_variant_id == variant_id,
        )
        .order_by(SupplyChainNode.id)
    )
    r = await db.execute(q)
    nodes = _dedupe_sibling_nodes_by_supplier(list(r.scalars().unique().all()))
    return [
        RegisteredDirectChildOut(
            id=n.id,
            supplier_id=n.supplier_id,
            company_name=n.supplier.name,
            status=n.status,
            node_code=n.node_code,
        )
        for n in nodes
    ]


@router.post(
    "/my-projects/{project_id}/registered-direct-children",
    response_model=RegisteredDirectChildOut,
    status_code=201,
    summary="직하위 협력사 등록(added 노드)",
    description=(
        "승인된 내 공급망 노드 아래에 하위 협력사를 added 상태로 연결합니다. 이후 하위 초대 시 회사명이 일치해야 합니다. "
        "동시에 sup_supply_contracts에 납품 품목·계약기간·월 계획 수량을 저장합니다."
    ),
)
async def register_direct_child_supplier(
    project_id: int,
    body: RegisterDirectChildBody,
    x_actor_user_id: int = Header(..., alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> RegisteredDirectChildOut:
    user_q = select(IamUser).where(IamUser.id == x_actor_user_id)
    user_result = await db.execute(user_q)
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")

    profile_repo = SupProfileRepository(db)
    profiles = await profile_repo.list_by_user_id(x_actor_user_id)
    profile = next((p for p in profiles if p.project_id == project_id), None)
    if not profile:
        raise HTTPException(status_code=404, detail="해당 프로젝트에 대한 권한이 없습니다")

    invitation_q = select(InvInvitation).where(
        InvInvitation.project_id == project_id,
        InvInvitation.invitee_email == user.login_id,
        InvInvitation.status == InvitationStatus.COMPLETED.value,
    ).order_by(InvInvitation.created_at.desc()).limit(1)
    invitation_result = await db.execute(invitation_q)
    invitation = invitation_result.scalars().first()
    pv_id = invitation.product_variant_id if invitation else None

    _, parent_node_id, eff_pv, _node_pv = await _resolve_supply_chain_context(
        db,
        project_id=project_id,
        supplier_id=profile.supplier_id,
        product_variant_id=pv_id,
    )
    if parent_node_id is None:
        raise HTTPException(
            status_code=400,
            detail="승인된 공급망 노드가 없어 직하위를 등록할 수 없습니다.",
        )

    parent = await db.get(SupplyChainNode, parent_node_id)
    if parent is None or parent.project_id != project_id:
        raise HTTPException(status_code=400, detail="공급망 상위 노드가 유효하지 않습니다.")
    if parent.supplier_id != profile.supplier_id:
        raise HTTPException(status_code=403, detail="본인 노드에서만 직하위를 등록할 수 있습니다.")
    if parent.status != SupplyChainNodeStatus.APPROVED.value:
        raise HTTPException(
            status_code=400,
            detail="승인된 노드에서만 직하위 협력사를 등록할 수 있습니다.",
        )

    variant_id = eff_pv if eff_pv is not None else parent.product_variant_id
    pv = await db.get(ProductVariant, variant_id)
    if pv is None:
        raise HTTPException(status_code=400, detail="제품 변형을 찾을 수 없습니다.")
    product_id = pv.product_id

    brn_digits = _digits_only(body.business_registration_number)
    if not brn_digits:
        raise HTTPException(status_code=400, detail="사업자등록번호에 숫자가 필요합니다.")

    org_code = _org_code_for_supplier_brn(product_id=product_id, brn_digits=brn_digits)
    name_clean = body.company_name.strip()

    r_org = await db.execute(select(Organization).where(Organization.code == org_code))
    org = r_org.scalar_one_or_none()
    if org is None:
        org = Organization(code=org_code, name=name_clean[:255])
        db.add(org)
        await db.flush()
    elif org.name.strip().lower() != name_clean.lower() and name_clean:
        # 동일 사업자번호·다른 표기는 경고 없이 진행 (표기 통일은 운영에서 처리)
        pass

    r_sup = await db.execute(
        select(Supplier).where(
            Supplier.organization_id == org.id,
            Supplier.product_id == product_id,
        )
    )
    supplier = r_sup.scalar_one_or_none()
    if supplier is None:
        supplier = Supplier(
            organization_id=org.id,
            product_id=product_id,
            name=name_clean[:255],
            code=None,
        )
        db.add(supplier)
        await db.flush()
    else:
        if supplier.name.strip().lower() != name_clean.lower():
            raise HTTPException(
                status_code=409,
                detail="동일 사업자번호로 이미 등록된 협력사명과 다릅니다.",
            )

    r_dup = await db.execute(
        select(SupplyChainNode).where(
            SupplyChainNode.supply_chain_node_id == parent_node_id,
            SupplyChainNode.supplier_id == supplier.id,
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.product_variant_id == variant_id,
        )
    )
    if r_dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409,
            detail="이미 이 프로젝트·세부제품에서 동일 협력사를 직하위로 등록했습니다.",
        )

    parent_tier = int(parent.tier) if parent.tier is not None else 1
    code_svc = SupplyChainNodeCodeService(db)
    node_code = await code_svc.allocate_node_code(
        project_id=project_id,
        product_variant_id=variant_id,
        parent_node_id=parent_node_id,
        tier=parent_tier + 1,
    )

    node = SupplyChainNode(
        project_id=project_id,
        product_variant_id=variant_id,
        supplier_id=supplier.id,
        supply_chain_node_id=parent_node_id,
        tier=None,
        status=SupplyChainNodeStatus.ADDED.value,
        node_code=node_code,
    )
    db.add(node)
    await db.flush()
    await db.refresh(node)

    sup_contract = SupSupplyContract(
        supply_chain_node_id=node.id,
        supplied_item_name=body.supplied_item_name.strip(),
        supplied_item_code=body.supplied_item_code,
        contract_start=body.contract_start,
        contract_end=body.contract_end,
        monthly_planned_qty=body.monthly_planned_qty,
        unit=body.unit,
    )
    db.add(sup_contract)
    await db.flush()

    return RegisteredDirectChildOut(
        id=node.id,
        supplier_id=node.supplier_id,
        company_name=name_clean,
        status=node.status,
        node_code=node.node_code,
    )
