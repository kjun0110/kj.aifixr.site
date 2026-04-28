"""
원청(OPR) 데이터 관리 — 규칙 기반 CRUD·조회.
supply_chain opr_* 마스터 + data_mgmt opr_process_activities + opr_monthly_data_states.
"""

from __future__ import annotations

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from aifixr.apps.data_mgmt.v1.models.bases import (
    OprMonthlyDataState,
    OprProcessActivity,
)
from aifixr.apps.data_mgmt.v1.models.bases.opr_company_org import OprCompanyOrg
from aifixr.apps.data_mgmt.v1.models.bases.opr_equipment import OprEquipment
from aifixr.apps.data_mgmt.v1.models.bases.opr_energy_info import OprEnergyInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_input_mineral import OprInputMineral
from aifixr.apps.data_mgmt.v1.models.bases.opr_material_info import OprMaterialInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_production_info import OprProductionInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_transport_info import OprTransportInfo
from aifixr.apps.data_mgmt.v1.models.bases.opr_workplace import OprWorkplace
from aifixr.apps.data_mgmt.v1.models.bases.opr_workplace_contact import OprWorkplaceContact
from aifixr.apps.data_mgmt.v1.models.bases.sup_data_submission import SupDataSubmission
from aifixr.apps.supply_chain.v1.hub.repositories.project_supply_chain_repository import (
    ProjectSupplyChainRepository,
)
from aifixr.apps.supply_chain.v1.models.bases import (
    Bom,
    Branch,
    Product,
    ProductVariant,
    Project,
    ProjectProduct,
    Supplier,
    SupplyChainNode,
)


class OprDataMgmtRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_branch(self, branch_id: int) -> Branch | None:
        q = select(Branch).where(Branch.id == branch_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_branch_with_customer(self, branch_id: int) -> Branch | None:
        q = (
            select(Branch)
            .where(Branch.id == branch_id)
            .options(joinedload(Branch.customer))
        )
        r = await self._db.execute(q)
        return r.unique().scalar_one_or_none()

    async def list_anchor_workplaces_for_product(self, product_id: int) -> list[OprWorkplace]:
        anchor = await self.get_anchor_opr_company_org()
        if anchor is None:
            return []
        q = (
            select(OprWorkplace)
            .where(
                OprWorkplace.opr_company_org_id == anchor.id,
                OprWorkplace.product_id == product_id,
            )
            .order_by(OprWorkplace.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_anchor_equipments_for_product(self, product_id: int) -> list[OprEquipment]:
        """본법인 × 제품(opr_workplaces)에 연결된 설비(opr_equipments)."""
        anchor = await self.get_anchor_opr_company_org()
        if anchor is None:
            return []
        q = (
            select(OprEquipment)
            .join(OprWorkplace, OprWorkplace.id == OprEquipment.opr_workplace_id)
            .where(
                OprWorkplace.opr_company_org_id == anchor.id,
                OprWorkplace.product_id == product_id,
            )
            .options(joinedload(OprEquipment.workplace))
            .order_by(OprWorkplace.id, OprEquipment.id)
        )
        r = await self._db.execute(q)
        return list(r.unique().scalars().all())

    async def list_branch_ids_for_customer(self, customer_id: int) -> list[int]:
        q = select(Branch.id).where(Branch.customer_id == customer_id).order_by(Branch.id)
        r = await self._db.execute(q)
        return [int(x) for x in r.scalars().all()]

    async def get_project_by_branch(self, branch_id: int) -> Project | None:
        q = select(Project).where(Project.cust_branch_id == branch_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_project(self, project_id: int) -> Project | None:
        q = select(Project).where(Project.id == project_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product_variant(
        self, product_variant_id: int
    ) -> ProductVariant | None:
        q = select(ProductVariant).where(ProductVariant.id == product_variant_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product(self, product_id: int) -> Product | None:
        q = select(Product).where(Product.id == product_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_anchor_opr_company_org(self) -> OprCompanyOrg | None:
        """본법인(사업자번호 숫자열 1248150000) opr_company_orgs 한 건."""
        q = (
            select(OprCompanyOrg)
            .where(
                text(
                    "regexp_replace(coalesce(opr_company_orgs.business_reg_no, ''), '[^0-9]', '', 'g') = '1248150000'"
                )
            )
            .order_by(OprCompanyOrg.id)
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_anchor_opr_company_display_name(self) -> str | None:
        """본법인 표시명 — Tier 0 등."""
        org = await self.get_anchor_opr_company_org()
        if org is None:
            return None
        s = (org.company_name or "").strip()
        return s if s else None

    async def project_has_product(self, project_id: int, product_id: int) -> bool:
        q = select(ProjectProduct.id).where(
            ProjectProduct.project_id == project_id,
            ProjectProduct.product_id == product_id,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None

    async def list_product_variants(
        self,
        project_id: int,
        product_id: int | None,
    ) -> list[ProductVariant]:
        sc = ProjectSupplyChainRepository(self._db)
        return await sc.list_product_variants_for_project(project_id, product_id)

    async def get_bom_by_product_variant(self, product_variant_id: int) -> Bom | None:
        # 동일 세부제품에 BOM 행이 여러 개면 scalar_one_or_none 이 MultipleResults 로 500 유발
        q = (
            select(Bom)
            .where(Bom.product_variant_id == product_variant_id)
            .order_by(Bom.id)
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_nodes_for_product_variant(
        self, project_id: int, product_variant_id: int
    ) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id == product_variant_id,
            )
            .options(
                joinedload(SupplyChainNode.supplier).joinedload(Supplier.organization),
            )
            .order_by(SupplyChainNode.tier, SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def get_monthly_state(
        self,
        project_id: int,
        product_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprMonthlyDataState | None:
        q = select(OprMonthlyDataState).where(
            OprMonthlyDataState.project_id == project_id,
            OprMonthlyDataState.product_id == product_id,
            OprMonthlyDataState.reporting_year == reporting_year,
            OprMonthlyDataState.reporting_month == reporting_month,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def upsert_monthly_state(
        self,
        state: OprMonthlyDataState,
    ) -> OprMonthlyDataState:
        existing = await self.get_monthly_state(
            state.project_id,
            state.product_id,
            state.reporting_year,
            state.reporting_month,
        )
        if existing is None:
            self._db.add(state)
            await self._db.flush()
            await self._db.refresh(state)
            return state
        existing.outlier_review_phase = state.outlier_review_phase
        await self._db.flush()
        await self._db.refresh(existing)
        return existing

    async def list_process_activities(
        self,
        project_id: int,
        product_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprProcessActivity]:
        q = (
            select(OprProcessActivity)
            .where(
                OprProcessActivity.project_id == project_id,
                OprProcessActivity.product_id == product_id,
                OprProcessActivity.reporting_year == reporting_year,
                OprProcessActivity.reporting_month == reporting_month,
            )
            .order_by(OprProcessActivity.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def replace_process_activities(
        self,
        project_id: int,
        product_id: int,
        reporting_year: int,
        reporting_month: int,
        rows: list[OprProcessActivity],
    ) -> list[OprProcessActivity]:
        await self._db.execute(
            delete(OprProcessActivity).where(
                OprProcessActivity.project_id == project_id,
                OprProcessActivity.product_id == product_id,
                OprProcessActivity.reporting_year == reporting_year,
                OprProcessActivity.reporting_month == reporting_month,
            )
        )
        for row in rows:
            self._db.add(row)
        await self._db.flush()
        return await self.list_process_activities(
            project_id, product_id, reporting_year, reporting_month
        )

    async def list_opr_workplace_contacts_for_tier0_export(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprWorkplaceContact]:
        q = (
            select(OprWorkplaceContact)
            .where(
                OprWorkplaceContact.project_id == project_id,
                OprWorkplaceContact.product_id == product_id,
                OprWorkplaceContact.reporting_year == reporting_year,
                OprWorkplaceContact.reporting_month == reporting_month,
                or_(
                    OprWorkplaceContact.product_variant_id.is_(None),
                    OprWorkplaceContact.product_variant_id == product_variant_id,
                ),
            )
            .options(joinedload(OprWorkplaceContact.workplace))
            .order_by(OprWorkplaceContact.id)
        )
        r = await self._db.execute(q)
        return list(r.unique().scalars().all())

    async def list_opr_material_infos_for_tier0_export(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprMaterialInfo]:
        q = (
            select(OprMaterialInfo)
            .where(
                OprMaterialInfo.project_id == project_id,
                OprMaterialInfo.reporting_year == reporting_year,
                OprMaterialInfo.reporting_month == reporting_month,
                or_(
                    OprMaterialInfo.product_variant_id.is_(None),
                    OprMaterialInfo.product_variant_id == product_variant_id,
                ),
            )
            .order_by(OprMaterialInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_input_minerals_for_tier0_export(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprInputMineral]:
        q = (
            select(OprInputMineral)
            .where(
                OprInputMineral.project_id == project_id,
                OprInputMineral.reporting_year == reporting_year,
                OprInputMineral.reporting_month == reporting_month,
                or_(
                    OprInputMineral.product_variant_id.is_(None),
                    OprInputMineral.product_variant_id == product_variant_id,
                ),
            )
            .order_by(OprInputMineral.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_energy_infos_for_tier0_export(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprEnergyInfo]:
        q = (
            select(OprEnergyInfo)
            .where(
                OprEnergyInfo.project_id == project_id,
                OprEnergyInfo.reporting_year == reporting_year,
                OprEnergyInfo.reporting_month == reporting_month,
                or_(
                    OprEnergyInfo.product_variant_id.is_(None),
                    OprEnergyInfo.product_variant_id == product_variant_id,
                ),
            )
            .order_by(OprEnergyInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_production_infos_for_tier0_export(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprProductionInfo]:
        q = (
            select(OprProductionInfo)
            .where(
                OprProductionInfo.project_id == project_id,
                OprProductionInfo.reporting_year == reporting_year,
                OprProductionInfo.reporting_month == reporting_month,
                or_(
                    OprProductionInfo.product_variant_id.is_(None),
                    OprProductionInfo.product_variant_id == product_variant_id,
                ),
            )
            .options(joinedload(OprProductionInfo.workplace))
            .order_by(OprProductionInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.unique().scalars().all())

    async def list_opr_transport_infos_for_tier0_export(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[OprTransportInfo]:
        q = (
            select(OprTransportInfo)
            .where(
                OprTransportInfo.project_id == project_id,
                OprTransportInfo.reporting_year == reporting_year,
                OprTransportInfo.reporting_month == reporting_month,
                or_(
                    OprTransportInfo.product_variant_id.is_(None),
                    OprTransportInfo.product_variant_id == product_variant_id,
                ),
            )
            .order_by(OprTransportInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def delete_opr_workplace_contacts_tier0_scope(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprWorkplaceContact).where(
                OprWorkplaceContact.project_id == project_id,
                OprWorkplaceContact.product_id == product_id,
                OprWorkplaceContact.reporting_year == reporting_year,
                OprWorkplaceContact.reporting_month == reporting_month,
                or_(
                    OprWorkplaceContact.product_variant_id.is_(None),
                    OprWorkplaceContact.product_variant_id == product_variant_id,
                ),
            )
        )

    async def delete_opr_material_infos_tier0_scope(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprMaterialInfo).where(
                OprMaterialInfo.project_id == project_id,
                OprMaterialInfo.reporting_year == reporting_year,
                OprMaterialInfo.reporting_month == reporting_month,
                or_(
                    OprMaterialInfo.product_variant_id.is_(None),
                    OprMaterialInfo.product_variant_id == product_variant_id,
                ),
            )
        )

    async def delete_opr_input_minerals_tier0_scope(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprInputMineral).where(
                OprInputMineral.project_id == project_id,
                OprInputMineral.reporting_year == reporting_year,
                OprInputMineral.reporting_month == reporting_month,
                or_(
                    OprInputMineral.product_variant_id.is_(None),
                    OprInputMineral.product_variant_id == product_variant_id,
                ),
            )
        )

    async def delete_opr_energy_infos_tier0_scope(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprEnergyInfo).where(
                OprEnergyInfo.project_id == project_id,
                OprEnergyInfo.reporting_year == reporting_year,
                OprEnergyInfo.reporting_month == reporting_month,
                or_(
                    OprEnergyInfo.product_variant_id.is_(None),
                    OprEnergyInfo.product_variant_id == product_variant_id,
                ),
            )
        )

    async def delete_opr_production_infos_tier0_scope(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprProductionInfo).where(
                OprProductionInfo.project_id == project_id,
                OprProductionInfo.reporting_year == reporting_year,
                OprProductionInfo.reporting_month == reporting_month,
                or_(
                    OprProductionInfo.product_variant_id.is_(None),
                    OprProductionInfo.product_variant_id == product_variant_id,
                ),
            )
        )

    async def delete_opr_transport_infos_tier0_scope(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> None:
        await self._db.execute(
            delete(OprTransportInfo).where(
                OprTransportInfo.project_id == project_id,
                OprTransportInfo.reporting_year == reporting_year,
                OprTransportInfo.reporting_month == reporting_month,
                or_(
                    OprTransportInfo.product_variant_id.is_(None),
                    OprTransportInfo.product_variant_id == product_variant_id,
                ),
            )
        )

    async def tier0_scope_has_any_activity_row(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> bool:
        """Tier0 자재·에너지·생산·운송 중 한 테이블이라도 해당 월·세부제품 스코프에 행이 있으면 True."""
        pv_or = or_(
            OprMaterialInfo.product_variant_id.is_(None),
            OprMaterialInfo.product_variant_id == product_variant_id,
        )
        qm = (
            select(func.count())
            .select_from(OprMaterialInfo)
            .where(
                OprMaterialInfo.project_id == project_id,
                OprMaterialInfo.reporting_year == reporting_year,
                OprMaterialInfo.reporting_month == reporting_month,
                pv_or,
            )
        )
        if int((await self._db.execute(qm)).scalar_one() or 0) > 0:
            return True
        qe = (
            select(func.count())
            .select_from(OprEnergyInfo)
            .where(
                OprEnergyInfo.project_id == project_id,
                OprEnergyInfo.reporting_year == reporting_year,
                OprEnergyInfo.reporting_month == reporting_month,
                or_(
                    OprEnergyInfo.product_variant_id.is_(None),
                    OprEnergyInfo.product_variant_id == product_variant_id,
                ),
            )
        )
        if int((await self._db.execute(qe)).scalar_one() or 0) > 0:
            return True
        qp = (
            select(func.count())
            .select_from(OprProductionInfo)
            .where(
                OprProductionInfo.project_id == project_id,
                OprProductionInfo.reporting_year == reporting_year,
                OprProductionInfo.reporting_month == reporting_month,
                or_(
                    OprProductionInfo.product_variant_id.is_(None),
                    OprProductionInfo.product_variant_id == product_variant_id,
                ),
            )
        )
        if int((await self._db.execute(qp)).scalar_one() or 0) > 0:
            return True
        qt = (
            select(func.count())
            .select_from(OprTransportInfo)
            .where(
                OprTransportInfo.project_id == project_id,
                OprTransportInfo.reporting_year == reporting_year,
                OprTransportInfo.reporting_month == reporting_month,
                or_(
                    OprTransportInfo.product_variant_id.is_(None),
                    OprTransportInfo.product_variant_id == product_variant_id,
                ),
            )
        )
        return int((await self._db.execute(qt)).scalar_one() or 0) > 0

    async def count_supplier_submissions_for_nodes(
        self,
        supply_chain_node_ids: list[int],
        reporting_year: int,
        reporting_month: int,
        done_statuses: frozenset[str],
    ) -> tuple[int, int]:
        """
        승인된 협력사 노드별 (연·월) 제출 건수.
        반환: (done_statuses에 해당하는 노드 수, 노드 총수).
        """
        total = len(supply_chain_node_ids)
        if total == 0:
            return 0, 0
        q = select(SupDataSubmission).where(
            SupDataSubmission.supply_chain_node_id.in_(supply_chain_node_ids),
            SupDataSubmission.reporting_year == reporting_year,
            SupDataSubmission.reporting_month == reporting_month,
        )
        r = await self._db.execute(q)
        rows = list(r.scalars().all())
        by_node = {s.supply_chain_node_id: s for s in rows}
        submitted = 0
        for nid in supply_chain_node_ids:
            sub = by_node.get(nid)
            if sub is not None and (sub.status or "") in done_statuses:
                submitted += 1
        return submitted, total
