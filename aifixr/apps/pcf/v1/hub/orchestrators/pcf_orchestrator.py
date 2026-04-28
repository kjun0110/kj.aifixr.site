"""PCF 산정·전송(직상위 열람 개시) 유스케이스.

「전송」= 저장·산정 이후 직상위가 산정+입력을 볼 수 있게 하는 단계(PcfUpstreamShare 등).
제품 용어에서 제출과 전송은 별도가 아님(직상위 공개 = 전송).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType
from aifixr.apps.iam.v1.models.bases.opr_profile import IamOprProfile
from aifixr.apps.iam.v1.models.bases.sup_profile import IamSupplierProfile
from aifixr.apps.iam.v1.models.bases.user import IamUser
from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.apps.pcf.v1.hub.repositories.pcf_repository import PcfRepository
from aifixr.apps.pcf.v1.models.bases import PcfCalculationRun, PcfProductResult, PcfScopeEmission
from aifixr.apps.pcf.v1.models.enums import (
    PcfCalcRunKind,
    PcfCalcRunStatus,
    PcfResultKind,
    PcfShareStatus,
)
from aifixr.apps.pcf.v1.models.enums.pcf_emission_scope import PcfEmissionScope
from aifixr.apps.pcf.v1.models.enums.pcf_run_status import PcfRunStatus
from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.pcf.v1.models.transfers.pcf_api import (
    BomNodeItem,
    BomPreviewOut,
    ChildShareItem,
    PcfLogisticsSegmentOut,
    PcfLogisticsSegmentsOut,
    PcfReadinessOprOut,
    PcfReadinessSupplierOut,
    PcfRunDetailOut,
    PcfRunExecuteIn,
    PcfRunExecuteOut,
    PcfRunListItem,
    PcfScopeEmissionItem,
    ReadinessSupplierItem,
    TransferReadinessOut,
    TransferShareOut,
)
from aifixr.apps.supply_chain.v1.models.enums import PartnerTier


def _display_run_id(run: PcfCalculationRun) -> str:
    return f"PCF-{run.reporting_year}{run.reporting_month:02d}-{run.id:04d}"


def _coverage_dqr(submitted: int, total: int) -> tuple[float, float]:
    if total <= 0:
        return 100.0, 1.4
    pct = round(100.0 * submitted / total, 1)
    # 플레이스홀더 DQR: 제출 많을수록 낮은 값(좋음)에 가깝게
    dqr = round(1.2 + (1.0 - submitted / total) * 1.2, 1)
    return pct, dqr


def _allocate_ratios(total: float, pairs: list[tuple[str, float]]) -> dict[str, float]:
    if total <= 0:
        return {k: 0.0 for k, _ in pairs}
    keys = [k for k, _ in pairs]
    raw = [round(total * r, 3) for _, r in pairs]
    diff = round(total - sum(raw), 3)
    if keys:
        raw[0] = round(raw[0] + diff, 3)
    return dict(zip(keys, raw))


def _scope_zero_dict() -> dict[str, float]:
    return {s.value: 0.0 for s in PcfEmissionScope}


def _f(raw: str | None) -> float:
    if raw is None:
        return 0.0
    s = str(raw).strip().replace(",", "")
    if not s:
        return 0.0
    try:
        v = float(s)
    except ValueError:
        return 0.0
    return v if v > 0 else 0.0


def _norm(s: str | None) -> str:
    return (s or "").strip().lower()


def _material_qty_attributed_to_child(
    materials: list,
    child_product_name: str | None,
    child_supplier_name: str | None,
) -> float:
    """부모 자재 행 중 직하위 납품 품목명·협력사명과 연결되는 투입량 합(kg 등 입력 단위 그대로)."""
    cp = _norm(child_product_name)
    cs = _norm(child_supplier_name)
    total = 0.0
    for m in materials:
        mat_name = _norm(m.input_material_name)
        if not mat_name:
            continue
        hit = False
        if cp:
            if cp in mat_name or (len(mat_name) >= 2 and mat_name in cp):
                hit = True
        if not hit and cs:
            if cs in mat_name or (len(mat_name) >= 2 and mat_name in cs):
                hit = True
        if hit:
            total += _f(m.input_material_qty)
    return round(total, 6)


def _scopes_dict_from_product_result(pr: PcfProductResult | None) -> dict[str, float]:
    z = {s.value: 0.0 for s in PcfEmissionScope}
    if pr is None:
        return z
    if pr.scope_emissions:
        for se in pr.scope_emissions:
            if se.scope in z:
                z[se.scope] = round(z[se.scope] + float(se.co2e_kg or 0), 3)
        return z
    if pr.total_co2e_kg is not None:
        z[PcfEmissionScope.MATERIAL.value] = round(float(pr.total_co2e_kg), 3)
    return z


def _merge_scope_dicts(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    keys = sorted(set(a) | set(b))
    return {k: round(float(a.get(k, 0)) + float(b.get(k, 0)), 3) for k in keys}


def _scope_items_ordered(d: dict[str, float], keys: list[str]) -> list[PcfScopeEmissionItem]:
    return [PcfScopeEmissionItem(scope=k, co2e_kg=d.get(k, 0.0)) for k in keys]


def _scope_items_from_pr_rows(pr: PcfProductResult | None) -> list[PcfScopeEmissionItem]:
    if pr is None or not pr.scope_emissions:
        return []
    rows = sorted(pr.scope_emissions, key=lambda x: x.scope)
    return [
        PcfScopeEmissionItem(
            scope=x.scope,
            co2e_kg=float(x.co2e_kg) if x.co2e_kg is not None else None,
        )
        for x in rows
    ]


async def _resolve_actor_display_name(db: AsyncSession, actor: InvitationActorContext) -> str:
    fallback = f"사용자#{actor.user_id}"
    if actor.user_id <= 0:
        return fallback
    try:
        if actor.user_type == IamUserType.OPR.value:
            name = await db.scalar(
                select(IamOprProfile.name).where(IamOprProfile.user_id == actor.user_id).limit(1)
            )
            if isinstance(name, str) and name.strip():
                return name.strip()
            return fallback
        if actor.user_type == IamUserType.SUP.value:
            name = await db.scalar(
                select(IamSupplierProfile.name).where(IamSupplierProfile.user_id == actor.user_id).limit(1)
            )
            if isinstance(name, str) and name.strip():
                return name.strip()
            return fallback
        return fallback
    except Exception:
        return fallback


async def _resolve_user_display_name_by_id(db: AsyncSession, user_id: int | None) -> str | None:
    if user_id is None or user_id <= 0:
        return None
    # 우선 OPR/SUP 프로필의 name을 사용하고, 없으면 users.login_id로 폴백
    try:
        name_opr = await db.scalar(
            select(IamOprProfile.name).where(IamOprProfile.user_id == user_id).limit(1)
        )
        if isinstance(name_opr, str) and name_opr.strip():
            return name_opr.strip()
        name_sup = await db.scalar(
            select(IamSupplierProfile.name).where(IamSupplierProfile.user_id == user_id).limit(1)
        )
        if isinstance(name_sup, str) and name_sup.strip():
            return name_sup.strip()
        login_id = await db.scalar(select(IamUser.login_id).where(IamUser.id == user_id).limit(1))
        if isinstance(login_id, str) and login_id.strip():
            return login_id.strip()
        return f"사용자#{user_id}"
    except Exception:
        return f"사용자#{user_id}"


def _attach_scope_rows(
    *,
    product_result_id: int,
    scope_values: dict[str, float],
    data_source: str,
) -> list[PcfScopeEmission]:
    rows: list[PcfScopeEmission] = []
    for scope, val in scope_values.items():
        rows.append(
            PcfScopeEmission(
                pcf_product_result_id=product_result_id,
                scope=scope,
                co2e_kg=val,
                data_source=data_source,
            )
        )
    return rows


def _parse_optional_qty(raw: str | None) -> float | None:
    v = _f(raw)
    return v if v > 0 else None


def _apply_pcf_result_snapshot(
    res: PcfProductResult,
    *,
    product_variant_id: int,
    result_kind: str,
    merged_scopes: dict[str, float],
    reference_delivery_qty: float | None,
    reference_delivery_unit: str | None,
    unit_mass_kg: float | None,
) -> None:
    """월별 스코프 합(scope_sum)으로 강제 단위·질량당 PCF를 기록.

    - 선언(납품)단위당 PCF(kg CO2e/단위): ``scope_sum / reference_delivery_qty``
      → 협력사는 ``reference_delivery_qty = 납품수량 - 불량품수량``.
    - 제품 kg당 PCF: ``scope_sum / (reference_delivery_qty * unit_mass_kg)``
      (= 선언단위당 PCF / 단위실측중량(kg/단위)).
    """
    scope_sum = round(sum(merged_scopes.values()), 6)
    tr_raw = merged_scopes.get(PcfEmissionScope.TRANSPORT.value)
    transport_snap = round(float(tr_raw), 6) if tr_raw is not None else None
    res.product_variant_id = product_variant_id
    res.result_kind = result_kind
    res.total_co2e_scope_sum_kg = scope_sum
    res.total_co2e_kg = scope_sum
    res.transport_co2e_kg = transport_snap
    res.reference_delivery_qty = reference_delivery_qty
    u = reference_delivery_unit.strip() if reference_delivery_unit else ""
    res.reference_delivery_unit = u or None
    res.unit_mass_kg = unit_mass_kg
    if reference_delivery_qty is not None and reference_delivery_qty > 0:
        res.pcf_per_declared_unit_kg = round(scope_sum / reference_delivery_qty, 8)
    else:
        res.pcf_per_declared_unit_kg = None
    mass = None
    if (
        reference_delivery_qty is not None
        and unit_mass_kg is not None
        and reference_delivery_qty > 0
        and unit_mass_kg > 0
    ):
        mass = reference_delivery_qty * unit_mass_kg
    if mass is not None and mass > 0:
        res.pcf_per_product_mass_kg = round(scope_sum / mass, 8)
    else:
        res.pcf_per_product_mass_kg = None


_OPR_SCOPE_OUTPUT_ORDER = [
    PcfEmissionScope.MATERIAL.value,
    PcfEmissionScope.MINERAL.value,
    PcfEmissionScope.ENERGY.value,
    PcfEmissionScope.WASTE.value,
    PcfEmissionScope.TRANSPORT.value,
]

_SUP_SCOPE_OUTPUT_ORDER = [s.value for s in PcfEmissionScope]

# 직하위 중 PCF·전송 집계에 넣을 노드: 공급망 서브트리와 동일하게 초대만 된(added/invited) 건은 제외
_PC_DOWNSTREAM_COUNT_STATUSES = frozenset(
    {
        SupplyChainNodeStatus.APPROVED.value,
        SupplyChainNodeStatus.SIGNED_UP.value,
    }
)


def _filter_downstream_nodes_for_pcf(
    children: list,
    *,
    project_id: int,
    product_variant_id: int,
) -> list:
    """직하위 노드 중 실제 공급망 참여(승인·가입 완료)만 — added/invited 단독 행은 하위 협력사 수에서 제외."""
    out: list = []
    for c in children:
        if c.project_id != project_id:
            continue
        if getattr(c, "status", None) not in _PC_DOWNSTREAM_COUNT_STATUSES:
            continue
        out.append(c)
    return out


async def _collect_all_downstream_nodes_recursive(
    repo,
    node_id: int,
    project_id: int,
) -> list:
    """재귀적으로 모든 하위 노드를 수집 (직하위 + 그 하위의 모든 노드)."""
    result = []
    direct_children = await repo.list_child_nodes(node_id)
    
    for child in direct_children:
        if child.project_id != project_id:
            continue
        if getattr(child, "status", None) not in _PC_DOWNSTREAM_COUNT_STATUSES:
            continue
        
        result.append(child)
        # 재귀적으로 하위 노드들도 수집
        sub_children = await _collect_all_downstream_nodes_recursive(
            repo, child.id, project_id
        )
        result.extend(sub_children)
    
    return result


class PcfOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = PcfRepository(db)

    @staticmethod
    def _direct_child_dedupe_bucket_key(node) -> str:
        """협력사 공급망 UI(`dedupeApiSubtreeNodes`)와 동일: 업체명 trim+소문자, 없으면 supplier_id."""
        raw = (node.supplier.name if getattr(node, "supplier", None) else None) or ""
        name = raw.strip().lower()
        if name:
            return f"name:{name}"
        return f"sid:{node.supplier_id}"

    async def _direct_child_supplier_share_aggregate(
        self,
        children: list,
        reporting_year: int,
        reporting_month: int,
    ) -> tuple[int, int, list[ChildShareItem], bool]:
        """직접 하위 노드를 '업체 1곳' 단위로 집계 (공급망 트리 중복 제거와 동일 기준).

        동일 부모 아래 같은 업체명(표시명)으로 노드가 두 줄이면 노드 수만큼 집계되는 문제가 있다.
        협력사(supplier_id)만으로 묶으면, DB에 동일 업체명·서로 다른 supplier_id 레코드가 있을 때
        여전히 2로 잡힐 수 있어 **이름 정규화 키**로 묶는다.
        해당 업체에 매핑된 **모든** 직접 하위 노드가 전송(shared)일 때만 완료로 본다.
        """
        from collections import defaultdict

        by_bucket: dict[str, list] = defaultdict(list)
        for c in children:
            by_bucket[self._direct_child_dedupe_bucket_key(c)].append(c)

        child_items: list[ChildShareItem] = []
        shared_suppliers = 0
        for bucket in sorted(by_bucket.keys()):
            nodes = sorted(by_bucket[bucket], key=lambda n: n.id)
            statuses: list[str] = []
            for node in nodes:
                sh = await self._repo.get_upstream_share(
                    node.id, reporting_year, reporting_month
                )
                st = sh.status if sh else PcfShareStatus.NOT_SHARED.value
                statuses.append(st)
            all_nodes_shared = all(s == PcfShareStatus.SHARED.value for s in statuses)
            if all_nodes_shared:
                shared_suppliers += 1
            rep = nodes[0]
            display_status = (
                PcfShareStatus.SHARED.value
                if all_nodes_shared
                else next(
                    (s for s in statuses if s != PcfShareStatus.SHARED.value),
                    statuses[0] if statuses else PcfShareStatus.NOT_SHARED.value,
                )
            )
            child_items.append(
                ChildShareItem(
                    child_supply_chain_node_id=rep.id,
                    supplier_id=rep.supplier_id,
                    supplier_name=rep.supplier.name if rep.supplier else None,
                    share_status=display_status,
                    ready=all_nodes_shared,
                )
            )
        total_suppliers = len(by_bucket)
        all_shared = total_suppliers == 0 or shared_suppliers == total_suppliers
        return total_suppliers, shared_suppliers, child_items, all_shared

    async def supplier_subject_node_id(
        self,
        project_id: int,
        product_variant_id: int | None,
        supplier_id: int,
        preferred_supply_chain_node_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> int | None:
        n = await self._repo.resolve_node_for_supplier_subject(
            project_id,
            product_variant_id,
            supplier_id,
            preferred_supply_chain_node_id,
            actor_user_id,
        )
        return n.id if n else None

    async def bom_preview(
        self, project_id: int, product_variant_id: int
    ) -> BomPreviewOut | None:
        sp = await self._repo.get_product_variant_with_bom(product_variant_id)
        if sp is None:
            return None
        if not await self._repo.project_has_product(project_id, sp.product_id):
            return None
        bom = sp.bom
        nodes = await self._repo.list_nodes_for_product_variant(
            project_id, product_variant_id
        )
        node_items = [
            BomNodeItem(
                id=n.id,
                product_variant_id=n.product_variant_id,
                supplier_id=n.supplier_id,
                supplier_name=n.supplier.name if n.supplier else None,
                tier=n.tier,
                parent_supply_chain_node_id=n.supply_chain_node_id,
                status=n.status,
            )
            for n in nodes
        ]
        mat_count = len(nodes)
        return BomPreviewOut(
            product_variant_id=sp.id,
            product_variant_name=sp.name,
            product_variant_code=sp.code,
            bom_id=bom.id if bom else None,
            bom_code=bom.code if bom else None,
            material_summary=f"M-BOM — 공급망 노드 {mat_count}개",
            nodes=node_items,
        )

    async def readiness_opr_esg(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> PcfReadinessOprOut | None:
        if not await self._repo.assert_product_variant_belongs_to_product(
            product_variant_id, product_id
        ):
            return None
        if not await self._repo.project_has_product(project_id, product_id):
            return None
        nodes = await self._repo.list_nodes_for_product_variant(
            project_id, product_variant_id
        )
        tier1 = self._repo.list_tier1_nodes(nodes)
        suppliers: list[ReadinessSupplierItem] = []
        shared_n = 0
        for n in tier1:
            sh = await self._repo.get_upstream_share(n.id, reporting_year, reporting_month)
            ok = self._repo.is_tier1_upstream_shared_to_opr(sh)
            if ok:
                shared_n += 1
            sub = await self._repo.get_submission_for_node(
                n.id, reporting_year, reporting_month
            )
            suppliers.append(
                ReadinessSupplierItem(
                    supplier_id=n.supplier_id,
                    supplier_name=n.supplier.name if n.supplier else None,
                    supply_chain_node_id=n.id,
                    sup_submission_status=sub.status if sub else None,
                    ready=ok,
                )
            )
        total = len(tier1)
        cov, dqr = _coverage_dqr(shared_n, total)
        all_ok = total > 0 and shared_n == total
        return PcfReadinessOprOut(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            tier1_supplier_total=total,
            tier1_transfer_complete_count=shared_n,
            all_tier1_transferred_to_opr=all_ok,
            can_run_calculation=all_ok,
            data_coverage_pct=cov,
            avg_dqr=dqr,
            suppliers=suppliers,
        )

    async def readiness_supplier(
        self,
        *,
        project_id: int,
        product_id: int | None,
        product_variant_id: int | None,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> PcfReadinessSupplierOut | None:
        if supply_chain_node_id is None and product_variant_id is None:
            return None
        my_node = await self._repo.resolve_node_for_supplier_subject(
            project_id,
            product_variant_id,
            supplier_id,
            supply_chain_node_id,
            actor_user_id,
        )
        if my_node is None:
            return None
        pv_row = await self._repo.get_product_variant(my_node.product_variant_id)
        if pv_row is None:
            return None
        effective_pv = my_node.product_variant_id
        effective_product_id = pv_row.product_id
        # 노드가 프로젝트 공급망에 존재하면 세부제품·제품은 노드가 단일 기준( project_products 누락이어도 허용 )
        own = await self._repo.get_submission_for_node(
            my_node.id, reporting_year, reporting_month
        )
        sup_state = await self._repo.get_sup_monthly_state(
            my_node.id, reporting_year, reporting_month
        )
        own_ok = self._repo.is_supplier_pcf_input_ready(sup_state)
        # 직하위 + 모든 하위 노드를 재귀적으로 수집
        children = await _collect_all_downstream_nodes_recursive(
            self._repo, my_node.id, project_id
        )
        total_c, shared_n, child_items, all_shared = await self._direct_child_supplier_share_aggregate(
            children, reporting_year, reporting_month
        )
        if total_c == 0:
            cov, dqr = 100.0, 1.4
        else:
            cov, dqr = _coverage_dqr(shared_n, total_c)
        pr = await self._repo.latest_product_result_for_node(
            project_id=project_id,
            product_id=effective_product_id,
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        has_pcf = pr is not None and pr.total_co2e_kg is not None
        can_run = own_ok and all_shared
        return PcfReadinessSupplierOut(
            project_id=project_id,
            product_id=effective_product_id,
            product_variant_id=effective_pv,
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            sup_submission_status=own.status if own else None,
            own_pcf_input_ready=own_ok,
            child_total=total_c,
            child_shared_count=shared_n,
            all_children_shared=all_shared,
            has_pcf_result=has_pcf,
            can_run_calculation=can_run,
            data_coverage_pct=cov,
            avg_dqr=dqr,
            children=child_items,
        )

    async def execute_run_opr_esg(
        self,
        body: PcfRunExecuteIn,
        actor: InvitationActorContext,
    ) -> tuple[PcfRunExecuteOut | None, str | None]:
        if actor.user_type != IamUserType.OPR.value:
            return None, "원청(ESG)만 실행할 수 있습니다."
        rd = await self.readiness_opr_esg(
            project_id=body.project_id,
            product_id=body.product_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        if rd is None:
            return None, "스코프가 올바르지 않습니다."
        mode = (body.calculation_mode or "final").strip().lower()
        if mode not in {"partial", "final"}:
            return None, "calculation_mode 는 partial 또는 final 이어야 합니다."
        is_final = mode == "final"
        if is_final and not rd.can_run_calculation:
            return None, "최종 산정은 1차 협력사가 모두 원청으로 전송을 완료해야 실행할 수 있습니다."
        now = datetime.now(timezone.utc)
        run = PcfCalculationRun(
            project_id=body.project_id,
            product_id=body.product_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            run_kind=PcfCalcRunKind.BATCH.value if is_final else PcfCalcRunKind.NODE_ROLLUP.value,
            subject_supply_chain_node_id=None,
            status=PcfCalcRunStatus.PENDING.value,
            triggered_by_user_id=actor.user_id,
            started_at=now,
        )
        self._db.add(run)
        await self._db.flush()

        materials = await self._repo.list_opr_material_rows_for_month(
            project_id=body.project_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        energy_rows = await self._repo.list_opr_energy_rows_for_month(
            project_id=body.project_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        mineral_rows = await self._repo.list_opr_input_mineral_rows_for_month(
            project_id=body.project_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        production_rows = await self._repo.list_opr_production_rows_for_month(
            project_id=body.project_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        transport_rows = await self._repo.list_opr_transport_legs_for_month(
            project_id=body.project_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )

        scope_map = _scope_zero_dict()
        for r in materials:
            scope_map[PcfEmissionScope.MATERIAL.value] += _f(r.input_amount) * _f(
                r.material_emission_factor
            )
        for r in mineral_rows:
            scope_map[PcfEmissionScope.MINERAL.value] += _f(r.input_mineral_amount) * _f(
                r.mineral_emission_factor
            )
        for r in energy_rows:
            scope_map[PcfEmissionScope.ENERGY.value] += _f(r.energy_usage) * _f(
                r.energy_emission_factor
            )
        for r in production_rows:
            scope_map[PcfEmissionScope.WASTE.value] += _f(r.waste_qty) * _f(
                r.waste_emission_factor
            )
        for r in transport_rows:
            scope_map[PcfEmissionScope.TRANSPORT.value] += _f(r.transport_fuel_qty) * _f(
                r.transport_emission_factor
            )
        scope_map = {k: round(v, 6) for k, v in scope_map.items()}

        partial_total = round(sum(scope_map.values()), 6)
        production_qty = round(sum(_f(r.production_qty) for r in production_rows), 6)
        defective_qty = round(sum(_f(r.defective_qty) for r in production_rows), 6)
        net_output = round(production_qty - defective_qty, 6)
        unit_mass_candidates = [
            _f(getattr(r, "product_unit_capacity_kg", None))
            for r in production_rows
            if _f(getattr(r, "product_unit_capacity_kg", None)) > 0
        ]
        unit_mass_kg = (
            round(sum(unit_mass_candidates) / len(unit_mass_candidates), 8)
            if unit_mass_candidates
            else None
        )
        if net_output <= 0:
            return None, "생산량 - 불량품 수량이 0 이하입니다. 생산 정보를 확인해 주세요."

        # 최종 산정: 총배출 = 원청 자사 스코프 합 + (전송 완료된) 1차 협력사 각각의 최종 산정 total_co2e_kg 합
        # (구버전: 자재명에 협력사명 포함 × 단가 — 폐기)
        downstream_contrib = 0.0
        if is_final:
            tier1_nodes = self._repo.list_tier1_nodes(
                await self._repo.list_nodes_for_product_variant(
                    body.project_id, body.product_variant_id
                )
            )
            for n in tier1_nodes:
                sh = await self._repo.get_upstream_share(
                    n.id, body.reporting_year, body.reporting_month
                )
                if not self._repo.is_tier1_upstream_shared_to_opr(sh):
                    continue
                cpr = await self._repo.latest_product_result_for_node_with_scopes(
                    project_id=body.project_id,
                    product_id=body.product_id,
                    supply_chain_node_id=n.id,
                    reporting_year=body.reporting_year,
                    reporting_month=body.reporting_month,
                )
                if cpr is None or cpr.result_kind != PcfResultKind.FINAL.value:
                    continue
                if cpr.total_co2e_kg is not None:
                    downstream_contrib += float(cpr.total_co2e_kg)
            downstream_contrib = round(downstream_contrib, 6)

        total_co2e = round(partial_total + downstream_contrib, 6)
        res = PcfProductResult(
            project_id=body.project_id,
            product_id=body.product_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            owner_type=DataOwnerType.OPR.value,
            supplier_id=None,
            tier=PartnerTier.OPR.value,
            supply_chain_node_id=None,
            total_co2e_kg=total_co2e,
            functional_unit="1 제품",
            methodology_code="kj-pcf-v2-monthly-formula",
            run_status=PcfRunStatus.READY.value,
            pcf_calculation_run_id=run.id,
        )
        self._db.add(res)
        await self._db.flush()
        scope_map_final = dict(scope_map)
        if is_final and downstream_contrib > 0:
            scope_map_final[PcfEmissionScope.MATERIAL.value] = round(
                scope_map_final.get(PcfEmissionScope.MATERIAL.value, 0.0) + downstream_contrib, 6
            )
        for scope_row in _attach_scope_rows(
            product_result_id=res.id,
            scope_values=scope_map_final,
            data_source="kj-pcf-monthly-formula-opr-v2",
        ):
            self._db.add(scope_row)
        _apply_pcf_result_snapshot(
            res,
            product_variant_id=body.product_variant_id,
            result_kind=PcfResultKind.FINAL.value if is_final else PcfResultKind.PARTIAL.value,
            merged_scopes=scope_map_final,
            reference_delivery_qty=net_output,
            reference_delivery_unit="EA",
            unit_mass_kg=unit_mass_kg,
        )
        run.status = PcfCalcRunStatus.SUCCESS.value
        run.finished_at = datetime.now(timezone.utc)
        await self._db.flush()
        out_total = float(res.total_co2e_kg) if res.total_co2e_kg is not None else total_co2e
        actor_name = await _resolve_actor_display_name(self._db, actor)
        if actor_name.startswith("사용자#"):
            resolved = await _resolve_user_display_name_by_id(self._db, actor.user_id)
            if resolved:
                actor_name = resolved
        out = PcfRunExecuteOut(
            calculation_run_id=run.id,
            display_id=_display_run_id(run),
            status=run.status,
            total_co2e_kg=out_total,
            pcf_per_declared_unit_kg=(
                float(res.pcf_per_declared_unit_kg)
                if res.pcf_per_declared_unit_kg is not None
                else None
            ),
            pcf_per_product_mass_kg=(
                float(res.pcf_per_product_mass_kg)
                if res.pcf_per_product_mass_kg is not None
                else None
            ),
            executed_by_name=actor_name,
            product_result_id=res.id,
            scopes=_scope_items_ordered(scope_map_final, _OPR_SCOPE_OUTPUT_ORDER),
            logistics_total_co2e_kg=scope_map_final.get(PcfEmissionScope.TRANSPORT.value, 0.0),
            logistics_segments=[],
            message="원청 월별 PCF 산정 완료",
            opr_own_total_co2e_kg=float(partial_total),
            opr_tier1_upstream_total_co2e_kg=float(downstream_contrib) if is_final else 0.0,
        )
        return out, None

    async def execute_run_supplier(
        self,
        body: PcfRunExecuteIn,
        actor: InvitationActorContext,
    ) -> tuple[PcfRunExecuteOut | None, str | None]:
        if actor.user_type != IamUserType.SUP.value or actor.supplier_id is None:
            return None, "협력사만 실행할 수 있습니다."
        sid = actor.supplier_id
        rd = await self.readiness_supplier(
            project_id=body.project_id,
            product_id=body.product_id,
            product_variant_id=body.product_variant_id,
            supplier_id=sid,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            supply_chain_node_id=body.supply_chain_node_id,
            actor_user_id=actor.user_id,
        )
        if rd is None:
            return None, "공급망 노드를 찾을 수 없습니다."
        pid = rd.product_id
        pvid = rd.product_variant_id
        mode = (body.calculation_mode or "final").strip().lower()
        if mode not in {"partial", "final"}:
            return None, "calculation_mode 는 partial 또는 final 이어야 합니다."
        is_final = mode == "final"
        if not is_final and not rd.own_pcf_input_ready:
            return None, "부분 산정은 자사 입력(이상치 검정 완료) 후 실행할 수 있습니다."
        if is_final and not rd.can_run_calculation:
            return None, (
                "최종 산정은 자사 저장(이상치 검정 완료) 및 직접 하위 협력사 전송(공유) "
                "조건을 만족해야 합니다."
            )
        my_node2 = await self._db.get(SupplyChainNode, rd.supply_chain_node_id)
        effective_sid = int(my_node2.supplier_id) if my_node2 is not None else sid
        node_tier = int(my_node2.tier) if my_node2 else PartnerTier.TIER_1.value
        now = datetime.now(timezone.utc)
        run = PcfCalculationRun(
            project_id=body.project_id,
            product_id=pid,
            product_variant_id=pvid,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            run_kind=PcfCalcRunKind.NODE_ROLLUP.value if is_final else PcfCalcRunKind.BATCH.value,
            subject_supply_chain_node_id=rd.supply_chain_node_id,
            status=PcfCalcRunStatus.PENDING.value,
            triggered_by_user_id=actor.user_id,
            started_at=now,
        )
        self._db.add(run)
        await self._db.flush()
        materials = await self._repo.list_sup_material_rows_for_node_month(
            supply_chain_node_id=rd.supply_chain_node_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        energy_rows = await self._repo.list_sup_energy_rows_for_node_month(
            supply_chain_node_id=rd.supply_chain_node_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        delivered = await self._repo.get_primary_delivered_product_for_node_month(
            supply_chain_node_id=rd.supply_chain_node_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )
        transport_rows = await self._repo.list_sup_transport_legs_for_node_month(
            project_id=body.project_id,
            product_id=pid,
            supplier_id=effective_sid,
            supply_chain_node_id=rd.supply_chain_node_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )

        own_scopes = _scope_zero_dict()
        for r in materials:
            own_scopes[PcfEmissionScope.MATERIAL.value] += _f(r.input_material_qty) * _f(
                r.material_emission_factor
            )
            own_scopes[PcfEmissionScope.MINERAL.value] += _f(r.input_mineral_qty) * _f(
                r.mineral_emission_factor
            )
        for r in energy_rows:
            own_scopes[PcfEmissionScope.ENERGY.value] += _f(r.energy_usage) * _f(
                r.energy_emission_factor
            )
        if delivered is not None:
            own_scopes[PcfEmissionScope.WASTE.value] += _f(delivered.waste_qty) * _f(
                delivered.waste_emission_factor
            )
        for r in transport_rows:
            own_scopes[PcfEmissionScope.TRANSPORT.value] += _f(r.transport_fuel_qty) * _f(
                r.transport_emission_factor
            )
        own_scopes = {k: round(v, 6) for k, v in own_scopes.items()}

        # 납품 기준 분모: 총 납품이 아니라 (납품수량 − 불량품수량) = 순유효 납품량
        delivery_qty = _f(delivered.delivery_qty if delivered else None)
        defective_qty = _f(delivered.defective_qty if delivered else None)
        net_output = round(delivery_qty - defective_qty, 6)
        if net_output <= 0:
            return None, "납품 수량 - 불량품 수량이 0 이하입니다. 생산(납품) 제품 정보를 확인해 주세요."
        parent_unit_mass = _parse_optional_qty(
            delivered.product_unit_capacity_kg if delivered else None
        )

        downstream_contrib = 0.0
        if is_final:
            children = await self._repo.list_child_nodes(rd.supply_chain_node_id)
            children = _filter_downstream_nodes_for_pcf(
                children,
                project_id=body.project_id,
                product_variant_id=pvid,
            )
            # 직하위 중 전송·최종산정까지 된 노드만 집계 (이름 매칭 실패 시 단일 직하위면 자재 합으로 폴백)
            eligible = []
            for c in children:
                sh = await self._repo.get_upstream_share(
                    c.id, body.reporting_year, body.reporting_month
                )
                if sh is None or sh.status != PcfShareStatus.SHARED.value:
                    continue
                cpr = await self._repo.latest_product_result_for_node_with_scopes(
                    project_id=body.project_id,
                    product_id=pid,
                    supply_chain_node_id=c.id,
                    reporting_year=body.reporting_year,
                    reporting_month=body.reporting_month,
                )
                if cpr is None or cpr.result_kind != PcfResultKind.FINAL.value:
                    continue
                child_per_unit: float | None = None
                if cpr.pcf_per_product_mass_kg is not None and parent_unit_mass is not None and parent_unit_mass > 0:
                    child_per_unit = float(cpr.pcf_per_product_mass_kg) * float(parent_unit_mass)
                elif cpr.pcf_per_declared_unit_kg is not None:
                    child_per_unit = float(cpr.pcf_per_declared_unit_kg)
                if child_per_unit is None:
                    continue
                child_delivered = await self._repo.get_primary_delivered_product_for_node_month(
                    supply_chain_node_id=c.id,
                    reporting_year=body.reporting_year,
                    reporting_month=body.reporting_month,
                )
                eligible.append((c, cpr, float(child_per_unit), child_delivered))

            sum_all_material_qty = round(
                sum(_f(m.input_material_qty) for m in materials),
                6,
            )
            single_eligible = len(eligible) == 1

            for c, _cpr, child_per_unit, child_delivered in eligible:
                prod_raw = child_delivered.product_name if child_delivered else None
                sup_raw = c.supplier.name if c.supplier else None
                matched_qty = _material_qty_attributed_to_child(materials, prod_raw, sup_raw)
                if matched_qty <= 0 and single_eligible:
                    if sum_all_material_qty > 0:
                        matched_qty = sum_all_material_qty
                    else:
                        matched_qty = net_output
                downstream_contrib += child_per_unit * matched_qty

        merged_scopes = dict(own_scopes)
        own_only_total_kg = round(sum(own_scopes.values()), 6)
        if is_final and downstream_contrib > 0:
            merged_scopes[PcfEmissionScope.MATERIAL.value] = round(
                merged_scopes.get(PcfEmissionScope.MATERIAL.value, 0.0) + downstream_contrib, 6
            )
        total_co2e = round(sum(merged_scopes.values()), 6)
        # 선언단위당 PCF = 총배출 / net_output, kg당 = 총배출 / (net_output × 단위실측중량kg)
        ref_qty = net_output
        ref_unit = delivered.base_unit if delivered else None
        unit_mass = parent_unit_mass
        res = PcfProductResult(
            project_id=body.project_id,
            product_id=pid,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            owner_type=DataOwnerType.SUP.value,
            supplier_id=effective_sid,
            tier=node_tier,
            supply_chain_node_id=rd.supply_chain_node_id,
            total_co2e_kg=total_co2e,
            functional_unit=ref_unit or "1 제품",
            methodology_code="kj-pcf-v2-monthly-formula",
            run_status=PcfRunStatus.READY.value,
            pcf_calculation_run_id=run.id,
        )
        self._db.add(res)
        await self._db.flush()
        for scope_row in _attach_scope_rows(
            product_result_id=res.id,
            scope_values=merged_scopes,
            data_source="kj-pcf-monthly-formula-sup-v2",
        ):
            self._db.add(scope_row)
        _apply_pcf_result_snapshot(
            res,
            product_variant_id=pvid,
            result_kind=PcfResultKind.FINAL.value if is_final else PcfResultKind.PARTIAL.value,
            merged_scopes=merged_scopes,
            reference_delivery_qty=ref_qty,
            reference_delivery_unit=ref_unit,
            unit_mass_kg=unit_mass,
        )
        run.status = PcfCalcRunStatus.SUCCESS.value
        run.finished_at = datetime.now(timezone.utc)
        await self._db.flush()
        out_total = float(res.total_co2e_kg) if res.total_co2e_kg is not None else total_co2e
        actor_name = await _resolve_actor_display_name(self._db, actor)
        if actor_name.startswith("사용자#"):
            resolved = await _resolve_user_display_name_by_id(self._db, actor.user_id)
            if resolved:
                actor_name = resolved
        out = PcfRunExecuteOut(
            calculation_run_id=run.id,
            display_id=_display_run_id(run),
            status=run.status,
            total_co2e_kg=out_total,
            pcf_per_declared_unit_kg=(
                float(res.pcf_per_declared_unit_kg)
                if res.pcf_per_declared_unit_kg is not None
                else None
            ),
            pcf_per_product_mass_kg=(
                float(res.pcf_per_product_mass_kg)
                if res.pcf_per_product_mass_kg is not None
                else None
            ),
            executed_by_name=actor_name,
            product_result_id=res.id,
            scopes=_scope_items_ordered(merged_scopes, _SUP_SCOPE_OUTPUT_ORDER),
            logistics_total_co2e_kg=merged_scopes.get(PcfEmissionScope.TRANSPORT.value, 0.0),
            logistics_segments=[],
            message="협력사 월별 PCF 산정 완료",
            opr_own_total_co2e_kg=float(own_only_total_kg),
            opr_tier1_upstream_total_co2e_kg=float(downstream_contrib) if is_final else 0.0,
        )
        return out, None

    async def list_logistics_segments(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
        actor: InvitationActorContext,
    ) -> tuple[PcfLogisticsSegmentsOut | None, str | None]:
        node = await self._repo.get_supply_chain_node_by_id(supply_chain_node_id)
        if node is None:
            return None, "공급망 노드를 찾을 수 없습니다."
        if node.project_id != project_id or node.product_variant_id != product_variant_id:
            return None, "노드가 프로젝트·세부제품과 일치하지 않습니다."
        sp = await self._repo.get_product_variant_with_bom(product_variant_id)
        if sp is None or sp.product_id != product_id:
            return None, "세부제품이 제품과 일치하지 않습니다."
        if actor.user_type == IamUserType.SUP.value:
            if actor.supplier_id is None:
                return None, "협력사만 조회할 수 있습니다."
            allowed = await self._repo.supplier_ids_for_user_project(
                project_id, actor.supplier_id, actor.user_id
            )
            if node.supplier_id not in allowed:
                return None, "본인 노드의 운송 구간만 조회할 수 있습니다."
        rows = await self._repo.list_logistics_segment_results_with_legs(
            supply_chain_node_id=supply_chain_node_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        segs: list[PcfLogisticsSegmentOut] = []
        total = 0.0
        for seg, leg in rows:
            v = float(seg.co2e_kg) if seg.co2e_kg is not None else 0.0
            total += v
            segs.append(
                PcfLogisticsSegmentOut(
                    sup_transport_info_id=seg.sup_transport_info_id,
                    product_name=leg.product_name,
                    co2e_kg=float(seg.co2e_kg) if seg.co2e_kg is not None else None,
                    distance_km=float(seg.distance_km) if seg.distance_km is not None else None,
                    cargo_tonnes=float(seg.cargo_tonnes) if seg.cargo_tonnes is not None else None,
                    co2e_calculation_method=seg.co2e_calculation_method,
                    data_source=seg.data_source,
                )
            )
        return (
            PcfLogisticsSegmentsOut(
                supply_chain_node_id=supply_chain_node_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                segments=segs,
                logistics_total_co2e_kg=round(total, 6),
            ),
            None,
        )

    async def list_runs(
        self,
        *,
        project_id: int,
        product_id: int | None,
        product_variant_id: int | None,
        reporting_year: int | None,
        reporting_month: int | None,
        subject_node_id: int | None,
        only_opr_executed_runs: bool = False,
        limit: int,
        offset: int,
    ) -> list[PcfRunListItem]:
        runs_raw = await self._repo.list_calculation_runs(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            subject_supply_chain_node_id=subject_node_id,
            only_opr_executed_runs=only_opr_executed_runs,
            # 최신값 dedupe를 위해 여유 있게 가져온 뒤 메모리에서 그룹 최신 1건 선택
            limit=max(limit * 5, 200),
            offset=0,
        )
        latest_by_key: dict[tuple[int, int, int | None, int, int, str, int | None], PcfCalculationRun] = {}
        for run in runs_raw:
            k = (
                run.project_id,
                run.product_id,
                run.product_variant_id,
                run.reporting_year,
                run.reporting_month,
                run.run_kind,
                run.subject_supply_chain_node_id,
            )
            prev = latest_by_key.get(k)
            if prev is None or run.id > prev.id:
                latest_by_key[k] = run
        runs = sorted(latest_by_key.values(), key=lambda r: r.id, reverse=True)
        if offset > 0:
            runs = runs[offset:]
        runs = runs[:limit]
        out: list[PcfRunListItem] = []
        for run in runs:
            prod = await self._repo.get_product(run.product_id)
            bom_label = None
            if run.product_variant_id:
                sp = await self._repo.get_product_variant_with_bom(run.product_variant_id)
                if sp and sp.bom:
                    bom_label = sp.bom.code or f"BOM#{sp.bom.id}"
            # 첫 번째 결과에서 총배출·커버리지 힌트
            total = None
            per_declared = None
            per_mass = None
            cov = None
            pr0 = await self._repo.get_first_product_result_for_run(run.id)
            scopes_list: list[PcfScopeEmissionItem] = []
            if pr0 and pr0.total_co2e_kg is not None:
                total = float(pr0.total_co2e_kg)
            if pr0 and pr0.pcf_per_declared_unit_kg is not None:
                per_declared = float(pr0.pcf_per_declared_unit_kg)
            if pr0 and pr0.pcf_per_product_mass_kg is not None:
                per_mass = float(pr0.pcf_per_product_mass_kg)
            # 과거 실행에 unit_mass 스냅샷이 비어 있는 경우, OPR 생산정보의 실측중량으로 보정
            if (
                per_mass is None
                and per_declared is not None
                and run.subject_supply_chain_node_id is None
                and run.product_variant_id is not None
            ):
                prod_rows = await self._repo.list_opr_production_rows_for_month(
                    project_id=run.project_id,
                    product_variant_id=run.product_variant_id,
                    reporting_year=run.reporting_year,
                    reporting_month=run.reporting_month,
                )
                unit_masses = [
                    _f(getattr(x, "product_unit_capacity_kg", None))
                    for x in prod_rows
                    if _f(getattr(x, "product_unit_capacity_kg", None)) > 0
                ]
                if unit_masses:
                    avg_unit_mass = sum(unit_masses) / len(unit_masses)
                    if avg_unit_mass > 0:
                        per_mass = round(per_declared / avg_unit_mass, 8)
            if pr0 is not None:
                scopes_list = _scope_items_from_pr_rows(pr0)
            executed_by_name = await _resolve_user_display_name_by_id(
                self._db, run.triggered_by_user_id
            )
            out.append(
                PcfRunListItem(
                    id=run.id,
                    display_id=_display_run_id(run),
                    project_id=run.project_id,
                    product_id=run.product_id,
                    product_name=prod.name if prod else None,
                    product_variant_id=run.product_variant_id,
                    bom_label=bom_label,
                    reporting_year=run.reporting_year,
                    reporting_month=run.reporting_month,
                    run_kind=run.run_kind,
                    status=run.status,
                    subject_supply_chain_node_id=run.subject_supply_chain_node_id,
                    data_coverage_pct=cov,
                    total_co2e_kg=total,
                    pcf_per_declared_unit_kg=per_declared,
                    pcf_per_product_mass_kg=per_mass,
                    triggered_by_user_id=run.triggered_by_user_id,
                    executed_by_name=executed_by_name,
                    scopes=scopes_list,
                    created_at=run.created_at,
                    finished_at=run.finished_at,
                )
            )
        return out

    async def get_run_detail(
        self,
        *,
        run_id: int,
        project_id: int,
        actor: InvitationActorContext,
    ) -> tuple[PcfRunDetailOut | None, str | None]:
        run = await self._repo.get_run(run_id)
        if run is None:
            return None, "산정 실행을 찾을 수 없습니다."
        if run.project_id != project_id:
            return None, "프로젝트가 일치하지 않습니다."
        if actor.user_type == IamUserType.SUP.value:
            if actor.supplier_id is None or run.product_variant_id is None:
                return None, "이 산정 실행을 조회할 권한이 없습니다."
            subj = run.subject_supply_chain_node_id
            if subj is None:
                return None, "이 산정 실행을 조회할 권한이 없습니다."
            sn = await self._db.get(SupplyChainNode, subj)
            allowed = await self._repo.supplier_ids_for_user_project(
                project_id, actor.supplier_id, actor.user_id
            )
            if (
                sn is None
                or sn.project_id != project_id
                or sn.supplier_id not in allowed
                or sn.product_variant_id != run.product_variant_id
            ):
                return None, "이 산정 실행을 조회할 권한이 없습니다."
        prod = await self._repo.get_product(run.product_id)
        bom_label = None
        if run.product_variant_id:
            sp = await self._repo.get_product_variant_with_bom(run.product_variant_id)
            if sp and sp.bom:
                bom_label = sp.bom.code or f"BOM#{sp.bom.id}"
        pr_first: PcfProductResult | None = None
        total: float | None = None
        scopes_list: list[PcfScopeEmissionItem] = []
        if run.product_results:
            pr_first = sorted(run.product_results, key=lambda p: p.id)[0]
            scopes_list = _scope_items_from_pr_rows(pr_first)
            if pr_first.total_co2e_kg is not None:
                total = float(pr_first.total_co2e_kg)
        return (
            PcfRunDetailOut(
                id=run.id,
                display_id=_display_run_id(run),
                project_id=run.project_id,
                product_id=run.product_id,
                product_name=prod.name if prod else None,
                product_variant_id=run.product_variant_id,
                bom_label=bom_label,
                reporting_year=run.reporting_year,
                reporting_month=run.reporting_month,
                run_kind=run.run_kind,
                status=run.status,
                subject_supply_chain_node_id=run.subject_supply_chain_node_id,
                product_result_id=pr_first.id if pr_first else None,
                total_co2e_kg=total,
                scopes=scopes_list,
                created_at=run.created_at,
                finished_at=run.finished_at,
            ),
            None,
        )

    async def transfer_readiness(
        self,
        *,
        project_id: int,
        product_id: int | None,
        product_variant_id: int | None,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> TransferReadinessOut | None:
        if supply_chain_node_id is None and product_variant_id is None:
            return None
        my_node = await self._repo.resolve_node_for_supplier_subject(
            project_id,
            product_variant_id,
            supplier_id,
            supply_chain_node_id,
            actor_user_id,
        )
        if my_node is None:
            return None
        pv_row = await self._repo.get_product_variant(my_node.product_variant_id)
        if pv_row is None:
            return None
        effective_pv = my_node.product_variant_id
        effective_product_id = pv_row.product_id
        own = await self._repo.get_submission_for_node(
            my_node.id, reporting_year, reporting_month
        )
        sup_state = await self._repo.get_sup_monthly_state(
            my_node.id, reporting_year, reporting_month
        )
        own_input_ready = self._repo.is_supplier_pcf_input_ready(sup_state)
        own_share = await self._repo.get_upstream_share(my_node.id, reporting_year, reporting_month)
        already_transferred = (
            own_share is not None and own_share.status == PcfShareStatus.SHARED.value
        )
        direct_req_pending_count = await self._repo.count_pending_direct_requests_for_target_node(
            project_id=project_id,
            product_id=effective_product_id,
            product_variant_id=effective_pv,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            target_supply_chain_node_id=my_node.id,
        )
        # readiness_supplier와 동일: 직하위만이 아니라 본 노드 아래 **전체 하위** 노드로 집계
        children = await _collect_all_downstream_nodes_recursive(
            self._repo, my_node.id, project_id
        )
        total_c, shared_n, _, all_children = await self._direct_child_supplier_share_aggregate(
            children, reporting_year, reporting_month
        )
        pr = await self._repo.latest_product_result_for_node(
            project_id=project_id,
            product_id=effective_product_id,
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        pcf_ok = pr is not None and pr.total_co2e_kg is not None
        can = own_input_ready and all_children and pcf_ok
        return TransferReadinessOut(
            project_id=project_id,
            product_id=effective_product_id,
            product_variant_id=effective_pv,
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            own_pcf_input_ready=own_input_ready,
            all_children_transferred=all_children,
            child_total=total_c,
            child_transferred_count=shared_n,
            pcf_calculation_done=pcf_ok,
            can_transfer=can,
            has_direct_request_pending=direct_req_pending_count > 0,
            direct_request_pending_count=direct_req_pending_count,
            already_transferred=already_transferred,
        )

    async def transfer_share_to_parent(
        self,
        *,
        project_id: int,
        product_id: int | None,
        product_variant_id: int | None,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        result_kind: str = PcfResultKind.FINAL.value,
        supply_chain_node_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> tuple[TransferShareOut | None, str | None]:
        requested_kind = (result_kind or "").strip().lower()
        if requested_kind not in (PcfResultKind.PARTIAL.value, PcfResultKind.FINAL.value):
            return None, "result_kind는 partial 또는 final만 허용됩니다."
        tr = await self.transfer_readiness(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            supplier_id=supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            supply_chain_node_id=supply_chain_node_id,
            actor_user_id=actor_user_id,
        )
        if tr is None:
            return None, "노드를 찾을 수 없습니다."
        if not tr.can_transfer:
            return None, (
                "전송 조건: 자사 저장(이상치 검정 완료)·직접 하위 전송 완료·PCF 산정 완료를 "
                "충족해야 합니다."
            )
        my_node = await self._db.get(SupplyChainNode, tr.supply_chain_node_id)
        assert my_node is not None
        pid = tr.product_id
        pvid = tr.product_variant_id
        selected_result = await self._repo.latest_product_result_for_node_by_kind(
            project_id=project_id,
            product_id=pid,
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            result_kind=requested_kind,
        )
        if selected_result is None or selected_result.total_co2e_kg is None:
            if requested_kind == PcfResultKind.FINAL.value:
                return None, "최종산정 결과가 없습니다. 최종산정 완료 후 전송해 주세요."
            return None, "부분산정 결과가 없습니다. 부분산정 완료 후 전송해 주세요."
        if (
            requested_kind == PcfResultKind.PARTIAL.value
            and not tr.has_direct_request_pending
        ):
            return None, "직접요청 수신 상태에서만 부분산정 결과 전송이 가능합니다."
        own = await self._repo.get_submission_for_node(
            my_node.id, reporting_year, reporting_month
        )
        row = await self._repo.upsert_upstream_share_shared(
            child_node=my_node,
            project_id=project_id,
            product_id=pid,
            product_variant_id=pvid,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            submission_id=own.id if own else None,
        )
        sub_final = await self._repo.mark_sup_submission_submitted_after_transfer(
            supply_chain_node_id=my_node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        if sub_final is not None:
            from aifixr.apps.notification.v1.spokes.services.data_mgmt_notification_trigger import (
                on_pcf_transfer_completed,
            )

            await on_pcf_transfer_completed(
                self._db,
                child_supply_chain_node_id=my_node.id,
                submission=sub_final,
            )
        return (
            TransferShareOut(
                upstream_share_id=row.id,
                status=row.status,
                shared_at=row.shared_at,
                shared_result_kind=requested_kind,
            ),
            None,
        )
