"""
협력사(SUP) 데이터 관리 규칙 서비스.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.repositories import SupDataMgmtRepository
from aifixr.apps.data_mgmt.v1.models.bases import (
    SupCompanyOrg,
    SupDeliveredProduct,
    SupEnergyInfo,
    SupMaterialInfo,
    SupMonthlyDataState,
    SupTransportInfo,
)
from aifixr.apps.data_mgmt.v1.models.enums import (
    DataOwnerType,
    OprOutlierReviewPhase,
    resolve_sup_transport_mode_from_payload,
)
from aifixr.apps.data_mgmt.v1.models.transfers.sup_data_mgmt import (
    SupDetailResponse,
    SupEditablePayload,
    SupProjectCardItem,
    SupProjectContextResponse,
    SupReadonlyTabsPayload,
    SupRequestLowerTierBody,
    SupRequestLowerTierResponse,
    SupSaveDeliveredAndActivitiesRequest,
    SupSaveResponse,
    SupSupplyChainTreeNode,
    SupSupplyChainTreeRequest,
    SupUpstreamVisibleResponse,
)
from aifixr.apps.data_mgmt.v1.spokes.services.sup_data_mgmt_outlier_stub_service import (
    SupDataMgmtOutlierStubService,
)
from aifixr.apps.data_mgmt.v1.spokes.services.sup_data_mgmt_validation_service import (
    SupDataMgmtValidationService,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_tier0_excel_layout import (
    SUP_HEADERS_PRODUCTION,
    SUP_HEADERS_MATERIAL,
    SUP_HEADERS_ENERGY,
    SUP_HEADERS_TRANSPORT,
    HEADERS_WORKPLACE_CONTACT,
    TIER0_EXPORT_TAB_TITLES_KO,
    tier0_safe_excel_sheet_title,
)
from aifixr.apps.pcf.v1.hub.repositories.pcf_repository import PcfRepository
from aifixr.apps.pcf.v1.models.enums import PcfRunStatus
from aifixr.apps.iam.v1.models.bases import IamSupplierProfile, IamSupplierSignupRequest
from aifixr.apps.supply_chain.v1.models.bases import (
    Organization,
    ProductVariant,
    Supplier,
    SupOrganizationWorkplace,
    SupplyChainNode,
)
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.supply_chain.v1.spokes.services.organization_profile_service import (
    get_profile_for_organization,
    global_fields_for_api,
)


class SupDataMgmtService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = SupDataMgmtRepository(db)
        self._validation = SupDataMgmtValidationService()
        self._outlier = SupDataMgmtOutlierStubService()

    async def list_project_cards(self, supplier_id: int) -> list[SupProjectCardItem]:
        nodes = await self._repo.list_nodes_for_supplier(supplier_id)
        seen: set[tuple[int, int]] = set()
        out: list[SupProjectCardItem] = []
        for n in nodes:
            sp = n.product_variant
            if sp is None:
                continue
            pd = sp.product
            pj = n.project
            if pj is None:
                continue
            key = (pj.id, pd.id)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                SupProjectCardItem(
                    project_id=pj.id,
                    product_id=pd.id,
                    project_name=pj.name,
                    product_name=pd.name,
                    contract_no=pj.code,
                    requesting_company_name=None,
                    status="in_progress",
                )
            )
        return out

    async def get_project_context(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
    ) -> SupProjectContextResponse:
        pj = await self._repo.get_project(project_id)
        pd = await self._repo.get_product(product_id)
        if (
            pj is None
            or pd is None
            or not await self._repo.project_has_product(project_id, product_id)
        ):
            raise HTTPException(status_code=404, detail="프로젝트/제품을 찾을 수 없습니다.")
        subs = await self._repo.list_product_variants_for_project_product(
            project_id, product_id
        )
        if not subs:
            raise HTTPException(status_code=404, detail="제품 변형이 없습니다.")
        me_node = None
        for sp in subs:
            me_node = await self._repo.find_node_for_supplier_on_product_variant(
                project_id, sp.id, supplier_id
            )
            if me_node is not None:
                break
        if me_node is None:
            raise HTTPException(
                status_code=404,
                detail="해당 프로젝트·제품에 대한 공급망 노드가 없습니다.",
            )
        return SupProjectContextResponse(
            project_id=pj.id,
            product_id=pd.id,
            supplier_id=supplier_id,
            tier=me_node.tier,
            project_name=pj.name,
            product_name=pd.name,
        )

    async def build_supply_chain_tree(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        body: SupSupplyChainTreeRequest,
    ) -> SupSupplyChainTreeNode:
        pj = await self._repo.get_project(project_id)
        pd = await self._repo.get_product(product_id)
        if (
            pj is None
            or pd is None
            or not await self._repo.project_has_product(project_id, product_id)
        ):
            raise HTTPException(status_code=404, detail="프로젝트/제품을 찾을 수 없습니다.")
        subs = await self._repo.list_product_variants_for_project_product(
            project_id, product_id
        )
        if not subs:
            raise HTTPException(status_code=404, detail="제품 변형이 없습니다.")
        sp = None
        if body.product_variant_id is not None:
            for s in subs:
                if s.id == body.product_variant_id:
                    sp = s
                    break
            if sp is None:
                raise HTTPException(status_code=404, detail="제품 변형이 제품에 속하지 않습니다.")
        else:
            sp = subs[0]
        me = await self._repo.find_node_for_supplier_on_product_variant(
            project_id, sp.id, supplier_id
        )
        if me is None:
            raise HTTPException(status_code=404, detail="공급망에서 협력사 노드를 찾을 수 없습니다.")

        # 데이터 관리: 항상 **본인 공급망 노드를 루트**로, 그 **하위**만 표시한다.
        # 상위(초대한 1차 등)는 트리에 넣지 않는다.
        return await self._build_subtree(
            me,
            supplier_id,
            project_id=project_id,
            product_id=product_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
        )

    async def _tree_node_pcf_fields(
        self,
        node: SupplyChainNode,
        *,
        project_id: int,
        product_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> tuple[str, float | None]:
        """
        트리 표시용 pcf_status + 산정값.
        not_written: 해당 월 제출 행 없음
        pending_calc: 제출/초안은 있으나 PCF 결과 미완료(READY/FINALIZED 아님)
        complete: PCF 산정 완료
        verifying: 공급망 노드 미승인(가입·승인 전)
        """
        if node.status != SupplyChainNodeStatus.APPROVED.value:
            return "verifying", None
        sub = await self._repo.get_submission_for_node(
            node.id, reporting_year, reporting_month
        )
        if sub is None:
            return "not_written", None
        pcf = await PcfRepository(self._db).latest_product_result_for_node(
            project_id=project_id,
            product_id=product_id,
            supply_chain_node_id=node.id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        if pcf is not None and pcf.run_status in (
            PcfRunStatus.READY.value,
            PcfRunStatus.FINALIZED.value,
        ):
            kg: float | None = None
            if pcf.total_co2e_kg is not None:
                kg = float(pcf.total_co2e_kg)
            return "complete", kg
        return "pending_calc", None

    async def _build_subtree(
        self,
        node: SupplyChainNode,
        login_supplier_id: int,
        *,
        project_id: int,
        product_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupSupplyChainTreeNode:
        children_db = await self._repo.list_child_nodes(node.id)
        children: list[SupSupplyChainTreeNode] = []
        for ch in children_db:
            children.append(
                await self._build_subtree(
                    ch,
                    login_supplier_id,
                    project_id=project_id,
                    product_id=product_id,
                    reporting_year=reporting_year,
                    reporting_month=reporting_month,
                )
            )
        sup = node.supplier
        data_status = (
            "complete"
            if node.status == SupplyChainNodeStatus.APPROVED.value
            else "reviewing"
        )
        pcf_status, pcf_kg = await self._tree_node_pcf_fields(
            node,
            project_id=project_id,
            product_id=product_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        upstream_ready_status = "not_applicable"
        if node.supplier_id != login_supplier_id:
            from aifixr.apps.pcf.v1.hub.repositories.pcf_repository import PcfRepository
            from aifixr.apps.pcf.v1.models.enums import PcfShareStatus

            share = await PcfRepository(self._db).get_upstream_share(
                node.id, reporting_year, reporting_month
            )
            if share is not None and share.status == PcfShareStatus.SHARED.value:
                upstream_ready_status = "shared"
            else:
                upstream_ready_status = "pending"
        return SupSupplyChainTreeNode(
            node_id=node.id,
            supplier_id=node.supplier_id,
            supplier_name=sup.name if sup else "",
            country="South Korea",
            company_type=None,
            delivery_qty=None,
            data_status=data_status,
            last_updated=None,
            dqr=None,
            pcf_status=pcf_status,
            pcf_total_co2e_kg=pcf_kg,
            upstream_ready=upstream_ready_status,
            children=children,
            is_me=node.supplier_id == login_supplier_id,
        )

    async def request_lower_tier(self, _body: SupRequestLowerTierBody) -> SupRequestLowerTierResponse:
        return SupRequestLowerTierResponse()

    async def get_detail(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int | None = None,
    ) -> SupDetailResponse:
        orgs = await self._repo.list_company_org_scope(
            project_id, product_id, supplier_id
        )
        first = orgs[0] if orgs else None
        readonly = SupReadonlyTabsPayload(
            company_name=first.company_name if first else None,
            business_reg_no=first.business_reg_no if first else None,
            country=first.country if first else None,
        )
        delivered_row: dict[str, Any] | None = None
        material_rows: list[dict[str, Any]] = []
        energy_rows: list[dict[str, Any]] = []
        transport_rows: list[dict[str, Any]] = []
        if product_variant_id is not None and product_variant_id >= 1:
            me = await self._repo.find_node_for_supplier_on_product_variant(
                project_id, product_variant_id, supplier_id
            )
            if me is not None:
                nid = me.id
                drows = await self._repo.list_delivered_products(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    nid,
                )
                if drows:
                    delivered_row = _delivered_to_dict(drows[0])
                mats = await self._repo.list_material_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    nid,
                )
                material_rows = [_material_to_dict(x) for x in mats]
                engs = await self._repo.list_energy_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    nid,
                )
                energy_rows = [_energy_to_dict(x) for x in engs]
                trs = await self._repo.list_transport_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    nid,
                )
                transport_rows = [_transport_to_dict(x) for x in trs]
        return SupDetailResponse(
            project_id=project_id,
            product_id=product_id,
            supplier_id=supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            readonly_identity=readonly,
            editable_hint=None,
            delivered_row=delivered_row,
            material_rows=material_rows,
            energy_rows=energy_rows,
            transport_rows=transport_rows,
        )

    async def save_delivered_and_activities(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        body: SupSaveDeliveredAndActivitiesRequest,
    ) -> SupSaveResponse:
        red: list[dict[str, Any]] = []
        for idx, row in enumerate(body.material_rows):
            red.extend(self._validation.validate_material_row(idx, row))
        for idx, row in enumerate(body.energy_rows):
            red.extend(self._validation.validate_energy_row(idx, row))
        for idx, row in enumerate(body.transport_rows):
            red.extend(self._validation.validate_transport_row(idx, row))
        if red:
            return SupSaveResponse(
                saved=False,
                red_flags=red,
                outlier_review_phase=OprOutlierReviewPhase.NONE.value,
                message="유효성 검증에 실패했습니다. 수정 전까지 저장되지 않습니다.",
            )

        pj = await self._repo.get_project(project_id)
        pd = await self._repo.get_product(product_id)
        if (
            pj is None
            or pd is None
            or not await self._repo.project_has_product(project_id, product_id)
        ):
            raise HTTPException(status_code=404, detail="프로젝트/제품을 찾을 수 없습니다.")
        me = await self._repo.find_node_for_supplier_on_product_variant(
            project_id, body.product_variant_id, supplier_id
        )
        if me is None:
            raise HTTPException(status_code=404, detail="제품 변형에 대한 협력사 노드가 없습니다.")
        tier = me.tier
        node_id = me.id

        red_refs: list[dict[str, Any]] = []
        wp_to_check: list[tuple[int, str, int | None]] = []
        ct_to_check: list[tuple[int, str, int | None]] = []

        if body.delivered:
            w = _take_optional_sup_fk(
                body.delivered.sup_workplace_id,
                field="sup_workplace_id",
                section="delivered",
                row_index=None,
                red=red_refs,
            )
            if w is not None:
                wp_to_check.append((w, "delivered", None))
            c = _take_optional_sup_fk(
                body.delivered.sup_contact_id,
                field="sup_contact_id",
                section="delivered",
                row_index=None,
                red=red_refs,
            )
            if c is not None:
                ct_to_check.append((c, "delivered", None))

        for idx, row in enumerate(body.material_rows):
            w = _take_optional_sup_fk(
                row.get("sup_workplace_id"),
                field="sup_workplace_id",
                section="material",
                row_index=idx,
                red=red_refs,
            )
            if w is not None:
                wp_to_check.append((w, "material", idx))
            c = _take_optional_sup_fk(
                row.get("sup_contact_id"),
                field="sup_contact_id",
                section="material",
                row_index=idx,
                red=red_refs,
            )
            if c is not None:
                ct_to_check.append((c, "material", idx))
        for idx, row in enumerate(body.energy_rows):
            w = _take_optional_sup_fk(
                row.get("sup_workplace_id"),
                field="sup_workplace_id",
                section="energy",
                row_index=idx,
                red=red_refs,
            )
            if w is not None:
                wp_to_check.append((w, "energy", idx))
            c = _take_optional_sup_fk(
                row.get("sup_contact_id"),
                field="sup_contact_id",
                section="energy",
                row_index=idx,
                red=red_refs,
            )
            if c is not None:
                ct_to_check.append((c, "energy", idx))
        for idx, row in enumerate(body.transport_rows):
            w = _take_optional_sup_fk(
                row.get("sup_workplace_id"),
                field="sup_workplace_id",
                section="transport",
                row_index=idx,
                red=red_refs,
            )
            if w is not None:
                wp_to_check.append((w, "transport", idx))
            c = _take_optional_sup_fk(
                row.get("sup_contact_id"),
                field="sup_contact_id",
                section="transport",
                row_index=idx,
                red=red_refs,
            )
            if c is not None:
                ct_to_check.append((c, "transport", idx))

        seen_w: set[int] = set()
        for wid, sec, ridx in wp_to_check:
            if wid in seen_w:
                continue
            seen_w.add(wid)
            row_wp = await self._repo.get_sup_workplace_for_activity_ref(
                wid,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                supply_chain_node_id=node_id,
                tier=tier,
            )
            if row_wp is None:
                red_refs.append(
                    {
                        "code": "sup_workplace_ref_not_found",
                        "field": "sup_workplace_id",
                        "section": sec,
                        "row_index": ridx,
                        "message": "사업장 마스터가 없거나 이 노드·연월·스코프에서 사용할 수 없습니다.",
                    }
                )

        seen_c: set[int] = set()
        for cid, sec, ridx in ct_to_check:
            if cid in seen_c:
                continue
            seen_c.add(cid)
            row_ct = await self._repo.get_sup_contact_for_activity_ref(
                cid,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                supply_chain_node_id=node_id,
                tier=tier,
            )
            if row_ct is None:
                red_refs.append(
                    {
                        "code": "sup_contact_ref_not_found",
                        "field": "sup_contact_id",
                        "section": sec,
                        "row_index": ridx,
                        "message": "담당자 마스터가 없거나 이 노드·연월·스코프에서 사용할 수 없습니다.",
                    }
                )

        if red_refs:
            return SupSaveResponse(
                saved=False,
                red_flags=red_refs,
                outlier_review_phase=OprOutlierReviewPhase.NONE.value,
                message="사업장/담당자 마스터 참조가 유효하지 않습니다.",
            )

        out_eval = self._outlier.evaluate(
            body.material_rows, body.energy_rows, body.transport_rows
        )
        yellow = list(out_eval.yellow_warnings)

        if yellow:
            if not body.confirm_outlier_ack:
                next_phase = OprOutlierReviewPhase.BEFORE_OUTLIER.value
            else:
                next_phase = OprOutlierReviewPhase.AFTER_OUTLIER.value
        else:
            next_phase = OprOutlierReviewPhase.AFTER_OUTLIER.value

        await self._repo.delete_delivered_products_scope(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            node_id,
        )
        await self._repo.delete_material_infos_scope(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            node_id,
        )
        await self._repo.delete_energy_infos_scope(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            node_id,
        )
        await self._repo.delete_transport_infos_scope(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            node_id,
        )

        if body.delivered and (
            body.delivered.delivered_product_name
            or body.delivered.delivery_qty
            or body.delivered.base_unit
            or body.delivered.mineral_origin
            or body.delivered.delivery_date is not None
            or body.delivered.product_unit_capacity_kg
            or body.delivered.defective_qty
            or body.delivered.waste_qty
            or body.delivered.waste_qty_unit
            or body.delivered.waste_emission_factor
            or body.delivered.waste_emission_factor_unit
            or body.delivered.sup_workplace_id is not None
            or body.delivered.sup_contact_id is not None
        ):
            d = body.delivered
            dp = SupDeliveredProduct(
                owner_type=DataOwnerType.SUP.value,
                tier=tier,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                product_variant_id=body.product_variant_id,
                supply_chain_node_id=node_id,
                sup_workplace_id=_parse_sup_fk_silent(d.sup_workplace_id),
                sup_contact_id=_parse_sup_fk_silent(d.sup_contact_id),
                product_name=d.delivered_product_name or "(미입력)",
                mineral_origin=d.mineral_origin,
                delivery_date=d.delivery_date,
                delivery_qty=d.delivery_qty,
                base_unit=d.base_unit,
                product_unit_capacity_kg=d.product_unit_capacity_kg,
                defective_qty=d.defective_qty,
                waste_qty=d.waste_qty,
                waste_qty_unit=d.waste_qty_unit,
                waste_emission_factor=d.waste_emission_factor,
                waste_emission_factor_unit=d.waste_emission_factor_unit,
            )
            await self._repo.add_delivered_product(dp)

        pv_id = body.product_variant_id
        for row in body.material_rows:
            pn = _s(row.get("product_name")) or _s(row.get("target_product_id")) or "(미입력)"
            m = SupMaterialInfo(
                owner_type=DataOwnerType.SUP.value,
                tier=tier,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                product_variant_id=pv_id,
                supply_chain_node_id=node_id,
                sup_workplace_id=_parse_sup_fk_silent(row.get("sup_workplace_id")),
                sup_contact_id=_parse_sup_fk_silent(row.get("sup_contact_id")),
                product_name=pn,
                input_material_name=_s(row.get("input_material_name")),
                input_material_qty=_s(row.get("input_material_qty")),
                input_qty_unit=_s(row.get("input_qty_unit")),
                material_emission_factor=_s(row.get("material_emission_factor")),
                material_emission_factor_unit=_s(row.get("material_emission_factor_unit")),
                input_mineral_type=_s(row.get("input_mineral_type")),
                input_mineral_qty=_s(row.get("input_mineral_qty")),
                input_mineral_qty_unit=_s(row.get("input_mineral_qty_unit"))
                or _s(row.get("mineralAmountUnit")),
                mineral_origin=_s(row.get("mineral_origin")),
                mineral_emission_factor=_s(row.get("mineral_emission_factor")),
                mineral_emission_factor_unit=_s(row.get("mineral_emission_factor_unit")),
            )
            self._db.add(m)
        for row in body.energy_rows:
            pn = _s(row.get("product_name")) or _s(row.get("target_product_id")) or "(미입력)"
            e = SupEnergyInfo(
                owner_type=DataOwnerType.SUP.value,
                tier=tier,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                product_variant_id=pv_id,
                supply_chain_node_id=node_id,
                sup_workplace_id=_parse_sup_fk_silent(row.get("sup_workplace_id")),
                sup_contact_id=_parse_sup_fk_silent(row.get("sup_contact_id")),
                product_name=pn,
                energy_type=_s(row.get("energy_type")) or _s(row.get("input_energy_type")),
                energy_usage=_s(row.get("energy_usage")),
                energy_unit=_s(row.get("energy_unit")),
                energy_emission_factor=_s(row.get("energy_emission_factor")),
                energy_emission_factor_unit=_s(row.get("energy_emission_factor_unit")),
            )
            self._db.add(e)
        for row in body.transport_rows:
            pn = _s(row.get("product_name")) or _s(row.get("target_product_id")) or "(미입력)"
            t = SupTransportInfo(
                owner_type=DataOwnerType.SUP.value,
                tier=tier,
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                product_variant_id=pv_id,
                supply_chain_node_id=node_id,
                sup_workplace_id=_parse_sup_fk_silent(row.get("sup_workplace_id")),
                sup_contact_id=_parse_sup_fk_silent(row.get("sup_contact_id")),
                product_name=pn,
                origin_country=_s(row.get("origin_country")),
                origin_country_code=_country_code(row.get("origin_country_code")),
                origin_address_detail=_s(row.get("origin_address_detail"))
                or _s(row.get("origin")),
                destination_country=_s(row.get("destination_country")),
                dest_country_code=_country_code(row.get("dest_country_code")),
                destination_address_detail=_s(row.get("destination_address_detail"))
                or _s(row.get("destination")),
                transport_mode=resolve_sup_transport_mode_from_payload(row),
                transport_fuel_type=_s(row.get("transport_fuel_type")),
                transport_fuel_qty=_s(row.get("transport_fuel_qty")),
                transport_fuel_qty_unit=_s(row.get("transport_fuel_qty_unit")),
                transport_qty=_s(row.get("transport_qty")),
                transport_qty_unit=_s(row.get("transport_qty_unit")),
                transport_emission_factor=_s(row.get("transport_emission_factor")),
                transport_emission_factor_unit=_s(
                    row.get("transport_emission_factor_unit")
                ),
            )
            self._db.add(t)
        await self._repo.ensure_submission_after_save(
            project_id=project_id,
            product_id=product_id,
            supplier_id=supplier_id,
            supply_chain_node_id=node_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        await self._repo.upsert_sup_monthly_state(
            SupMonthlyDataState(
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                supply_chain_node_id=node_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                outlier_review_phase=next_phase,
            )
        )

        if yellow and not body.confirm_outlier_ack:
            await self._db.flush()
            return SupSaveResponse(
                saved=True,
                red_flags=[],
                outlier_review_phase=next_phase,
                yellow_warnings=yellow,
                message="이상치 경고가 있습니다. 한 번 더 저장하면 이상치 검정 후로 확정됩니다.",
            )

        await self._db.flush()
        return SupSaveResponse(
            saved=True,
            red_flags=[],
            outlier_review_phase=next_phase,
            yellow_warnings=yellow,
            message="저장되었습니다.",
        )

    _SUP_TIER0_EXPORT_ALLOWED_TABS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9})

    @staticmethod
    def _safe_export_filename_part(raw: str, max_len: int = 72) -> str:
        s = (raw or "").strip()
        for ch in '\\/:*?"<>|':
            s = s.replace(ch, "_")
        s = " ".join(s.split())
        if len(s) > max_len:
            s = s[: max_len - 3] + "..."
        return s or "export"

    async def _sup_export_portal_global_fields(
        self,
        *,
        supplier_id: int,
        sup_row: Supplier,
        first_org: SupCompanyOrg | None,
    ) -> dict[str, str]:
        """포털 `GET /supplier/me/profile` 과 동일 원천(opr_organizations·opr_organization_profiles·sup_profiles)."""
        oid = sup_row.organization_id
        org = await self._db.get(Organization, oid)
        prof = await get_profile_for_organization(self._db, oid)
        pr_r = await self._db.execute(
            select(IamSupplierProfile).where(IamSupplierProfile.supplier_id == supplier_id)
        )
        profiles = list(pr_r.scalars().all())

        def _s(v: object | None) -> str:
            if v is None:
                return ""
            return str(v).strip()

        if profiles:
            primary = max(profiles, key=lambda p: p.id)
            req = None
            if primary.sup_signup_request_id is not None:
                req = await self._db.get(IamSupplierSignupRequest, primary.sup_signup_request_id)
            return global_fields_for_api(
                org=org,
                prof=prof,
                primary=primary,
                req=req,
                legacy_profile_extra=primary.profile_extra,
            )

        company_name = (
            _s(org.name if org else None)
            or _s(first_org.company_name if first_org else None)
            or _s(sup_row.name)
        )
        return {
            "company_name": company_name,
            "business_reg_no": _s(prof.business_reg_no if prof else None)
            or _s(first_org.business_reg_no if first_org else None),
            "rep_name": _s(prof.rep_name if prof else None)
            or _s(first_org.rep_name if first_org else None),
            "address": _s(prof.address_detail if prof else None)
            or _s(first_org.address if first_org else None),
            "country_location": _s(prof.country_location if prof else None)
            or _s(first_org.country if first_org else None),
            "rep_email": _s(prof.rep_email if prof else None)
            or _s(first_org.rep_email if first_org else None),
            "rep_phone": _s(prof.rep_phone if prof else None)
            or _s(first_org.rep_contact if first_org else None),
        }

    async def _sup_export_profile_workplace_fallback_rows(
        self,
        *,
        supplier_id: int,
        sup_row: Supplier,
        first_org: SupCompanyOrg | None,
    ) -> list[list[str]]:
        """월별 sup_workplaces 가 비었을 때 포털과 동일: 본사(가상) + sup_organization_workplaces."""
        rows: list[list[str]] = []
        gf = await self._sup_export_portal_global_fields(
            supplier_id=supplier_id, sup_row=sup_row, first_org=first_org
        )
        base_name = (gf.get("company_name") or "").strip() or (sup_row.name or "").strip()
        site_hq = f"{base_name}(본사)" if base_name else "미기입(본사)"
        br_fallback = (gf.get("business_reg_no") or "").strip()
        rows.append(
            [
                site_hq,
                br_fallback,
                "-",
                (gf.get("country_location") or "").strip(),
                (gf.get("address") or "").strip(),
                (gf.get("rep_name") or "").strip(),
                (gf.get("rep_email") or "").strip(),
                (gf.get("rep_phone") or "").strip(),
            ]
        )
        ow_r = await self._db.execute(
            select(SupOrganizationWorkplace)
            .where(SupOrganizationWorkplace.organization_id == sup_row.organization_id)
            .order_by(SupOrganizationWorkplace.id)
        )
        for ow in ow_r.scalars().all():
            br = (ow.business_reg_no or "").strip() or br_fallback
            rows.append(
                [
                    ow.workplace_name or "",
                    br,
                    (ow.branch_workplace_no or "").strip(),
                    (ow.country or "").strip(),
                    (ow.address or "").strip(),
                    (ow.rep_name or "").strip(),
                    (ow.rep_email or "").strip(),
                    (ow.rep_contact or "").strip(),
                ]
            )
        return rows

    async def _sup_export_iam_contact_fallback_rows(self, supplier_id: int) -> list[list[str]]:
        """월별 sup_contacts 가 비었을 때 IAM sup_profiles 담당자 목록(포털 `GET /supplier/me/profile` 와 동일 규칙)."""
        r = await self._db.execute(
            select(IamSupplierProfile).where(IamSupplierProfile.supplier_id == supplier_id)
        )
        profiles = sorted(list(r.scalars().all()), key=lambda p: p.id)
        if not profiles:
            return []
        signup_by_id: dict[int, IamSupplierSignupRequest] = {}
        signup_ids = {p.sup_signup_request_id for p in profiles if p.sup_signup_request_id is not None}
        if signup_ids:
            sr = await self._db.execute(
                select(IamSupplierSignupRequest).where(IamSupplierSignupRequest.id.in_(signup_ids))
            )
            for rq in sr.scalars().unique().all():
                signup_by_id[int(rq.id)] = rq

        def _dept_pos(p: IamSupplierProfile) -> tuple[str, str]:
            req_p = signup_by_id.get(p.sup_signup_request_id) if p.sup_signup_request_id else None
            d = (p.department_name or (req_p.department_name if req_p else None) or "").strip()
            pos = (p.position or (req_p.position if req_p else None) or "").strip()
            return d, pos

        tuples: list[tuple[str, str, str, str, str]] = []
        seen: set[tuple[str, str]] = set()
        for p in profiles:
            em_raw = (p.email or "").strip()
            nm_raw = (p.name or "").strip()
            key = (em_raw.lower(), nm_raw.lower())
            if key in seen:
                continue
            seen.add(key)
            d_row, pos_row = _dept_pos(p)
            tuples.append(
                (
                    d_row,
                    pos_row,
                    nm_raw,
                    em_raw,
                    (p.contact or "").strip(),
                )
            )
        if not tuples:
            primary = max(profiles, key=lambda p: p.id)
            if primary.name or primary.email or primary.contact:
                d0, pos0 = _dept_pos(primary)
                tuples.append(
                    (
                        d0,
                        pos0,
                        (primary.name or "").strip(),
                        (primary.email or "").strip(),
                        (primary.contact or "").strip(),
                    )
                )
        return [["", d, pos, n, e, ph] for d, pos, n, e, ph in tuples]

    async def build_sup_tier0_style_export_xlsx_bytes(
        self,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int | None,
        sheet_tab_ids: set[int],
        filename_hint: str | None = None,
    ) -> tuple[bytes, str]:
        """원청 Tier0 export.xlsx 와 동일 시트 제목·헤더·열 순서(협력사 DB 기준)."""
        try:
            from io import BytesIO

            from openpyxl import Workbook
            from openpyxl.worksheet.datavalidation import DataValidation
        except ImportError as e:
            raise HTTPException(
                status_code=500,
                detail="openpyxl 패키지가 필요합니다.",
            ) from e

        bad = sheet_tab_ids - self._SUP_TIER0_EXPORT_ALLOWED_TABS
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

        pj = await self._repo.get_project(project_id)
        pd = await self._repo.get_product(product_id)
        if (
            pj is None
            or pd is None
            or not await self._repo.project_has_product(project_id, product_id)
        ):
            raise HTTPException(status_code=404, detail="프로젝트/제품을 찾을 수 없습니다.")
        sup_row = await self._repo.get_supplier(supplier_id)
        if sup_row is None:
            raise HTTPException(status_code=404, detail="협력사를 찾을 수 없습니다.")

        subs = await self._repo.list_product_variants_for_project_product(
            project_id, product_id
        )
        if not subs:
            raise HTTPException(status_code=404, detail="제품 변형이 없습니다.")
        sp: ProductVariant | None = None
        if product_variant_id is not None:
            for s in subs:
                if s.id == product_variant_id:
                    sp = s
                    break
            if sp is None:
                raise HTTPException(status_code=404, detail="제품 변형이 제품에 속하지 않습니다.")
        else:
            sp = subs[0]
        assert sp is not None
        pv_id = sp.id

        me = await self._repo.find_node_for_supplier_on_product_variant(
            project_id, pv_id, supplier_id
        )
        if me is None:
            raise HTTPException(status_code=404, detail="공급망에서 협력사 노드를 찾을 수 없습니다.")
        node_id = me.id

        orgs = await self._repo.list_company_org_scope(
            project_id, product_id, supplier_id
        )
        first_org = orgs[0] if orgs else None

        variant_label = (sp.name or "").strip() or f"변형#{pv_id}"
        delivered_rows = await self._repo.list_delivered_products(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            node_id,
        )
        delivery_label = ""
        for d in delivered_rows:
            pn = (d.product_name or "").strip()
            if pn and pn != "(미입력)":
                delivery_label = pn
                break
        if not delivery_label:
            hint = (filename_hint or "").strip()
            if hint:
                delivery_label = hint
        if not delivery_label:
            for candidate in (
                (pd.name or "").strip(),
                (sp.name or "").strip(),
                (sp.code or "").strip(),
                (pj.name or "").strip(),
            ):
                if candidate:
                    delivery_label = candidate
                    break
        if not delivery_label:
            delivery_label = variant_label
        product_name_options = [delivery_label] if delivery_label else []
        fname = (
            f"{reporting_year}-{reporting_month:02d}, "
            f"{self._safe_export_filename_part(delivery_label)} 데이터.xlsx"
        )

        workplaces = await self._repo.list_workplaces(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            for_supply_chain_node_id=node_id,
        )
        org_ids = {w.sup_company_org_id for w in workplaces if w.sup_company_org_id}
        org_by_id: dict[int, SupCompanyOrg] = {}
        if org_ids:
            r_org = await self._db.execute(
                select(SupCompanyOrg).where(SupCompanyOrg.id.in_(org_ids))
            )
            for o in r_org.scalars().all():
                org_by_id[o.id] = o

        workplace_sheet_rows: list[list[str]] = []
        for w in workplaces:
            br = ""
            if w.sup_company_org_id and w.sup_company_org_id in org_by_id:
                br = (org_by_id[w.sup_company_org_id].business_reg_no or "").strip()
            if not br and first_org:
                br = (first_org.business_reg_no or "").strip()
            workplace_sheet_rows.append(
                [
                    w.workplace_name or "",
                    br,
                    w.workplace_no or "",
                    w.country or "",
                    w.address or "",
                    w.rep_name or "",
                    w.rep_email or "",
                    w.rep_contact or "",
                ]
            )
        if not workplace_sheet_rows:
            workplace_sheet_rows = await self._sup_export_profile_workplace_fallback_rows(
                supplier_id=supplier_id,
                sup_row=sup_row,
                first_org=first_org,
            )

        monthly_contacts = await self._repo.list_contacts(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            for_supply_chain_node_id=node_id,
        )
        contact_sheet_rows: list[list[str]] = []
        for c in monthly_contacts:
            pos = (c.position or "").strip()
            contact_sheet_rows.append(
                [
                    "",
                    c.department_name or "",
                    pos,
                    c.name or "",
                    c.email or "",
                    c.contact or "",
                ]
            )
        if not contact_sheet_rows:
            contact_sheet_rows = await self._sup_export_iam_contact_fallback_rows(supplier_id)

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
        mineral_type_default_options = ["리튬", "니켈", "코발트", "망간", "흑연", "알루미늄", "구리"]
        mineral_qty_unit_options = ["kg", "g", "ton"]
        mineral_ef_unit_options = ["kgCO2eq/kg", "kgCO2eq/ton"]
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
        sheet_order_ids = (8, 1, 2, 3, 4, 7, 5, 6, 9)

        for tab_id in sheet_order_ids:
            if tab_id not in sheet_tab_ids:
                continue
            title_ko = TIER0_EXPORT_TAB_TITLES_KO[tab_id]
            ws = wb.active if first_sheet else wb.create_sheet()
            first_sheet = False
            ws.title = tier0_safe_excel_sheet_title(title_ko)

            if tab_id == 8:
                ws.append(["항목", "값"])
                o = first_org
                supplier_name = (sup_row.name or "").strip()
                for label, val in (
                    ("본법인_회사명", (o.company_name if o else "") or supplier_name),
                    ("본법인_사업자등록번호", (o.business_reg_no if o else "") or ""),
                    ("본법인_국가", (o.country if o else "") or ""),
                    ("본법인_주소", (o.address if o else "") or ""),
                    ("본법인_DUNS", (o.duns_number if o else "") or ""),
                    ("본법인_세금ID", (o.tax_id if o else "") or ""),
                    ("본법인_홈페이지", (o.website_url if o else "") or ""),
                    ("본법인_대표자명", (o.rep_name if o else "") or ""),
                    ("본법인_대표이메일", (o.rep_email if o else "") or ""),
                    ("본법인_대표연락처", (o.rep_contact if o else "") or ""),
                    ("협력사_ID", str(supplier_id)),
                    ("협력사명", supplier_name),
                    ("프로젝트_ID", str(project_id)),
                    ("프로젝트명", pj.name or ""),
                    ("제품_ID", str(product_id)),
                    ("제품명", pd.name or ""),
                    ("세부제품_ID", str(pv_id)),
                    ("세부제품명", sp.name or ""),
                    ("세부제품코드", sp.code or ""),
                    ("BOM코드", ""),
                    ("프로젝트시작", str(pj.start_date)),
                    ("프로젝트종료", str(pj.end_date)),
                    ("데이터_조회연도", str(reporting_year)),
                    ("데이터_조회월", str(reporting_month)),
                ):
                    ws.append([label, val])
            elif tab_id == 1:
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
                for row in workplace_sheet_rows:
                    ws.append(row)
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
                for row in contact_sheet_rows:
                    ws.append(row)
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
            elif tab_id == 4:
                ws.append(list(HEADERS_WORKPLACE_CONTACT))
                workplace_name_options = list(
                    dict.fromkeys(
                        [
                            (r[0] or "").strip()
                            for r in workplace_sheet_rows
                            if (r[0] or "").strip()
                        ]
                    )
                )
                _add_dropdown(ws, "A", workplace_name_options)
            elif tab_id == 5:
                ws.append(list(SUP_HEADERS_MATERIAL))
                mats = await self._repo.list_material_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    node_id,
                )
                for r in mats:
                    ws.append(
                        [
                            (r.product_name or "").strip(),
                            r.input_material_name or "",
                            r.input_material_qty or "",
                            r.input_qty_unit or "",
                            r.material_emission_factor or "",
                            r.material_emission_factor_unit or "",
                            r.input_mineral_type or "",
                            r.input_mineral_qty or "",
                            r.input_mineral_qty_unit or "",
                            r.mineral_origin or "",
                            r.mineral_emission_factor or "",
                            r.mineral_emission_factor_unit or "",
                        ]
                    )
                mineral_type_options = list(
                    dict.fromkeys(
                        [
                            *mineral_type_default_options,
                            *[
                                (r.input_mineral_type or "").strip()
                                for r in mats
                                if (r.input_mineral_type or "").strip()
                            ],
                        ]
                    )
                )
                _add_dropdown(ws, "G", [x for x in mineral_type_options if x])
                _add_dropdown(ws, "A", [x for x in product_name_options if x])
                _add_dropdown(ws, "D", material_qty_unit_options)
                _add_dropdown(ws, "F", material_ef_unit_options)
                _add_dropdown(ws, "I", mineral_qty_unit_options)
                _add_dropdown(ws, "L", mineral_ef_unit_options)
            elif tab_id == 6:
                ws.append(list(SUP_HEADERS_ENERGY))
                erows = await self._repo.list_energy_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    node_id,
                )
                for r in erows:
                    ws.append(
                        [
                            (r.product_name or "").strip(),
                            r.energy_type or "",
                            r.energy_usage or "",
                            r.energy_unit or "",
                            r.energy_emission_factor or "",
                            r.energy_emission_factor_unit or "",
                        ]
                    )
                _add_dropdown(ws, "A", [x for x in product_name_options if x])
                _add_dropdown(ws, "B", energy_type_options)
                _add_dropdown(ws, "D", energy_unit_options)
                _add_dropdown(ws, "F", energy_ef_unit_options)
            elif tab_id == 7:
                ws.append(list(SUP_HEADERS_PRODUCTION))
                wp_by_id = {w.id: w for w in workplaces}
                for r in delivered_rows:
                    wp = wp_by_id.get(r.sup_workplace_id) if r.sup_workplace_id else None
                    site = (wp.workplace_name or "").strip() if wp is not None else ""
                    ws.append(
                        [
                            (r.product_name or "").strip(),
                            str(r.delivery_date.day)
                            if r.delivery_date is not None
                            else "",
                            r.delivery_qty or "",
                            r.base_unit or "",
                            r.product_unit_capacity_kg or "",
                            r.defective_qty or "",
                            r.waste_qty or "",
                            r.waste_qty_unit or "",
                            r.waste_emission_factor or "",
                            r.waste_emission_factor_unit or "",
                        ]
                    )
                _add_dropdown(ws, "A", [x for x in product_name_options if x])
                _add_dropdown(ws, "D", production_qty_unit_options)
                _add_dropdown(ws, "H", waste_qty_unit_options)
                _add_dropdown(ws, "J", waste_ef_unit_options)
            elif tab_id == 9:
                ws.append(list(SUP_HEADERS_TRANSPORT))
                trows = await self._repo.list_transport_infos(
                    project_id,
                    product_id,
                    supplier_id,
                    reporting_year,
                    reporting_month,
                    node_id,
                )
                for r in trows:
                    ws.append(
                        [
                            (r.product_name or "").strip(),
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
                _add_dropdown(ws, "A", [x for x in product_name_options if x])
                _add_dropdown(ws, "B", [x for x in transport_country_options if x])
                _add_dropdown(ws, "D", [x for x in transport_country_options if x])
                _add_dropdown(ws, "F", transport_mode_options)
                _add_dropdown(ws, "G", transport_fuel_type_options)
                _add_dropdown(ws, "I", transport_fuel_qty_unit_options)
                _add_dropdown(ws, "K", transport_qty_unit_options)
                _add_dropdown(ws, "M", transport_ef_unit_options)

        bio = BytesIO()
        wb.save(bio)
        return bio.getvalue(), fname

    async def get_upstream_visible_bundle(
        self,
        *,
        project_id: int,
        product_id: int,
        child_supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int,
        viewer_supplier_id: int | None,
        allow_opr_esg: bool,
    ) -> SupUpstreamVisibleResponse:
        """`PcfUpstreamShare` SHARED 인 하위만, 상위 협력사 또는 원청 ESG 가 열람."""
        from aifixr.apps.pcf.v1.models.enums import PcfShareStatus

        pj = await self._repo.get_project(project_id)
        pd = await self._repo.get_product(product_id)
        if (
            pj is None
            or pd is None
            or not await self._repo.project_has_product(project_id, product_id)
        ):
            raise HTTPException(status_code=404, detail="프로젝트/제품을 찾을 수 없습니다.")
        child_node = await self._repo.find_node_for_supplier_on_product_variant(
            project_id, product_variant_id, child_supplier_id
        )
        if child_node is None:
            raise HTTPException(status_code=404, detail="하위 협력사 노드를 찾을 수 없습니다.")

        pcf_repo = PcfRepository(self._db)
        sh = await pcf_repo.get_upstream_share(
            child_node.id, reporting_year, reporting_month
        )
        if sh is None or sh.status != PcfShareStatus.SHARED.value:
            raise HTTPException(
                status_code=403,
                detail="전송이 완료되지 않아 열람할 수 없습니다.",
            )

        if not allow_opr_esg:
            if viewer_supplier_id is None:
                raise HTTPException(status_code=403, detail="열람 권한이 없습니다.")
            allowed = False
            cur_id: int | None = child_node.supply_chain_node_id
            while cur_id is not None:
                parent_node = await self._repo.get_supply_chain_node_by_id(cur_id)
                if parent_node is None:
                    break
                if parent_node.supplier_id == viewer_supplier_id:
                    allowed = True
                    break
                cur_id = parent_node.supply_chain_node_id
            if not allowed:
                raise HTTPException(
                    status_code=403,
                    detail="직상위 공급망에 속한 협력사만 열람할 수 있습니다.",
                )

        sub = await self._repo.get_submission_for_node(
            child_node.id, reporting_year, reporting_month
        )
        nid = child_node.id
        delivered = await self._repo.list_delivered_products(
            project_id,
            product_id,
            child_supplier_id,
            reporting_year,
            reporting_month,
            nid,
        )
        mats = await self._repo.list_material_infos(
            project_id,
            product_id,
            child_supplier_id,
            reporting_year,
            reporting_month,
            nid,
        )
        engs = await self._repo.list_energy_infos(
            project_id,
            product_id,
            child_supplier_id,
            reporting_year,
            reporting_month,
            nid,
        )
        trs = await self._repo.list_transport_infos(
            project_id,
            product_id,
            child_supplier_id,
            reporting_year,
            reporting_month,
            nid,
        )
        return SupUpstreamVisibleResponse(
            project_id=project_id,
            product_id=product_id,
            child_supplier_id=child_supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            sup_submission_status=sub.status if sub else None,
            share_status=sh.status,
            delivered_products=[_delivered_to_dict(d) for d in delivered],
            material_infos=[_material_to_dict(x) for x in mats],
            energy_infos=[_energy_to_dict(x) for x in engs],
            transport_infos=[_transport_to_dict(x) for x in trs],
        )


def _country_code(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip().upper()
    return s if len(s) == 2 and s.isalpha() else None


def _s(v: Any) -> str | None:
    if v is None:
        return None
    return str(v)


def _take_optional_sup_fk(
    raw: Any,
    *,
    field: str,
    section: str,
    row_index: int | None,
    red: list[dict[str, Any]],
) -> int | None:
    """JSON/폼에서 온 사업장·담당자 FK. 잘못된 값이면 red에 넣고 None."""
    if raw is None or raw == "":
        return None
    try:
        i = int(raw)
    except (TypeError, ValueError):
        red.append(
            {
                "code": "sup_master_ref_invalid_id",
                "field": field,
                "section": section,
                "row_index": row_index,
                "message": f"{field}는 정수여야 합니다.",
            }
        )
        return None
    if i <= 0:
        red.append(
            {
                "code": "sup_master_ref_invalid_id",
                "field": field,
                "section": section,
                "row_index": row_index,
                "message": f"{field}는 양의 정수여야 합니다.",
            }
        )
        return None
    return i


def _parse_sup_fk_silent(raw: Any) -> int | None:
    """검증 통과 후 저장 단계용 — 잘못된 값이면 None (이미 검증됨)."""
    if raw is None or raw == "":
        return None
    try:
        i = int(raw)
        return i if i > 0 else None
    except (TypeError, ValueError):
        return None


def _delivered_to_dict(d: SupDeliveredProduct) -> dict[str, Any]:
    return {
        "supply_chain_node_id": d.supply_chain_node_id,
        "sup_workplace_id": d.sup_workplace_id,
        "sup_contact_id": d.sup_contact_id,
        "product_variant_id": d.product_variant_id,
        "product_name": d.product_name,
        "mineral_origin": d.mineral_origin,
        "delivery_date": d.delivery_date.isoformat() if d.delivery_date else None,
        "delivery_qty": d.delivery_qty,
        "base_unit": d.base_unit,
        "product_unit_capacity_kg": d.product_unit_capacity_kg,
        "defective_qty": d.defective_qty,
        "waste_qty": d.waste_qty,
        "waste_qty_unit": d.waste_qty_unit,
        "waste_emission_factor": d.waste_emission_factor,
        "waste_emission_factor_unit": d.waste_emission_factor_unit,
    }


def _material_to_dict(m: SupMaterialInfo) -> dict[str, Any]:
    return {
        "supply_chain_node_id": m.supply_chain_node_id,
        "sup_workplace_id": m.sup_workplace_id,
        "sup_contact_id": m.sup_contact_id,
        "product_variant_id": m.product_variant_id,
        "product_name": m.product_name,
        "input_material_name": m.input_material_name,
        "input_material_qty": m.input_material_qty,
        "input_qty_unit": m.input_qty_unit,
        "material_emission_factor": m.material_emission_factor,
        "material_emission_factor_unit": m.material_emission_factor_unit,
        "input_mineral_type": m.input_mineral_type,
        "input_mineral_qty": m.input_mineral_qty,
        "input_mineral_qty_unit": m.input_mineral_qty_unit,
        "mineral_origin": m.mineral_origin,
        "mineral_emission_factor": m.mineral_emission_factor,
        "mineral_emission_factor_unit": m.mineral_emission_factor_unit,
    }


def _energy_to_dict(e: SupEnergyInfo) -> dict[str, Any]:
    return {
        "supply_chain_node_id": e.supply_chain_node_id,
        "sup_workplace_id": e.sup_workplace_id,
        "sup_contact_id": e.sup_contact_id,
        "product_variant_id": e.product_variant_id,
        "product_name": e.product_name,
        "energy_type": e.energy_type,
        "energy_usage": e.energy_usage,
        "energy_unit": e.energy_unit,
        "energy_emission_factor": e.energy_emission_factor,
        "energy_emission_factor_unit": e.energy_emission_factor_unit,
    }


def _transport_to_dict(t: SupTransportInfo) -> dict[str, Any]:
    return {
        "supply_chain_node_id": t.supply_chain_node_id,
        "sup_workplace_id": t.sup_workplace_id,
        "sup_contact_id": t.sup_contact_id,
        "product_variant_id": t.product_variant_id,
        "product_name": t.product_name,
        "origin_country": t.origin_country,
        "origin_country_code": t.origin_country_code,
        "origin_address_detail": t.origin_address_detail,
        "destination_country": t.destination_country,
        "dest_country_code": t.dest_country_code,
        "destination_address_detail": t.destination_address_detail,
        "transport_mode": t.transport_mode,
        "transport_fuel_type": t.transport_fuel_type,
        "transport_fuel_qty": t.transport_fuel_qty,
        "transport_fuel_qty_unit": t.transport_fuel_qty_unit,
        "transport_qty": t.transport_qty,
        "transport_qty_unit": t.transport_qty_unit,
        "transport_emission_factor": t.transport_emission_factor,
        "transport_emission_factor_unit": t.transport_emission_factor_unit,
    }
