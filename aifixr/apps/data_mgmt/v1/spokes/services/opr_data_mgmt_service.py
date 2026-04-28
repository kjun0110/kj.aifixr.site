"""
원청(OPR) 데이터 관리 규칙 서비스.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.repositories import OprDataMgmtRepository
from aifixr.apps.data_mgmt.v1.models.bases import (
    OprMonthlyDataState,
    OprProcessActivity,
)
from aifixr.apps.data_mgmt.v1.models.bases.opr_energy_info import OprEnergyInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_input_mineral import OprInputMineral
from aifixr.apps.data_mgmt.v1.models.bases.opr_material_info import OprMaterialInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_production_info import OprProductionInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_transport_info import OprTransportInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_workplace_contact import OprWorkplaceContact
from aifixr.apps.data_mgmt.v1.models.enums import OprOutlierReviewPhase, OprTeam
from aifixr.apps.data_mgmt.v1.models.enums.sup_submission_status import SupSubmissionStatus
from aifixr.apps.data_mgmt.v1.models.transfers.opr_data_mgmt import (
    BomAndPeriodBrief,
    OprAnchorCompanyResponse,
    OprMonthlyOverviewResponse,
    OprPcfReadinessResponse,
    OprTier0EquipmentRow,
    OprTier0RowContextResponse,
    OprTier0WorkplaceRow,
    OprMonthlyTierRow,
    OprProcessActivityItem,
    OprProcessActivityListResponse,
    OprProcessActivitySaveRequest,
    OprProcessActivitySaveResponse,
    OprQueryRequest,
    OprQueryResponse,
    OprProductVariantResultItem,
    ValidationFlag,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_data_mgmt_dates import (
    intersect_month_lists,
    months_in_inclusive_range,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_data_mgmt_outlier_stub_service import (
    OprDataMgmtOutlierStubService,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_data_mgmt_validation_service import (
    OprDataMgmtValidationService,
)
from aifixr.apps.data_mgmt.v1.models.transfers.opr_tier0_factory import (
    OprTier0FactoryDataResponse,
    OprTier0FactoryDataSaveRequest,
    OprTier0FactoryDataSaveResponse,
    OprTier0ImportPreviewResponse,
    OprTier0EnergyRowDto,
    OprTier0MaterialRowDto,
    OprTier0ProductionRowDto,
    OprTier0TransportRowDto,
    OprTier0WorkplaceContactRowDto,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_tier0_excel_import_service import (
    parse_tier0_import_xlsx_bytes,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_tier0_excel_layout import (
    HEADERS_PRODUCTION,
    HEADERS_TRANSPORT,
    TIER0_EXPORT_TAB_TITLES_KO,
    tier0_safe_excel_sheet_title,
)
from aifixr.apps.supply_chain.v1.hub.repositories import SupplyContractRepository
from aifixr.apps.supply_chain.v1.models.bases import Supplier, SupplyChainNode
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.supply_chain.v1.spokes.services.supply_chain_node_dedupe import (
    dedupe_supply_chain_nodes_for_tree,
    dedupe_supply_chain_nodes_same_parent_same_display_name,
)
from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.invitation.v1.models.enums import InvitationStatus
from aifixr.apps.pcf.v1.hub.repositories.pcf_repository import PcfRepository
from aifixr.apps.pcf.v1.models.bases import PcfProductResult
from aifixr.apps.pcf.v1.models.enums import PcfResultKind, PcfShareStatus

PCF_SUPPLIER_DONE_STATUSES = frozenset(
    {
        SupSubmissionStatus.SUBMITTED.value,
        SupSubmissionStatus.APPROVED.value,
    }
)


def _own_total_and_per_kg_from_pcf(
    pr: PcfProductResult | None,
) -> tuple[float | None, float | None, str | None]:
    """총배출(kg), kg당 kgCO2e, 레거시 표시용 문자열(kg당)."""
    if pr is None:
        return None, None, None
    total = float(pr.total_co2e_kg) if pr.total_co2e_kg is not None else None
    per_kg = float(pr.pcf_per_product_mass_kg) if pr.pcf_per_product_mass_kg is not None else None
    pcf_str: str | None = None
    if per_kg is not None:
        pcf_str = f"{per_kg:.6f}".rstrip("0").rstrip(".")
    return total, per_kg, pcf_str


def _monthly_overview_nodes_dfs_order_and_effective_tier(
    nodes: list[SupplyChainNode],
) -> list[tuple[SupplyChainNode, int]]:
    """
    월별 overview 행 순서·차수 결정.

    - 차수는 DB `tier`가 아니라 `supply_chain_node_id` 부모 체인으로 계산
      (직하위 원청=1차, 그 하위=2차…).
    - OPR DataView 트리는 행이 DFS(전위) 순이어야 부모-자식이 맞게 쌓임.
      기존 (tier, id) 정렬은 같은 차수를 한꺼번에 보내 BFS가 되어 트리가 틀어짐.
    """
    if not nodes:
        return []
    by_id = {n.id: n for n in nodes}
    children: dict[int | None, list[SupplyChainNode]] = {}
    for n in nodes:
        children.setdefault(n.supply_chain_node_id, []).append(n)
    for lst in children.values():
        lst.sort(key=lambda x: x.id)

    memo: dict[int, int] = {}

    def tier_of(nid: int) -> int:
        if nid in memo:
            return memo[nid]
        n = by_id[nid]
        pid = n.supply_chain_node_id
        if pid is None:
            t = 1
        elif pid in by_id:
            t = 1 + tier_of(pid)
        else:
            t = n.tier if n.tier is not None else 1
        memo[nid] = t
        return t

    ordered: list[tuple[SupplyChainNode, int]] = []
    visited: set[int] = set()

    def walk(parent_key: int | None) -> None:
        for c in children.get(parent_key, []):
            ordered.append((c, tier_of(c.id)))
            visited.add(c.id)
            walk(c.id)

    walk(None)

    for n in nodes:
        if n.id not in visited:
            ordered.append((n, tier_of(n.id)))

    return ordered


def _supplier_display_name(
    sup: Supplier | None,
    *,
    supplier_id: int | None = None,
) -> str:
    """협력사명이 비어 있으면 코드·조직명·ID 순으로 표시. 관계 미로드 시 supplier_id로 폴백."""
    if sup is not None:
        n = (sup.name or "").strip()
        if n:
            return n
        c = (sup.code or "").strip()
        if c:
            return c
        org = getattr(sup, "organization", None)
        if org is not None:
            on = (org.name or "").strip()
            if on:
                return on
            oc = (org.code or "").strip()
            if oc:
                return oc
        return f"협력사 #{sup.id}"
    if supplier_id is not None:
        return f"협력사 #{supplier_id}"
    return ""


def _http_exception_detail_str(detail: object) -> str:
    if isinstance(detail, str):
        return detail
    return str(detail)


def _infer_emission_factor_unit_by_amount_unit(unit_raw: str | None) -> str | None:
    u = (unit_raw or "").strip().lower()
    if u in {"kg", "g"}:
        return "kgCO2e/kg"
    if u in {"ton", "t"}:
        return "kgCO2e/ton"
    if u in {"l"}:
        return "kgCO2e/L"
    if u in {"kwh"}:
        return "kgCO2e/kWh"
    if u in {"mj", "gj"}:
        return "kgCO2e/MJ"
    if u in {"m3", "m³", "nm3", "nm³"}:
        return "kgCO2e/Nm3"
    return None


class OprDataMgmtService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = OprDataMgmtRepository(db)
        self._validation = OprDataMgmtValidationService()
        self._outlier = OprDataMgmtOutlierStubService()

    def _resolve_months(
        self,
        project_start: date,
        project_end: date,
        body: OprQueryRequest,
    ) -> list[tuple[int, int]]:
        proj_months = months_in_inclusive_range(project_start, project_end)
        if body.product_variant_id is not None:
            if body.selected_months:
                sel = [
                    (int(a[0]), int(a[1])) for a in body.selected_months if len(a) >= 2
                ]
                return intersect_month_lists(proj_months, sel)
            return proj_months
        if body.period_start is None or body.period_end is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="제품 변형 미선택 시 period_start·period_end가 필요합니다.",
            )
        user_months = months_in_inclusive_range(body.period_start, body.period_end)
        return intersect_month_lists(proj_months, user_months)

    async def query(self, body: OprQueryRequest) -> OprQueryResponse:
        if body.opr_customer_id is not None:
            return await self._query_customer_scope(body)
        return await self._query_single_branch(body)

    async def _query_single_branch(self, body: OprQueryRequest) -> OprQueryResponse:
        assert body.cust_branch_id is not None
        bid = body.cust_branch_id
        proj = await self._repo.get_project_by_branch(bid)
        if proj is None:
            raise HTTPException(
                status_code=404, detail="지사에 연결된 프로젝트가 없습니다."
            )

        months = self._resolve_months(proj.start_date, proj.end_date, body)
        if not months:
            raise HTTPException(
                status_code=400, detail="선택한 기간과 프로젝트 기간이 겹치지 않습니다."
            )

        if body.product_variant_id is not None:
            sp = await self._repo.get_product_variant(body.product_variant_id)
            if sp is None:
                raise HTTPException(
                    status_code=404, detail="제품 변형을 찾을 수 없습니다."
                )
            pd = await self._repo.get_product(sp.product_id)
            if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
                raise HTTPException(
                    status_code=400,
                    detail="제품 변형이 해당 지사 프로젝트에 속하지 않습니다.",
                )
            if body.product_id is not None and body.product_id != sp.product_id:
                raise HTTPException(
                    status_code=400,
                    detail="product_id가 제품 변형과 일치하지 않습니다.",
                )
            bom = await self._repo.get_bom_by_product_variant(sp.id)
            items = [
                OprProductVariantResultItem(
                    product_variant_id=sp.id,
                    product_variant_name=sp.name,
                    product_variant_code=sp.code,
                    product_id=pd.id,
                    product_name=pd.name,
                    bom_code=bom.code if bom else None,
                    month_count=len(months),
                    cust_branch_id=bid,
                    project_id=proj.id,
                )
            ]
        else:
            sub_list = await self._repo.list_product_variants(proj.id, body.product_id)
            items = []
            for sp in sub_list:
                pd = await self._repo.get_product(sp.product_id)
                if pd is None:
                    continue
                bom = await self._repo.get_bom_by_product_variant(sp.id)
                items.append(
                    OprProductVariantResultItem(
                        product_variant_id=sp.id,
                        product_variant_name=sp.name,
                        product_variant_code=sp.code,
                        product_id=pd.id,
                        product_name=pd.name,
                        bom_code=bom.code if bom else None,
                        month_count=len(months),
                        cust_branch_id=bid,
                        project_id=proj.id,
                    )
                )

        max_m = max((i.month_count for i in items), default=0)
        summary = f"{len(items)}개 제품 변형 / {max_m}개 월"
        return OprQueryResponse(
            project_id=proj.id,
            cust_branch_id=bid,
            opr_customer_id=None,
            product_variants=items,
            summary_text=summary,
        )

    async def _query_customer_scope(self, body: OprQueryRequest) -> OprQueryResponse:
        assert body.opr_customer_id is not None
        cust_id = body.opr_customer_id
        branch_ids = await self._repo.list_branch_ids_for_customer(cust_id)
        if not branch_ids:
            raise HTTPException(
                status_code=404,
                detail="고객사에 등록된 지사가 없습니다.",
            )

        if body.product_variant_id is not None:
            last_err: HTTPException | None = None
            for bid in branch_ids:
                sub = body.model_copy(
                    update={"cust_branch_id": bid, "opr_customer_id": None}
                )
                try:
                    return await self._query_single_branch(sub)
                except HTTPException as e:
                    last_err = e
                    ds = _http_exception_detail_str(e.detail)
                    if e.status_code == 404 and (
                        "프로젝트" in ds or "제품 변형을 찾을 수" in ds
                    ):
                        continue
                    if e.status_code == 400 and (
                        "겹치지" in ds
                        or "속하지 않습니다" in ds
                        or "일치하지 않습니다" in ds
                    ):
                        continue
                    raise
            if last_err is not None:
                raise last_err
            raise HTTPException(
                status_code=404,
                detail="제품 변형을 해당 고객사 프로젝트에서 찾을 수 없습니다.",
            )

        all_items: list[OprProductVariantResultItem] = []
        for bid in branch_ids:
            sub = body.model_copy(
                update={"cust_branch_id": bid, "opr_customer_id": None}
            )
            try:
                res = await self._query_single_branch(sub)
            except HTTPException as e:
                ds = _http_exception_detail_str(e.detail)
                if e.status_code == 404 and "프로젝트" in ds:
                    continue
                if e.status_code == 400 and "겹치지" in ds:
                    continue
                raise
            all_items.extend(res.product_variants)

        if not all_items:
            raise HTTPException(
                status_code=400,
                detail="조회 기간·조건에 맞는 제품 변형이 없습니다.",
            )
        max_m = max((i.month_count for i in all_items), default=0)
        summary = f"{len(all_items)}개 제품 변형 / {max_m}개 월"
        return OprQueryResponse(
            project_id=None,
            cust_branch_id=None,
            opr_customer_id=cust_id,
            product_variants=all_items,
            summary_text=summary,
        )

    async def collect_export_flat_rows(
        self, body: OprQueryRequest
    ) -> list[dict[str, Any]]:
        """조회 조건과 동일 스코프의 공정활동 행을 평탄화 (CSV/XLSX)."""
        res = await self.query(body)
        out: list[dict[str, Any]] = []
        for item in res.product_variants:
            bid = item.cust_branch_id
            proj = await self._repo.get_project_by_branch(bid)
            if proj is None:
                continue
            sub_body = body.model_copy(
                update={"cust_branch_id": bid, "opr_customer_id": None}
            )
            months = self._resolve_months(proj.start_date, proj.end_date, sub_body)
            sp = await self._repo.get_product_variant(item.product_variant_id)
            if sp is None:
                continue
            pd = await self._repo.get_product(sp.product_id)
            if pd is None:
                continue
            for y, m in months:
                acts = await self._repo.list_process_activities(proj.id, pd.id, y, m)
                for a in acts:
                    out.append(
                        {
                            "product_variant_id": sp.id,
                            "product_variant_name": sp.name,
                            "product_name": pd.name,
                            "cust_branch_id": bid,
                            "project_id": proj.id,
                            "reporting_year": y,
                            "reporting_month": m,
                            "process_name": a.process_name,
                            "input_material_name": a.input_material_name,
                            "input_material_qty": a.input_material_qty,
                            "energy_usage": a.energy_usage,
                            "output_good_qty": a.output_good_qty,
                        }
                    )
        return out

    @staticmethod
    def _safe_export_filename_part(raw: str, max_len: int = 72) -> str:
        s = (raw or "").strip()
        for ch in '\\/:*?"<>|':
            s = s.replace(ch, "_")
        s = " ".join(s.split())
        if len(s) > max_len:
            s = s[: max_len - 3] + "..."
        return s or "export"

    async def build_opr_flat_export_filename(self, body: OprQueryRequest, ext: str) -> str:
        """조회 스코프 기반 CSV/XLSX 저장 파일명: 프로젝트_세부제품_YYYYMM (또는 월 범위)."""
        res = await self.query(body)
        variants = res.product_variants
        if not variants:
            return f"opr_data_mgmt_export.{ext}"

        first = variants[0]
        bid = first.cust_branch_id
        if body.cust_branch_id is not None:
            sub_body = body
        else:
            sub_body = body.model_copy(
                update={"cust_branch_id": bid, "opr_customer_id": None}
            )

        proj = await self._repo.get_project_by_branch(bid)
        if proj is None:
            return f"opr_data_mgmt_export.{ext}"

        project_part = self._safe_export_filename_part(proj.name)

        if body.product_variant_id is not None:
            sp = await self._repo.get_product_variant(body.product_variant_id)
            label = (
                (sp.code or sp.name or "").strip()
                if sp is not None
                else f"pv{body.product_variant_id}"
            )
            variant_part = self._safe_export_filename_part(label)
        elif len(variants) == 1:
            v0 = variants[0]
            label = (v0.product_variant_code or v0.product_variant_name or "").strip()
            variant_part = self._safe_export_filename_part(
                label or f"pv{v0.product_variant_id}"
            )
        else:
            variant_part = f"variants_{len(variants)}"

        months = self._resolve_months(proj.start_date, proj.end_date, sub_body)
        if not months:
            ym_part = "nodate"
        elif len(months) == 1:
            y, m = months[0]
            ym_part = f"{y}{m:02d}"
        else:
            y0, m0 = months[0]
            y1, m1 = months[-1]
            ym_part = f"{y0}{m0:02d}-{y1}{m1:02d}"

        stem = f"{project_part}_{variant_part}_{ym_part}"
        return f"{stem}.{ext}"

    async def get_bom_and_period(
        self, cust_branch_id: int, product_variant_id: int
    ) -> BomAndPeriodBrief:
        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")
        bom = await self._repo.get_bom_by_product_variant(sp.id)
        return BomAndPeriodBrief(
            bom_code=bom.code if bom else None,
            project_start=proj.start_date,
            project_end=proj.end_date,
        )

    async def tier0_row_context(
        self, cust_branch_id: int, product_variant_id: int
    ) -> OprTier0RowContextResponse:
        branch = await self._repo.get_branch_with_customer(cust_branch_id)
        if branch is None:
            raise HTTPException(status_code=404, detail="지사를 찾을 수 없습니다.")
        cust = branch.customer
        if cust is None:
            raise HTTPException(status_code=404, detail="고객사를 찾을 수 없습니다.")
        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")
        bom = await self._repo.get_bom_by_product_variant(sp.id)
        wps = await self._repo.list_anchor_workplaces_for_product(pd.id)
        eqs = await self._repo.list_anchor_equipments_for_product(pd.id)
        eq_rows: list[OprTier0EquipmentRow] = []
        for e in eqs:
            wp = e.workplace
            wname = ((wp.workplace_name if wp is not None else None) or "").strip()
            eq_rows.append(
                OprTier0EquipmentRow(
                    workplace_name=wname or f"사업장 #{e.opr_workplace_id}",
                    equipment_type=e.equipment_type,
                    process_name=e.process_name,
                    equipment_name=e.equipment_name,
                    equipment_no=e.equipment_no,
                )
            )
        contract_repo = SupplyContractRepository(self._db)
        contract_rows = await contract_repo.list_opr_supply_contracts(
            project_id=proj.id,
            product_variant_id=sp.id,
        )
        tier1_item_names = sorted(
            {
                (c.supplied_item_name or "").strip()
                for c in contract_rows
                if (c.supplied_item_name or "").strip()
            }
        )
        return OprTier0RowContextResponse(
            opr_customer_id=cust.id,
            customer_name=(cust.name or "").strip() or f"고객사 #{cust.id}",
            cust_branch_id=branch.id,
            branch_name=(branch.name or "").strip() or f"지사 #{branch.id}",
            project_id=proj.id,
            project_name=(proj.name or "").strip() or f"프로젝트 #{proj.id}",
            product_id=pd.id,
            product_name=pd.name,
            product_variant_id=sp.id,
            product_variant_name=sp.name,
            product_variant_code=sp.code,
            bom_code=bom.code if bom else None,
            project_start=proj.start_date,
            project_end=proj.end_date,
            workplaces=[
                OprTier0WorkplaceRow(
                    workplace_name=w.workplace_name,
                    business_reg_no=w.business_reg_no,
                    workplace_no=w.workplace_no,
                    country=w.country,
                    address=w.address,
                    rep_name=w.rep_name,
                    rep_email=w.rep_email,
                    rep_contact=w.rep_contact,
                )
                for w in wps
            ],
            equipments=eq_rows,
            tier1_contract_supplied_item_names=tier1_item_names,
        )

    async def anchor_company(self) -> OprAnchorCompanyResponse:
        org = await self._repo.get_anchor_opr_company_org()
        if org is None:
            return OprAnchorCompanyResponse()
        cn = (org.company_name or "").strip()
        return OprAnchorCompanyResponse(
            company_name=cn or None,
            business_reg_no=org.business_reg_no,
            country=org.country,
            address=org.address,
            duns_number=org.duns_number,
            tax_id=org.tax_id,
            website_url=org.website_url,
            rep_name=org.rep_name,
            rep_email=org.rep_email,
            rep_contact=org.rep_contact,
        )

    async def monthly_overview(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprMonthlyOverviewResponse:
        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")

        st = await self._repo.get_monthly_state(
            proj.id, pd.id, reporting_year, reporting_month
        )
        phase = st.outlier_review_phase if st else OprOutlierReviewPhase.NONE.value

        nodes = await self._repo.list_nodes_for_product_variant(
            proj.id, product_variant_id
        )
        invitation_ids = [n.invitation_id for n in nodes if n.invitation_id is not None]
        completed_invitation_ids: set[int] = set()
        if invitation_ids:
            inv_r = await self._db.execute(
                select(InvInvitation.id).where(
                    InvInvitation.id.in_(invitation_ids),
                    InvInvitation.status == InvitationStatus.COMPLETED.value,
                )
            )
            completed_invitation_ids = {int(v) for v in inv_r.scalars().all()}

        def _is_effectively_approved(node: SupplyChainNode) -> bool:
            if node.status == SupplyChainNodeStatus.APPROVED.value:
                return True
            return (
                node.invitation_id is not None
                and int(node.invitation_id) in completed_invitation_ids
            )

        # SRM에만 있거나 "1차 협력사 추가"만 한 노드(added·초대 미발송)는 데이터 뷰에 노출하지 않음
        visible_nodes = [
            n
            for n in nodes
            if not (
                n.status == SupplyChainNodeStatus.ADDED.value
                and n.invitation_id is None
            )
        ]
        any_not_approved = any(not _is_effectively_approved(n) for n in visible_nodes)
        # 월별 데이터 뷰 협력사 행: 프로젝트 진입 승인(approved)된 노드만 표시
        visible_nodes = [
            n
            for n in visible_nodes
            if _is_effectively_approved(n)
        ]
        visible_nodes, parent_by_id = dedupe_supply_chain_nodes_for_tree(visible_nodes)
        for n in visible_nodes:
            n.supply_chain_node_id = parent_by_id[n.id]
        visible_nodes, parent_by_id2 = (
            dedupe_supply_chain_nodes_same_parent_same_display_name(visible_nodes)
        )
        for n in visible_nodes:
            n.supply_chain_node_id = parent_by_id2[n.id]

        catalog_product_name = (pd.name or "").strip() or f"제품 #{pd.id}"

        tier0_company = await self._repo.get_anchor_opr_company_display_name()
        if not tier0_company:
            tier0_company = "우리회사"

        pcf_repo = PcfRepository(self._db)
        # 자사 배출 표시는 최종(하위 합산)이 아니라 부분산정(자사 공정) 스냅샷만 사용
        tier0_pr = await pcf_repo.latest_opr_aggregate_result_for_variant_month(
            project_id=proj.id,
            product_id=pd.id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            result_kind=PcfResultKind.PARTIAL.value,
        )
        t0_tot, t0_pkg, t0_pcf_str = _own_total_and_per_kg_from_pcf(tier0_pr)

        rows: list[OprMonthlyTierRow] = [
            OprMonthlyTierRow(
                tier=0,
                tier_label="Tier 0",
                company_name=tier0_company,
                country="South Korea",
                company_type="Operator",
                delivery_qty=None,
                product_type=catalog_product_name,
                pcf_result_kg_co2e=t0_pcf_str,
                own_total_co2e_kg=t0_tot,
                own_pcf_per_kg_co2e=t0_pkg,
                upstream_pcf_shared=None,
                status_code="warning_lower_tier" if any_not_approved else "ok",
                status_message="하위 데이터 부족" if any_not_approved else None,
                detail_key=f"opr:{proj.id}:{pd.id}:{reporting_year}:{reporting_month}:tier0",
            )
        ]
        for n, eff_tier in _monthly_overview_nodes_dfs_order_and_effective_tier(
            visible_nodes
        ):
            sup = n.supplier
            children = await pcf_repo.list_child_nodes(n.id)
            is_leaf = len(children) == 0
            sup_pr = await pcf_repo.latest_product_result_for_node_by_kind(
                project_id=proj.id,
                product_id=pd.id,
                supply_chain_node_id=n.id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                result_kind=PcfResultKind.PARTIAL.value,
            )
            # 리프(직하위 협력사 없음): 부분산정만 하는 경우가 없어 최종산정만 있으면 그 스냅샷이 자사 배출
            if sup_pr is None and is_leaf:
                sup_pr = await pcf_repo.latest_product_result_for_node_by_kind(
                    project_id=proj.id,
                    product_id=pd.id,
                    supply_chain_node_id=n.id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    result_kind=PcfResultKind.FINAL.value,
                )
            s_tot, s_pkg, s_pcf_str = _own_total_and_per_kg_from_pcf(sup_pr)
            sh = await pcf_repo.get_upstream_share(n.id, reporting_year, reporting_month)
            upstream_ok = sh is not None and sh.status == PcfShareStatus.SHARED.value
            rows.append(
                OprMonthlyTierRow(
                    tier=eff_tier,
                    tier_label=f"Tier {eff_tier}",
                    company_name=_supplier_display_name(
                        sup, supplier_id=n.supplier_id
                    ),
                    country="South Korea",
                    company_type="협력사",
                    delivery_qty=None,
                    product_type=catalog_product_name,
                    pcf_result_kg_co2e=s_pcf_str,
                    own_total_co2e_kg=s_tot,
                    own_pcf_per_kg_co2e=s_pkg,
                    upstream_pcf_shared=upstream_ok,
                    status_code="ok",
                    status_message=None,
                    detail_key=f"node:{n.id}:{reporting_year}:{reporting_month}",
                )
            )
        return OprMonthlyOverviewResponse(
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            rows=rows,
            outlier_review_phase=phase,
        )

    async def pcf_readiness(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprPcfReadinessResponse:
        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")

        tier0_ok = await self._repo.tier0_scope_has_any_activity_row(
            project_id=proj.id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        pa = await self._repo.list_process_activities(
            proj.id, pd.id, reporting_year, reporting_month
        )
        pa_ok = len(pa) > 0
        operator_ready = tier0_ok or pa_ok

        nodes = await self._repo.list_nodes_for_product_variant(
            proj.id, product_variant_id
        )
        visible_nodes = [
            n
            for n in nodes
            if not (
                n.status == SupplyChainNodeStatus.ADDED.value
                and n.invitation_id is None
            )
        ]
        # PCF 제출 현황 분모: 초대가 발행된 1차 대상은 진행 현황에 포함한다.
        # (invited/signed_up/approved 모두 분모 포함, 단 placeholder added 제외)
        visible_nodes = [
            n
            for n in visible_nodes
            if n.status
            in (
                SupplyChainNodeStatus.INVITED.value,
                SupplyChainNodeStatus.SIGNED_UP.value,
                SupplyChainNodeStatus.APPROVED.value,
            )
        ]
        visible_nodes, parent_by_id = dedupe_supply_chain_nodes_for_tree(visible_nodes)
        for n in visible_nodes:
            n.supply_chain_node_id = parent_by_id[n.id]
        visible_nodes, parent_by_id2 = (
            dedupe_supply_chain_nodes_same_parent_same_display_name(visible_nodes)
        )
        for n in visible_nodes:
            n.supply_chain_node_id = parent_by_id2[n.id]
        node_ids = [n.id for n in visible_nodes]
        sub_count, sup_total = await self._repo.count_supplier_submissions_for_nodes(
            node_ids,
            reporting_year,
            reporting_month,
            PCF_SUPPLIER_DONE_STATUSES,
        )
        all_sub = sup_total == 0 or sub_count >= sup_total

        return OprPcfReadinessResponse(
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            cust_branch_id=cust_branch_id,
            operator_data_ready=operator_ready,
            operator_tier0_rows=tier0_ok,
            operator_process_activity_rows=pa_ok,
            supplier_total=sup_total,
            supplier_submitted=sub_count,
            all_suppliers_submitted=all_sub,
        )

    async def list_process_activities(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
    ) -> OprProcessActivityListResponse:
        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")

        st = await self._repo.get_monthly_state(
            proj.id, pd.id, reporting_year, reporting_month
        )
        phase = st.outlier_review_phase if st else OprOutlierReviewPhase.NONE.value
        rows = await self._repo.list_process_activities(
            proj.id, pd.id, reporting_year, reporting_month
        )
        items = [OprProcessActivityItem.model_validate(r) for r in rows]
        readonly = team == OprTeam.PURCHASE
        return OprProcessActivityListResponse(
            project_id=proj.id,
            product_id=pd.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            team_readonly=readonly,
            outlier_review_phase=phase,
            activities=items,
        )

    async def save_process_activities(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
        body: OprProcessActivitySaveRequest,
    ) -> OprProcessActivitySaveResponse:
        if team == OprTeam.PURCHASE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="구매 관점에서는 공정 활동 데이터를 수정할 수 없습니다.",
            )

        proj = await self._repo.get_project_by_branch(cust_branch_id)
        if proj is None:
            raise HTTPException(status_code=404, detail="지사에 연결된 프로젝트가 없습니다.")
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        pd = await self._repo.get_product(sp.product_id)
        if pd is None or not await self._repo.project_has_product(proj.id, pd.id):
            raise HTTPException(status_code=404, detail="제품을 찾을 수 없습니다.")

        red = self._validation.validate_process_activity_rows(body.activities)
        if red:
            return OprProcessActivitySaveResponse(
                saved=False,
                outlier_review_phase=OprOutlierReviewPhase.NONE.value,
                red_flags=red,
                yellow_warnings=[],
                message="유효성 검증에 실패했습니다. 수정 전까지 저장되지 않습니다.",
            )

        outlier = self._outlier.evaluate(body.activities)
        yellow = outlier.yellow_warnings

        if yellow:
            if not body.confirm_outlier_ack:
                next_phase = OprOutlierReviewPhase.BEFORE_OUTLIER.value
            else:
                next_phase = OprOutlierReviewPhase.AFTER_OUTLIER.value
        else:
            next_phase = OprOutlierReviewPhase.AFTER_OUTLIER.value

        orm_rows: list[OprProcessActivity] = []
        for it in body.activities:
            row = OprProcessActivity(
                project_id=proj.id,
                product_id=pd.id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                process_name=it.process_name,
                input_material_category=it.input_material_category,
                input_material_name=it.input_material_name,
                input_material_qty=it.input_material_qty,
                input_qty_unit=it.input_qty_unit,
                material_recycling_rate=it.material_recycling_rate,
                input_energy_type=it.input_energy_type,
                energy_usage=it.energy_usage,
                energy_unit=it.energy_unit,
                transport_type=it.transport_type,
                transport_means=it.transport_means,
                product_std_weight=it.product_std_weight,
                net_weight_actual=it.net_weight_actual,
                output_good_qty=it.output_good_qty,
                loss_scrap_qty=it.loss_scrap_qty,
                output_waste=it.output_waste,
                emission_factor_id=it.emission_factor_id,
            )
            orm_rows.append(row)

        if yellow and not body.confirm_outlier_ack:
            await self._repo.replace_process_activities(
                proj.id, pd.id, reporting_year, reporting_month, orm_rows
            )
            await self._repo.upsert_monthly_state(
                OprMonthlyDataState(
                    project_id=proj.id,
                    product_id=pd.id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    outlier_review_phase=next_phase,
                )
            )
            return OprProcessActivitySaveResponse(
                saved=True,
                outlier_review_phase=next_phase,
                red_flags=[],
                yellow_warnings=yellow,
                message="이상치 경고가 있습니다. 한 번 더 저장하면 이상치 검정 후로 확정됩니다.",
            )

        await self._repo.replace_process_activities(
            proj.id, pd.id, reporting_year, reporting_month, orm_rows
        )
        await self._repo.upsert_monthly_state(
            OprMonthlyDataState(
                project_id=proj.id,
                product_id=pd.id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                outlier_review_phase=next_phase,
            )
        )
        return OprProcessActivitySaveResponse(
            saved=True,
            outlier_review_phase=next_phase,
            red_flags=[],
            yellow_warnings=yellow,
            message="저장되었습니다.",
        )

    _TIER0_EXPORT_ALLOWED_TABS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9})

    async def _list_tier0_data_view_contacts(
        self, actor_user_id: int
    ) -> list[dict[str, Any]]:
        """데이터뷰 Tier0 탭2(IAM)와 동일: 본인 + 동일 법인 구매팀(본인 제외)."""
        from aifixr.apps.iam.v1.models.bases import IamOprProfile, IamUser
        from aifixr.apps.iam.v1.models.enums import IamOprDepartment, IamUserType

        user_r = await self._db.execute(select(IamUser).where(IamUser.id == actor_user_id))
        user = user_r.scalar_one_or_none()
        if user is None or user.user_type != IamUserType.OPR.value:
            return []
        prof_r = await self._db.execute(
            select(IamOprProfile).where(IamOprProfile.user_id == actor_user_id)
        )
        self_p = prof_r.scalar_one_or_none()
        if self_p is None:
            return []

        def row_dict(p: IamOprProfile) -> dict[str, Any]:
            return {
                "employee_id": (p.employee_id or "").strip() or None,
                "department_name": (p.department_name or "").strip() or None,
                "position": (p.position or "").strip() or None,
                "name": (p.name or "").strip() or f"사용자 #{p.user_id}",
                "email": (p.email or "").strip() or None,
                "contact": (p.contact or "").strip() or None,
            }

        rows: list[dict[str, Any]] = [row_dict(self_p)]
        pur_r = await self._db.execute(
            select(IamOprProfile)
            .where(
                IamOprProfile.opr_company_org_id == self_p.opr_company_org_id,
                IamOprProfile.department == IamOprDepartment.PURCHASE.value,
                IamOprProfile.user_id != actor_user_id,
            )
            .order_by(IamOprProfile.name, IamOprProfile.id)
        )
        for p in pur_r.scalars().all():
            rows.append(row_dict(p))
        return rows

    async def build_tier0_export_xlsx_bytes(
        self,
        *,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        sheet_tab_ids: set[int],
        actor_user_id: int | None = None,
    ) -> tuple[bytes, str]:
        try:
            from io import BytesIO

            from openpyxl import Workbook
            from openpyxl.worksheet.datavalidation import DataValidation
        except ImportError as e:
            raise HTTPException(
                status_code=500,
                detail="openpyxl 패키지가 필요합니다.",
            ) from e

        bad = sheet_tab_ids - self._TIER0_EXPORT_ALLOWED_TABS
        if bad:
            raise HTTPException(
                status_code=400,
                detail=f"허용되지 않은 시트 ID: {sorted(bad)}",
            )
        if not sheet_tab_ids:
            raise HTTPException(
                status_code=400,
                detail="다운로드할 시트를 1개 이상 선택하세요.",
            )
        if 2 in sheet_tab_ids and actor_user_id is None:
            raise HTTPException(
                status_code=400,
                detail="담당자 정보 시트(2)를 포함하려면 X-Actor-User-Id 헤더가 필요합니다.",
            )

        ctx = await self.tier0_row_context(cust_branch_id, product_variant_id)
        project_id = ctx.project_id
        product_id = ctx.product_id
        variant_label = (ctx.product_variant_name or "").strip() or f"변형#{product_variant_id}"

        wb = Workbook()
        energy_type_options = [
            "전기",
            "스팀",
            "천연가스",
            "경유",
            "등유",
            "무연탄",
            "벙커C유",
            "석탄",
            "액화석유가스(LPG)",
            "중유",
            "휘발유",
            "공업용수",
            "상수",
        ]
        material_qty_unit_options = ["kg", "g", "ton", "EA", "m2", "m3", "L"]
        material_ef_unit_options = ["kgCO2eq/kg", "kgCO2eq/ton", "kgCO2eq/ea", "kgCO2eq/L", "kgCO2eq/Nm3"]
        input_material_default_options = [
            "전구체",
            "수산화리튬",
            "NCA 양극 활물질",
            "동박(Copper Foil)",
            "알루미늄 케이스",
            "포장용 필름",
            "음극재",
        ]
        mineral_type_default_options = ["리튬", "니켈", "코발트", "망간", "흑연", "알루미늄", "구리"]
        mineral_qty_unit_options = ["kg", "g", "ton"]
        mineral_ef_unit_options = ["kgCO2eq/kg", "kgCO2eq/ton"]
        process_name_default_options = ["소재가공", "믹싱(Mixing)", "극판(Electrode)", "조립(Assembly)", "최종검사"]
        energy_unit_options = ["kg", "kWh", "MJ"]
        energy_ef_unit_options = ["kgCO2eq/kg", "kgCO2eq/kWh", "kgCO2eq/MJ"]
        transport_mode_options = ["육운", "해운", "항공", "철도"]
        transport_fuel_type_options = ["경유", "휘발유", "중유", "LNG", "LPG", "전기", "수소"]
        transport_fuel_qty_unit_options = ["kg", "ton"]
        transport_qty_unit_options = ["kg", "ton", "ton.km", "kg.km", "EA"]
        transport_ef_unit_options = ["kgCO2eq/ton.km", "kgCO2eq/kg.km", "kgCO2eq/ton", "kgCO2eq/kg"]
        production_qty_unit_options = ["EA", "kg", "g", "ton"]
        waste_qty_unit_options = ["kg", "g", "ton"]
        waste_ef_unit_options = ["kgCO2eq/kg", "kgCO2eq/ton", "kgCO2eq/g"]

        def _add_dropdown(ws: Any, col: str, options: list[str], max_row: int = 5000) -> None:
            if not options:
                return
            quoted = ",".join(x.replace('"', '""') for x in options)
            dv = DataValidation(type="list", formula1=f'"{quoted}"', allow_blank=True)
            dv.errorTitle = "입력값 오류"
            dv.error = "목록의 허용값만 입력할 수 있습니다."
            dv.promptTitle = "선택 입력"
            dv.prompt = "드롭다운에서 값을 선택하세요."
            ws.add_data_validation(dv)
            dv.add(f"{col}2:{col}{max_row}")

        first_sheet = True
        # 기업기본정보(8)를 첫 시트로, 운송(9)은 마지막
        sheet_order_ids = (8, 1, 2, 3, 4, 7, 5, 6, 9)

        for tab_id in sheet_order_ids:
            if tab_id not in sheet_tab_ids:
                continue
            title_ko = TIER0_EXPORT_TAB_TITLES_KO[tab_id]
            ws = wb.active if first_sheet else wb.create_sheet()
            first_sheet = False
            ws.title = tier0_safe_excel_sheet_title(title_ko)

            if tab_id == 1:
                ws.append(
                    [
                        "사업장명",
                        "사업자등록번호",
                        "종사업장번호",
                        "국가 소재지",
                        "상세주소",
                        "대표자명",
                        "대표 이메일",
                        "대표 연락처",
                    ]
                )
                for w in ctx.workplaces:
                    ws.append(
                        [
                            w.workplace_name or "",
                            w.business_reg_no or "",
                            w.workplace_no or "",
                            w.country or "",
                            w.address or "",
                            w.rep_name or "",
                            w.rep_email or "",
                            w.rep_contact or "",
                        ]
                    )
            elif tab_id == 2:
                ws.append(
                    [
                        "사번",
                        "부서명",
                        "직급 및 직책",
                        "이름",
                        "이메일",
                        "연락처",
                    ]
                )
                assert actor_user_id is not None
                for r in await self._list_tier0_data_view_contacts(actor_user_id):
                    ws.append(
                        [
                            r["employee_id"] or "",
                            r["department_name"] or "",
                            r["position"] or "",
                            r["name"] or "",
                            r["email"] or "",
                            r["contact"] or "",
                        ]
                    )
            elif tab_id == 3:
                ws.append(
                    [
                        "사업장명",
                        "설비유형",
                        "공정명",
                        "설비명",
                        "설비 고유 번호",
                    ]
                )
                for e in ctx.equipments:
                    ws.append(
                        [
                            e.workplace_name or "",
                            e.equipment_type or "",
                            e.process_name or "",
                            e.equipment_name or "",
                            e.equipment_no or "",
                        ]
                    )
            elif tab_id == 8:
                ws.append(["항목", "값"])
                anchor = await self.anchor_company()
                for label, val in (
                    ("본법인_회사명", anchor.company_name or ""),
                    ("본법인_사업자등록번호", anchor.business_reg_no or ""),
                    ("본법인_국가", anchor.country or ""),
                    ("본법인_주소", anchor.address or ""),
                    ("본법인_DUNS", anchor.duns_number or ""),
                    ("본법인_세금ID", anchor.tax_id or ""),
                    ("본법인_홈페이지", anchor.website_url or ""),
                    ("본법인_대표자명", anchor.rep_name or ""),
                    ("본법인_대표이메일", anchor.rep_email or ""),
                    ("본법인_대표연락처", anchor.rep_contact or ""),
                    ("고객사_ID", str(ctx.opr_customer_id)),
                    ("고객사명", ctx.customer_name or ""),
                    ("지사_ID", str(ctx.cust_branch_id)),
                    ("지사명", ctx.branch_name or ""),
                    ("프로젝트_ID", str(ctx.project_id)),
                    ("제품_ID", str(ctx.product_id)),
                    ("제품명", ctx.product_name or ""),
                    ("세부제품_ID", str(ctx.product_variant_id)),
                    ("세부제품명", ctx.product_variant_name or ""),
                    ("세부제품코드", ctx.product_variant_code or ""),
                    ("BOM코드", ctx.bom_code or ""),
                    ("프로젝트시작", str(ctx.project_start)),
                    ("프로젝트종료", str(ctx.project_end)),
                    ("데이터_조회연도", str(reporting_year)),
                    ("데이터_조회월", str(reporting_month)),
                ):
                    ws.append([label, val])
            elif tab_id == 4:
                ws.append(
                    [
                        "사업장명",
                        "부서명",
                        "직급",
                        "직책",
                        "이름",
                        "이메일",
                        "연락처",
                    ]
                )
                wrows = await self._repo.list_opr_workplace_contacts_for_tier0_export(
                    project_id=project_id,
                    product_id=product_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                for r in wrows:
                    wp = r.workplace
                    wname = (wp.workplace_name or "").strip() if wp is not None else ""
                    ws.append(
                        [
                            wname,
                            r.department_name or "",
                            r.position or "",
                            r.job_title or "",
                            r.name or "",
                            r.email or "",
                            r.contact or "",
                        ]
                    )
                workplace_name_options = list(
                    dict.fromkeys(
                        [
                            (w.workplace_name or "").strip()
                            for w in ctx.workplaces
                            if (w.workplace_name or "").strip()
                        ]
                    )
                )
                _add_dropdown(ws, "A", workplace_name_options)
            elif tab_id == 5:
                ws.append(
                    [
                        "세부제품명",
                        "공정명",
                        "투입 자재명",
                        "투입량",
                        "투입량 단위",
                        "자재 배출계수",
                        "자재 배출계수 단위",
                        "투입 광물 종류",
                        "투입 광물량",
                        "투입 광물량 단위",
                        "광물 원산지",
                        "광물 배출계수",
                        "광물 배출계수 단위",
                    ]
                )
                min_rows = await self._repo.list_opr_input_minerals_for_tier0_export(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                min_by_process: dict[str, OprInputMineral] = {}
                for mr in min_rows:
                    pname = (mr.process_name or "").strip()
                    if pname not in min_by_process:
                        min_by_process[pname] = mr
                mrows = await self._repo.list_opr_material_infos_for_tier0_export(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                for r in mrows:
                    mr = min_by_process.get((r.process_name or "").strip())
                    ws.append(
                        [
                            variant_label,
                            r.process_name or "",
                            r.input_material_name or "",
                            r.input_amount or "",
                            r.input_amount_unit or "",
                            r.material_emission_factor or "",
                            r.material_emission_factor_unit or "",
                            mr.input_mineral_type if mr else "",
                            mr.input_mineral_amount if mr else "",
                            mr.input_mineral_amount_unit if mr else "",
                            mr.mineral_origin_country if mr else "",
                            mr.mineral_emission_factor if mr else "",
                            mr.mineral_emission_factor_unit if mr else "",
                        ]
                    )
                process_name_options = list(
                    dict.fromkeys(
                        [*process_name_default_options, *[(r.process_name or "").strip() for r in mrows]]
                    )
                )
                input_material_name_options = list(
                    dict.fromkeys(
                        [
                            *input_material_default_options,
                            *[
                                (r.input_material_name or "").strip()
                                for r in mrows
                                if (r.input_material_name or "").strip()
                            ],
                        ]
                    )
                )
                mineral_type_options = list(
                    dict.fromkeys(
                        [
                            *mineral_type_default_options,
                            *[
                                (mr.input_mineral_type or "").strip()
                                for mr in min_rows
                                if (mr.input_mineral_type or "").strip()
                            ],
                        ]
                    )
                )
                _add_dropdown(ws, "B", [x for x in process_name_options if x])
                _add_dropdown(ws, "C", input_material_name_options)
                _add_dropdown(ws, "H", [x for x in mineral_type_options if x])
                _add_dropdown(ws, "A", [variant_label] if variant_label else [])
                _add_dropdown(ws, "E", material_qty_unit_options)
                _add_dropdown(ws, "G", material_ef_unit_options)
                _add_dropdown(ws, "J", mineral_qty_unit_options)
                _add_dropdown(ws, "M", mineral_ef_unit_options)
            elif tab_id == 6:
                ws.append(
                    [
                        "세부제품명",
                        "공정명",
                        "에너지 유형",
                        "에너지 사용량",
                        "에너지 단위",
                        "에너지 배출계수",
                        "에너지 배출계수 단위",
                    ]
                )
                erows = await self._repo.list_opr_energy_infos_for_tier0_export(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                for r in erows:
                    ws.append(
                        [
                            variant_label,
                            r.process_name or "",
                            r.energy_type or "",
                            r.energy_usage or "",
                            r.energy_unit or "",
                            r.energy_emission_factor or "",
                            r.energy_emission_factor_unit or "",
                        ]
                    )
                energy_process_name_options = list(
                    dict.fromkeys(
                        [*process_name_default_options, *[(r.process_name or "").strip() for r in erows]]
                    )
                )
                _add_dropdown(ws, "A", [variant_label] if variant_label else [])
                _add_dropdown(ws, "B", [x for x in energy_process_name_options if x])
                _add_dropdown(ws, "C", energy_type_options)
                _add_dropdown(ws, "E", energy_unit_options)
                _add_dropdown(ws, "G", energy_ef_unit_options)
            elif tab_id == 7:
                ws.append(list(HEADERS_PRODUCTION))
                prows = await self._repo.list_opr_production_infos_for_tier0_export(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                for r in prows:
                    wp = r.workplace
                    site = (wp.workplace_name or "").strip() if wp is not None else ""
                    ws.append(
                        [
                            variant_label,
                            site,
                            r.production_qty or "",
                            r.production_qty_unit or "",
                            r.product_unit_capacity_kg or "",
                            r.defective_qty or "",
                            r.waste_qty or "",
                            r.waste_qty_unit or "",
                            r.waste_emission_factor or "",
                            r.waste_emission_factor_unit or "",
                        ]
                    )
                production_site_options = list(
                    dict.fromkeys(
                        [
                            (w.workplace_name or "").strip()
                            for w in ctx.workplaces
                            if (w.workplace_name or "").strip()
                        ]
                    )
                )
                _add_dropdown(ws, "A", [variant_label] if variant_label else [])
                _add_dropdown(ws, "B", production_site_options)
                _add_dropdown(ws, "D", production_qty_unit_options)
                _add_dropdown(ws, "H", waste_qty_unit_options)
                _add_dropdown(ws, "J", waste_ef_unit_options)
            elif tab_id == 9:
                ws.append(list(HEADERS_TRANSPORT))
                trows = await self._repo.list_opr_transport_infos_for_tier0_export(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
                for r in trows:
                    ws.append(
                        [
                            variant_label,
                            r.origin_country or "",
                            r.origin_address_detail or "",
                            r.destination_country or "",
                            r.destination_address_detail or "",
                            r.transport_mode or "",
                            r.transport_fuel_type or "",
                            r.transport_fuel_qty or "",
                            r.transport_fuel_qty_unit or "",
                            r.transport_qty or "",
                            r.transport_qty_unit or "",
                            r.transport_emission_factor or "",
                            r.transport_emission_factor_unit or "",
                        ]
                    )
                transport_country_options = list(
                    dict.fromkeys(
                        [
                            *[(r.origin_country or "").strip() for r in trows],
                            *[(r.destination_country or "").strip() for r in trows],
                        ]
                    )
                )
                _add_dropdown(ws, "A", [variant_label] if variant_label else [])
                _add_dropdown(ws, "B", [x for x in transport_country_options if x])
                _add_dropdown(ws, "D", [x for x in transport_country_options if x])
                _add_dropdown(ws, "F", transport_mode_options)
                _add_dropdown(ws, "G", transport_fuel_type_options)
                _add_dropdown(ws, "I", transport_fuel_qty_unit_options)
                _add_dropdown(ws, "K", transport_qty_unit_options)
                _add_dropdown(ws, "M", transport_ef_unit_options)

        bio = BytesIO()
        wb.save(bio)
        project_part = self._safe_export_filename_part(ctx.project_name)
        vlabel = (
            (ctx.product_variant_code or ctx.product_variant_name or "").strip()
            or f"pv{product_variant_id}"
        )
        variant_part = self._safe_export_filename_part(vlabel)
        ym = f"{reporting_year}{reporting_month:02d}"
        fname = f"{project_part}_{variant_part}_{ym}.xlsx"
        return bio.getvalue(), fname

    def preview_tier0_factory_import_xlsx(self, file_bytes: bytes) -> OprTier0ImportPreviewResponse:
        try:
            return parse_tier0_import_xlsx_bytes(file_bytes)
        except RuntimeError as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            ) from e
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"엑셀을 읽을 수 없습니다: {e}",
            ) from e

    async def get_tier0_factory_data(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprTier0FactoryDataResponse:
        ctx = await self.tier0_row_context(cust_branch_id, product_variant_id)
        project_id = ctx.project_id
        product_id = ctx.product_id
        variant_label = (ctx.product_variant_name or "").strip() or f"변형#{product_variant_id}"

        wrows = await self._repo.list_opr_workplace_contacts_for_tier0_export(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        contacts: list[OprTier0WorkplaceContactRowDto] = []
        for r in wrows:
            wp = r.workplace
            sn = (wp.workplace_name or "").strip() if wp is not None else ""
            contacts.append(
                OprTier0WorkplaceContactRowDto(
                    site_name=sn,
                    department=r.department_name or "",
                    position=r.position or "",
                    job_title=r.job_title or "",
                    name=r.name or "",
                    email=r.email or "",
                    phone=r.contact or "",
                )
            )

        mrows = await self._repo.list_opr_material_infos_for_tier0_export(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        materials: list[OprTier0MaterialRowDto] = []
        mineral_rows = await self._repo.list_opr_input_minerals_for_tier0_export(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        mineral_by_process: dict[str, OprInputMineral] = {}
        for mr in mineral_rows:
            pname = (mr.process_name or "").strip()
            if pname not in mineral_by_process:
                mineral_by_process[pname] = mr
        for r in mrows:
            match = mineral_by_process.get((r.process_name or "").strip())
            materials.append(
                OprTier0MaterialRowDto(
                    detail_product_name=variant_label,
                    process_name=r.process_name or "",
                    input_material_name=r.input_material_name or "",
                    input_amount=r.input_amount or "",
                    input_amount_unit=r.input_amount_unit or "",
                    material_emission_factor=r.material_emission_factor or "",
                    material_emission_factor_unit=r.material_emission_factor_unit or "",
                    mineral_type=(match.input_mineral_type or "") if match else "",
                    mineral_amount=(match.input_mineral_amount or "") if match else "",
                    mineral_amount_unit=(match.input_mineral_amount_unit or "") if match else "",
                    mineral_origin=(match.mineral_origin_country or "") if match else "",
                    mineral_emission_factor=(match.mineral_emission_factor or "") if match else "",
                    mineral_emission_factor_unit=(match.mineral_emission_factor_unit or "") if match else "",
                )
            )

        erows = await self._repo.list_opr_energy_infos_for_tier0_export(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        energy: list[OprTier0EnergyRowDto] = []
        for r in erows:
            energy.append(
                OprTier0EnergyRowDto(
                    detail_product_name=variant_label,
                    process_name=r.process_name or "",
                    energy_type=r.energy_type or "",
                    energy_usage=r.energy_usage or "",
                    energy_unit=r.energy_unit or "",
                    energy_emission_factor=r.energy_emission_factor or "",
                    energy_emission_factor_unit=r.energy_emission_factor_unit or "",
                )
            )

        prows = await self._repo.list_opr_production_infos_for_tier0_export(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        production: list[OprTier0ProductionRowDto] = []
        for r in prows:
            wp = r.workplace
            site = (wp.workplace_name or "").strip() if wp is not None else ""
            production.append(
                OprTier0ProductionRowDto(
                    detail_product_name=variant_label,
                    site_name=site,
                    production_qty=r.production_qty or "",
                    production_qty_unit=(r.production_qty_unit or "").strip() or "EA",
                    product_unit_capacity_kg=r.product_unit_capacity_kg or "",
                    defective_qty=r.defective_qty or "",
                    waste_qty=r.waste_qty or "",
                    waste_qty_unit=r.waste_qty_unit or "",
                    waste_emission_factor=r.waste_emission_factor or "",
                    waste_emission_factor_unit=r.waste_emission_factor_unit or "",
                )
            )

        trows = await self._repo.list_opr_transport_infos_for_tier0_export(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        transport: list[OprTier0TransportRowDto] = []
        for r in trows:
            transport.append(
                OprTier0TransportRowDto(
                    detail_product_name=variant_label,
                    origin_country=r.origin_country or "",
                    origin_address_detail=r.origin_address_detail or "",
                    destination_country=r.destination_country or "",
                    destination_address_detail=r.destination_address_detail or "",
                    transport_mode=r.transport_mode or "",
                    transport_fuel_type=r.transport_fuel_type or "",
                    transport_fuel_qty=r.transport_fuel_qty or "",
                    transport_fuel_qty_unit=r.transport_fuel_qty_unit or "",
                    transport_qty=r.transport_qty or "",
                    transport_qty_unit=r.transport_qty_unit or "",
                    transport_emission_factor=r.transport_emission_factor or "",
                    transport_emission_factor_unit=r.transport_emission_factor_unit or "",
                )
            )

        return OprTier0FactoryDataResponse(
            warnings=[],
            workplace_contacts=contacts,
            materials=materials,
            energy_rows=energy,
            production_rows=production,
            transport_rows=transport,
        )

    async def save_tier0_factory_data(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
        body: OprTier0FactoryDataSaveRequest,
    ) -> OprTier0FactoryDataSaveResponse:
        if team != OprTeam.ESG:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ESG(PCF) 팀만 Tier0 공장 입력 데이터를 저장할 수 있습니다.",
            )

        ctx = await self.tier0_row_context(cust_branch_id, product_variant_id)
        project_id = ctx.project_id
        product_id = ctx.product_id

        wps = await self._repo.list_anchor_workplaces_for_product(product_id)
        by_name: dict[str, int] = {}
        for w in wps:
            k = (w.workplace_name or "").strip()
            if k and k not in by_name:
                by_name[k] = w.id

        warnings: list[str] = []

        await self._repo.delete_opr_workplace_contacts_tier0_scope(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.delete_opr_material_infos_tier0_scope(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.delete_opr_input_minerals_tier0_scope(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.delete_opr_energy_infos_tier0_scope(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.delete_opr_production_infos_tier0_scope(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.delete_opr_transport_infos_tier0_scope(
            project_id=project_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )

        for d in body.workplace_contacts:
            site = (d.site_name or "").strip()
            if not site:
                warnings.append("사업장명이 비어 있는 사업장 담당자 행은 저장하지 않았습니다.")
                continue
            wid = by_name.get(site)
            if wid is None:
                warnings.append(
                    f"사업장 담당자: 사업장명 '{site}'이(가) 등록 사업장과 일치하지 않아 건너뜁니다."
                )
                continue
            nm = (d.name or "").strip() or "(미입력)"
            self._db.add(
                OprWorkplaceContact(
                    project_id=project_id,
                    product_id=product_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    opr_workplace_id=wid,
                    department_name=(d.department or "").strip() or None,
                    position=(d.position or "").strip() or None,
                    job_title=(d.job_title or "").strip() or None,
                    name=nm,
                    email=(d.email or "").strip() or None,
                    contact=(d.phone or "").strip() or None,
                )
            )

        for d in body.materials:
            if not any(
                (
                    (d.process_name or "").strip(),
                    (d.input_material_name or "").strip(),
                    (d.input_amount or "").strip(),
                )
            ):
                continue
            material_ef = (d.material_emission_factor or "").strip()
            material_ef_unit = (d.material_emission_factor_unit or "").strip() or (
                _infer_emission_factor_unit_by_amount_unit(d.input_amount_unit) if material_ef else None
            )
            self._db.add(
                OprMaterialInfo(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    process_name=(d.process_name or "").strip() or None,
                    input_material_name=(d.input_material_name or "").strip() or None,
                    input_amount=(d.input_amount or "").strip() or None,
                    input_amount_unit=(d.input_amount_unit or "").strip() or None,
                    material_emission_factor=material_ef or None,
                    material_emission_factor_unit=material_ef_unit,
                )
            )
            if any(
                (
                    (d.mineral_type or "").strip(),
                    (d.mineral_amount or "").strip(),
                    (d.mineral_origin or "").strip(),
                    (d.mineral_emission_factor or "").strip(),
                )
            ):
                mineral_ef = (d.mineral_emission_factor or "").strip()
                mineral_ef_unit = (d.mineral_emission_factor_unit or "").strip() or (
                    _infer_emission_factor_unit_by_amount_unit(d.mineral_amount_unit)
                    if mineral_ef
                    else None
                )
                self._db.add(
                    OprInputMineral(
                        project_id=project_id,
                        product_variant_id=product_variant_id,
                        reporting_year=reporting_year,
                        reporting_month=reporting_month,
                        process_name=(d.process_name or "").strip() or None,
                        input_mineral_type=(d.mineral_type or "").strip() or None,
                        input_mineral_amount=(d.mineral_amount or "").strip() or None,
                        input_mineral_amount_unit=(d.mineral_amount_unit or "").strip() or None,
                        mineral_origin_country=(d.mineral_origin or "").strip() or None,
                        mineral_emission_factor=mineral_ef or None,
                        mineral_emission_factor_unit=mineral_ef_unit,
                    )
                )

        for d in body.energy_rows:
            if not any(
                (
                    (d.process_name or "").strip(),
                    (d.energy_type or "").strip(),
                    (d.energy_usage or "").strip(),
                )
            ):
                continue
            self._db.add(
                OprEnergyInfo(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    process_name=(d.process_name or "").strip() or None,
                    energy_type=(d.energy_type or "").strip() or None,
                    energy_usage=(d.energy_usage or "").strip() or None,
                    energy_unit=(d.energy_unit or "").strip() or None,
                    energy_emission_factor=(d.energy_emission_factor or "").strip() or None,
                    energy_emission_factor_unit=(d.energy_emission_factor_unit or "").strip()
                    or None,
                )
            )

        for d in body.production_rows:
            cap_raw = (
                (d.product_unit_capacity_kg or "").strip()
                or (getattr(d, "productUnitCapacityKg", None) or "").strip()
            )
            if not any(
                (
                    (d.site_name or "").strip(),
                    (d.production_qty or "").strip(),
                    cap_raw,
                    (d.defective_qty or "").strip(),
                    (d.waste_qty or "").strip(),
                )
            ):
                continue
            site = (d.site_name or "").strip()
            wid: int | None
            if site:
                wid = by_name.get(site)
                if wid is None:
                    warnings.append(
                        f"생산 정보: 사업장명 '{site}'이(가) 등록 사업장과 일치하지 않아 사업장 연결 없이 저장합니다."
                    )
                    wid = None
            else:
                wid = None
            waste_ef = (d.waste_emission_factor or "").strip()
            waste_ef_unit = (d.waste_emission_factor_unit or "").strip() or (
                _infer_emission_factor_unit_by_amount_unit(d.waste_qty_unit) if waste_ef else None
            )
            self._db.add(
                OprProductionInfo(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    opr_workplace_id=wid,
                    production_qty=(d.production_qty or "").strip() or None,
                    production_qty_unit=(d.production_qty_unit or "").strip() or "EA",
                    product_unit_capacity_kg=cap_raw or None,
                    defective_qty=(d.defective_qty or "").strip() or None,
                    waste_qty=(d.waste_qty or "").strip() or None,
                    waste_qty_unit=(d.waste_qty_unit or "").strip() or None,
                    waste_emission_factor=waste_ef or None,
                    waste_emission_factor_unit=waste_ef_unit,
                )
            )

        for d in body.transport_rows:
            if not any(
                (
                    (d.origin_country or "").strip(),
                    (d.destination_country or "").strip(),
                    (d.transport_mode or "").strip(),
                    (d.transport_fuel_type or "").strip(),
                    (d.transport_fuel_qty or "").strip(),
                    (d.transport_qty or "").strip(),
                )
            ):
                continue
            transport_ef = (d.transport_emission_factor or "").strip()
            transport_ef_unit = (d.transport_emission_factor_unit or "").strip() or (
                _infer_emission_factor_unit_by_amount_unit(d.transport_qty_unit)
                if transport_ef
                else None
            )
            now_ts = datetime.now(timezone.utc)
            self._db.add(
                OprTransportInfo(
                    project_id=project_id,
                    product_variant_id=product_variant_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                    origin_country=(d.origin_country or "").strip() or None,
                    origin_address_detail=(d.origin_address_detail or "").strip() or None,
                    destination_country=(d.destination_country or "").strip() or None,
                    destination_address_detail=(d.destination_address_detail or "").strip() or None,
                    transport_mode=(d.transport_mode or "").strip() or None,
                    transport_fuel_type=(d.transport_fuel_type or "").strip() or None,
                    transport_fuel_qty=(d.transport_fuel_qty or "").strip() or None,
                    transport_fuel_qty_unit=(d.transport_fuel_qty_unit or "").strip() or None,
                    transport_qty=(d.transport_qty or "").strip() or None,
                    transport_qty_unit=(d.transport_qty_unit or "").strip() or None,
                    transport_emission_factor=transport_ef or None,
                    transport_emission_factor_unit=transport_ef_unit,
                    created_at=now_ts,
                    updated_at=now_ts,
                )
            )

        await self._db.flush()
        return OprTier0FactoryDataSaveResponse(
            saved=True,
            message="저장되었습니다.",
            warnings=warnings,
        )
