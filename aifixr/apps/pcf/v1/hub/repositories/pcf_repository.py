from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.data_mgmt.v1.models.bases import (
    DmDataRequest,
    DmDataRequestTarget,
    OprEnergyInfo,
    OprInputMineral,
    OprMaterialInfo,
    OprProductionInfo,
    OprTransportInfo,
    SupDataSubmission,
    SupDeliveredProduct,
    SupEnergyInfo,
    SupMaterialInfo,
    SupMonthlyDataState,
    SupTransportInfo,
)
from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType, OprOutlierReviewPhase, SupSubmissionStatus
from aifixr.apps.iam.v1.models.bases.sup_profile import IamSupplierProfile
from aifixr.apps.pcf.v1.models.bases import (
    PcfCalculationRun,
    PcfLogisticsSegmentResult,
    PcfProductResult,
    PcfUpstreamShare,
)
from aifixr.apps.pcf.v1.models.enums import PcfCalcRunKind, PcfCalcRunStatus, PcfShareStatus
from aifixr.apps.pcf.v1.models.enums.pcf_run_status import PcfRunStatus
from aifixr.apps.supply_chain.v1.models.bases import (
    Product,
    ProductVariant,
    ProjectProduct,
    Supplier,
    SupplyChainNode,
)


class PcfRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def project_has_product(self, project_id: int, product_id: int) -> bool:
        q = select(ProjectProduct.id).where(
            ProjectProduct.project_id == project_id,
            ProjectProduct.product_id == product_id,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None

    async def get_product_variant(self, product_variant_id: int) -> ProductVariant | None:
        q = select(ProductVariant).where(ProductVariant.id == product_variant_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product_variant_with_bom(self, product_variant_id: int) -> ProductVariant | None:
        q = (
            select(ProductVariant)
            .where(ProductVariant.id == product_variant_id)
            .options(selectinload(ProductVariant.bom), selectinload(ProductVariant.product))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def assert_product_variant_belongs_to_product(
        self, product_variant_id: int, product_id: int
    ) -> bool:
        sp = await self.get_product_variant(product_variant_id)
        return sp is not None and sp.product_id == product_id

    def list_tier1_nodes(self, nodes: list[SupplyChainNode]) -> list[SupplyChainNode]:
        return [n for n in nodes if n.tier == 1 and n.supply_chain_node_id is None]

    async def list_nodes_for_product_variant(
        self, project_id: int, product_variant_id: int
    ) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id == product_variant_id,
            )
            .options(selectinload(SupplyChainNode.supplier))
            .order_by(SupplyChainNode.tier, SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def supplier_ids_for_user_project(
        self,
        project_id: int,
        actor_supplier_id: int | None,
        actor_user_id: int | None,
    ) -> set[int]:
        """협력사 1:N: 액터의 supplier_id + 해당 프로젝트 sup_profiles의 모든 supplier_id."""
        ids: set[int] = set()
        if actor_supplier_id is not None:
            ids.add(int(actor_supplier_id))
        if actor_user_id is None:
            return ids
        q = select(IamSupplierProfile.supplier_id).where(
            IamSupplierProfile.user_id == actor_user_id,
            IamSupplierProfile.project_id == project_id,
        )
        r = await self._db.execute(q)
        for sid in r.scalars().all():
            ids.add(int(sid))
        return ids

    async def resolve_node_for_supplier_subject(
        self,
        project_id: int,
        product_variant_id: int | None,
        supplier_id: int,
        preferred_supply_chain_node_id: int | None = None,
        actor_user_id: int | None = None,
    ) -> SupplyChainNode | None:
        """동일 협력사가 같은 세부제품에 노드가 둘 이상(복수 초대)일 때 대표 노드 결정.

        - ``preferred_supply_chain_node_id``: 협력사 프로젝트 상세의 ``my_supply_chain_node_id`` 등으로 지정
          (지정 시 쿼리 ``product_variant_id``는 조회에 쓰이지 않음 — 공급망 모식도·노드 ID 기준)
        - 미지정 시 ``product_variant_id`` 필수 — tier가 큰(하류) 노드를 우선 — 동일 차수면 id 내림차순 1건
        - ``actor_user_id``: 노드 ID 지정 시 **프로젝트별 sup_profiles**로 노드 소유 supplier_id 검증(노드 우선·JWT supplier_id 오판 방지)
        """
        if preferred_supply_chain_node_id is not None:
            q = (
                select(SupplyChainNode)
                .where(SupplyChainNode.id == preferred_supply_chain_node_id)
                .options(selectinload(SupplyChainNode.supplier))
            )
            r = await self._db.execute(q)
            n = r.scalar_one_or_none()
            if n is None or n.project_id != project_id:
                return None
            # 노드 ID 우선: 공급망 트리와 동일하게, 이 프로젝트에서 사용자에게 연결된 supplier_id 집합에
            # 노드의 supplier_id가 있으면 허용(JWT의 supplier_id만으로 막지 않음).
            if actor_user_id is not None:
                by_profiles = await self.supplier_ids_for_user_project(
                    project_id, None, actor_user_id
                )
                if by_profiles:
                    if n.supplier_id not in by_profiles:
                        return None
                    return n
            allowed = await self.supplier_ids_for_user_project(
                project_id, supplier_id, actor_user_id
            )
            if not allowed or n.supplier_id not in allowed:
                return None
            return n

        allowed = await self.supplier_ids_for_user_project(
            project_id, supplier_id, actor_user_id
        )
        if not allowed:
            return None
        if product_variant_id is None:
            return None
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id == product_variant_id,
                SupplyChainNode.supplier_id.in_(allowed),
            )
            .options(selectinload(SupplyChainNode.supplier))
            .order_by(SupplyChainNode.tier.desc().nulls_last(), SupplyChainNode.id.desc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def find_node_for_supplier(
        self, project_id: int, product_variant_id: int, supplier_id: int
    ) -> SupplyChainNode | None:
        return await self.resolve_node_for_supplier_subject(
            project_id, product_variant_id, supplier_id, preferred_supply_chain_node_id=None
        )

    async def list_child_nodes(self, parent_node_id: int) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .where(SupplyChainNode.supply_chain_node_id == parent_node_id)
            .options(selectinload(SupplyChainNode.supplier))
            .order_by(SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def get_submission_for_node(
        self,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupDataSubmission | None:
        q = select(SupDataSubmission).where(
            SupDataSubmission.supply_chain_node_id == supply_chain_node_id,
            SupDataSubmission.reporting_year == reporting_year,
            SupDataSubmission.reporting_month == reporting_month,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_sup_monthly_state(
        self,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupMonthlyDataState | None:
        q = select(SupMonthlyDataState).where(
            SupMonthlyDataState.supply_chain_node_id == supply_chain_node_id,
            SupMonthlyDataState.reporting_year == reporting_year,
            SupMonthlyDataState.reporting_month == reporting_month,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    @staticmethod
    def is_supplier_pcf_input_ready(state: SupMonthlyDataState | None) -> bool:
        if state is None:
            return False
        return state.outlier_review_phase == OprOutlierReviewPhase.AFTER_OUTLIER.value

    async def mark_sup_submission_submitted_after_transfer(
        self,
        *,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupDataSubmission | None:
        from datetime import datetime, timezone

        s = await self.get_submission_for_node(
            supply_chain_node_id, reporting_year, reporting_month
        )
        if s is None:
            return None
        s.status = SupSubmissionStatus.SUBMITTED.value
        s.submitted_at = datetime.now(timezone.utc)
        await self._db.flush()
        await self._db.refresh(s)
        return s

    async def get_upstream_share(
        self,
        child_supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> PcfUpstreamShare | None:
        q = select(PcfUpstreamShare).where(
            PcfUpstreamShare.child_supply_chain_node_id == child_supply_chain_node_id,
            PcfUpstreamShare.reporting_year == reporting_year,
            PcfUpstreamShare.reporting_month == reporting_month,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def count_pending_direct_requests_for_target_node(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        target_supply_chain_node_id: int,
    ) -> int:
        q = (
            select(func.count(DmDataRequestTarget.id))
            .select_from(DmDataRequestTarget)
            .join(DmDataRequest, DmDataRequest.id == DmDataRequestTarget.data_request_id)
            .where(
                DmDataRequest.project_id == project_id,
                DmDataRequest.product_id == product_id,
                DmDataRequest.product_variant_id == product_variant_id,
                DmDataRequest.reporting_year == reporting_year,
                DmDataRequest.reporting_month == reporting_month,
                DmDataRequest.request_mode == "direct",
                DmDataRequest.status == "requested",
                DmDataRequestTarget.target_supply_chain_node_id == target_supply_chain_node_id,
                DmDataRequestTarget.status == "requested",
            )
        )
        r = await self._db.execute(q)
        return int(r.scalar_one() or 0)

    async def upsert_upstream_share_shared(
        self,
        *,
        child_node: SupplyChainNode,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        submission_id: int | None,
    ) -> PcfUpstreamShare:
        row = await self.get_upstream_share(
            child_node.id, reporting_year, reporting_month
        )
        parent_id = child_node.supply_chain_node_id
        if row is None:
            from datetime import datetime, timezone

            row = PcfUpstreamShare(
                child_supply_chain_node_id=child_node.id,
                parent_supply_chain_node_id=parent_id,
                project_id=project_id,
                product_id=product_id,
                product_variant_id=product_variant_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                status=PcfShareStatus.SHARED.value,
                shared_at=datetime.now(timezone.utc),
                sup_data_submission_id=submission_id,
            )
            self._db.add(row)
        else:
            from datetime import datetime, timezone

            row.status = PcfShareStatus.SHARED.value
            row.shared_at = datetime.now(timezone.utc)
            row.parent_supply_chain_node_id = parent_id
            row.sup_data_submission_id = submission_id
        await self._db.flush()
        return row

    async def list_calculation_runs(
        self,
        *,
        project_id: int,
        product_id: int | None = None,
        product_variant_id: int | None = None,
        reporting_year: int | None = None,
        reporting_month: int | None = None,
        subject_supply_chain_node_id: int | None = None,
        # True면 원청 ESG 실행만(subject 노드 없음). 협력사 노드 rollup 행은 제외.
        only_opr_executed_runs: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PcfCalculationRun]:
        q = select(PcfCalculationRun).where(PcfCalculationRun.project_id == project_id)
        if product_id is not None:
            q = q.where(PcfCalculationRun.product_id == product_id)
        if product_variant_id is not None:
            q = q.where(PcfCalculationRun.product_variant_id == product_variant_id)
        if reporting_year is not None:
            q = q.where(PcfCalculationRun.reporting_year == reporting_year)
        if reporting_month is not None:
            q = q.where(PcfCalculationRun.reporting_month == reporting_month)
        if subject_supply_chain_node_id is not None:
            q = q.where(
                PcfCalculationRun.subject_supply_chain_node_id == subject_supply_chain_node_id
            )
        elif only_opr_executed_runs:
            q = q.where(PcfCalculationRun.subject_supply_chain_node_id.is_(None))
        q = q.order_by(PcfCalculationRun.id.desc()).limit(limit).offset(offset)
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def get_first_product_result_for_run(self, run_id: int) -> PcfProductResult | None:
        q = (
            select(PcfProductResult)
            .where(PcfProductResult.pcf_calculation_run_id == run_id)
            .options(selectinload(PcfProductResult.scope_emissions))
            .order_by(PcfProductResult.id.asc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_run(self, run_id: int) -> PcfCalculationRun | None:
        q = (
            select(PcfCalculationRun)
            .where(PcfCalculationRun.id == run_id)
            .options(
                selectinload(PcfCalculationRun.product_results).selectinload(
                    PcfProductResult.scope_emissions
                ),
            )
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product_result_with_scopes(self, result_id: int) -> PcfProductResult | None:
        q = (
            select(PcfProductResult)
            .where(PcfProductResult.id == result_id)
            .options(selectinload(PcfProductResult.scope_emissions))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def latest_product_result_for_node_with_scopes(
        self,
        *,
        project_id: int,
        product_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> PcfProductResult | None:
        q = (
            select(PcfProductResult)
            .where(
                PcfProductResult.project_id == project_id,
                PcfProductResult.product_id == product_id,
                PcfProductResult.owner_type == DataOwnerType.SUP.value,
                PcfProductResult.supply_chain_node_id == supply_chain_node_id,
                PcfProductResult.reporting_year == reporting_year,
                PcfProductResult.reporting_month == reporting_month,
                PcfProductResult.superseded_by_id.is_(None),
            )
            .options(selectinload(PcfProductResult.scope_emissions))
            .order_by(PcfProductResult.id.desc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product(self, product_id: int) -> Product | None:
        q = select(Product).where(Product.id == product_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_supplier(self, supplier_id: int) -> Supplier | None:
        q = select(Supplier).where(Supplier.id == supplier_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def latest_product_result_for_node(
        self,
        *,
        project_id: int,
        product_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> PcfProductResult | None:
        q = (
            select(PcfProductResult)
            .where(
                PcfProductResult.project_id == project_id,
                PcfProductResult.product_id == product_id,
                PcfProductResult.owner_type == DataOwnerType.SUP.value,
                PcfProductResult.supply_chain_node_id == supply_chain_node_id,
                PcfProductResult.reporting_year == reporting_year,
                PcfProductResult.reporting_month == reporting_month,
                PcfProductResult.superseded_by_id.is_(None),
            )
            .order_by(PcfProductResult.id.desc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def latest_opr_aggregate_result_for_variant_month(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        result_kind: str | None = None,
    ) -> PcfProductResult | None:
        """원청 집계 행(owner=opr, supply_chain_node_id NULL). 세부제품 일치 우선, 없으면 variant NULL 폴백."""
        base_where: list = [
            PcfProductResult.project_id == project_id,
            PcfProductResult.product_id == product_id,
            PcfProductResult.owner_type == DataOwnerType.OPR.value,
            PcfProductResult.reporting_year == reporting_year,
            PcfProductResult.reporting_month == reporting_month,
            PcfProductResult.supply_chain_node_id.is_(None),
            PcfProductResult.superseded_by_id.is_(None),
        ]
        if result_kind is not None:
            base_where.append(PcfProductResult.result_kind == result_kind)
        for pv in (product_variant_id, None):
            pv_clause = (
                PcfProductResult.product_variant_id == pv
                if pv is not None
                else PcfProductResult.product_variant_id.is_(None)
            )
            q = (
                select(PcfProductResult)
                .where(*base_where, pv_clause)
                .order_by(PcfProductResult.id.desc())
                .limit(1)
            )
            r = await self._db.execute(q)
            row = r.scalar_one_or_none()
            if row is not None:
                return row
        return None

    async def latest_product_result_for_node_by_kind(
        self,
        *,
        project_id: int,
        product_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
        result_kind: str,
    ) -> PcfProductResult | None:
        q = (
            select(PcfProductResult)
            .where(
                PcfProductResult.project_id == project_id,
                PcfProductResult.product_id == product_id,
                PcfProductResult.owner_type == DataOwnerType.SUP.value,
                PcfProductResult.supply_chain_node_id == supply_chain_node_id,
                PcfProductResult.reporting_year == reporting_year,
                PcfProductResult.reporting_month == reporting_month,
                PcfProductResult.result_kind == result_kind,
                PcfProductResult.superseded_by_id.is_(None),
            )
            .order_by(PcfProductResult.id.desc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_supply_chain_node_by_id(self, node_id: int) -> SupplyChainNode | None:
        q = select(SupplyChainNode).where(SupplyChainNode.id == node_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_sup_transport_legs_for_node_month(
        self,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[SupTransportInfo]:
        q = (
            select(SupTransportInfo)
            .where(
                SupTransportInfo.owner_type == DataOwnerType.SUP.value,
                SupTransportInfo.project_id == project_id,
                SupTransportInfo.product_id == product_id,
                SupTransportInfo.supplier_id == supplier_id,
                SupTransportInfo.supply_chain_node_id == supply_chain_node_id,
                SupTransportInfo.reporting_year == reporting_year,
                SupTransportInfo.reporting_month == reporting_month,
            )
            .order_by(SupTransportInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_transport_legs_for_month(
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
                OprTransportInfo.product_variant_id == product_variant_id,
                OprTransportInfo.reporting_year == reporting_year,
                OprTransportInfo.reporting_month == reporting_month,
            )
            .order_by(OprTransportInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_material_rows_for_month(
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
                OprMaterialInfo.product_variant_id == product_variant_id,
                OprMaterialInfo.reporting_year == reporting_year,
                OprMaterialInfo.reporting_month == reporting_month,
            )
            .order_by(OprMaterialInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_energy_rows_for_month(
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
                OprEnergyInfo.product_variant_id == product_variant_id,
                OprEnergyInfo.reporting_year == reporting_year,
                OprEnergyInfo.reporting_month == reporting_month,
            )
            .order_by(OprEnergyInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_input_mineral_rows_for_month(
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
                OprInputMineral.product_variant_id == product_variant_id,
                OprInputMineral.reporting_year == reporting_year,
                OprInputMineral.reporting_month == reporting_month,
            )
            .order_by(OprInputMineral.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_opr_production_rows_for_month(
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
                OprProductionInfo.product_variant_id == product_variant_id,
                OprProductionInfo.reporting_year == reporting_year,
                OprProductionInfo.reporting_month == reporting_month,
            )
            .order_by(OprProductionInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_sup_material_rows_for_node_month(
        self,
        *,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[SupMaterialInfo]:
        q = (
            select(SupMaterialInfo)
            .where(
                SupMaterialInfo.owner_type == DataOwnerType.SUP.value,
                SupMaterialInfo.supply_chain_node_id == supply_chain_node_id,
                SupMaterialInfo.reporting_year == reporting_year,
                SupMaterialInfo.reporting_month == reporting_month,
            )
            .order_by(SupMaterialInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_sup_energy_rows_for_node_month(
        self,
        *,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[SupEnergyInfo]:
        q = (
            select(SupEnergyInfo)
            .where(
                SupEnergyInfo.owner_type == DataOwnerType.SUP.value,
                SupEnergyInfo.supply_chain_node_id == supply_chain_node_id,
                SupEnergyInfo.reporting_year == reporting_year,
                SupEnergyInfo.reporting_month == reporting_month,
            )
            .order_by(SupEnergyInfo.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def get_primary_delivered_product_for_node_month(
        self,
        *,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupDeliveredProduct | None:
        q = (
            select(SupDeliveredProduct)
            .where(
                SupDeliveredProduct.supply_chain_node_id == supply_chain_node_id,
                SupDeliveredProduct.reporting_year == reporting_year,
                SupDeliveredProduct.reporting_month == reporting_month,
            )
            .order_by(SupDeliveredProduct.id.asc())
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def upsert_logistics_segment_result_sup(
        self,
        *,
        sup_transport_info_id: int,
        reporting_year: int,
        reporting_month: int,
        pcf_calculation_run_id: int,
        co2e_kg: float,
        distance_km: float | None,
        cargo_tonnes: float | None,
        co2e_calculation_method: str | None,
        data_source: str,
        raw_response_json: str | None,
    ) -> None:
        ins = pg_insert(PcfLogisticsSegmentResult).values(
            sup_transport_info_id=sup_transport_info_id,
            opr_transport_info_id=None,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            pcf_calculation_run_id=pcf_calculation_run_id,
            co2e_kg=co2e_kg,
            distance_km=distance_km,
            cargo_tonnes=cargo_tonnes,
            co2e_calculation_method=co2e_calculation_method,
            data_source=data_source,
            external_error=None,
            raw_response_json=raw_response_json,
        )
        stmt = ins.on_conflict_do_update(
            index_elements=["sup_transport_info_id", "reporting_year", "reporting_month"],
            index_where=text("sup_transport_info_id IS NOT NULL"),
            set_={
                "pcf_calculation_run_id": ins.excluded.pcf_calculation_run_id,
                "co2e_kg": ins.excluded.co2e_kg,
                "distance_km": ins.excluded.distance_km,
                "cargo_tonnes": ins.excluded.cargo_tonnes,
                "co2e_calculation_method": ins.excluded.co2e_calculation_method,
                "data_source": ins.excluded.data_source,
                "external_error": ins.excluded.external_error,
                "raw_response_json": ins.excluded.raw_response_json,
                "updated_at": func.now(),
            },
        )
        await self._db.execute(stmt)

    async def upsert_logistics_segment_result_opr(
        self,
        *,
        opr_transport_info_id: int,
        reporting_year: int,
        reporting_month: int,
        pcf_calculation_run_id: int,
        co2e_kg: float,
        distance_km: float | None,
        cargo_tonnes: float | None,
        co2e_calculation_method: str | None,
        data_source: str,
        raw_response_json: str | None,
    ) -> None:
        ins = pg_insert(PcfLogisticsSegmentResult).values(
            sup_transport_info_id=None,
            opr_transport_info_id=opr_transport_info_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            pcf_calculation_run_id=pcf_calculation_run_id,
            co2e_kg=co2e_kg,
            distance_km=distance_km,
            cargo_tonnes=cargo_tonnes,
            co2e_calculation_method=co2e_calculation_method,
            data_source=data_source,
            external_error=None,
            raw_response_json=raw_response_json,
        )
        stmt = ins.on_conflict_do_update(
            index_elements=["opr_transport_info_id", "reporting_year", "reporting_month"],
            index_where=text("opr_transport_info_id IS NOT NULL"),
            set_={
                "pcf_calculation_run_id": ins.excluded.pcf_calculation_run_id,
                "co2e_kg": ins.excluded.co2e_kg,
                "distance_km": ins.excluded.distance_km,
                "cargo_tonnes": ins.excluded.cargo_tonnes,
                "co2e_calculation_method": ins.excluded.co2e_calculation_method,
                "data_source": ins.excluded.data_source,
                "external_error": ins.excluded.external_error,
                "raw_response_json": ins.excluded.raw_response_json,
                "updated_at": func.now(),
            },
        )
        await self._db.execute(stmt)

    async def list_logistics_segment_results_with_legs(
        self,
        *,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> list[tuple[PcfLogisticsSegmentResult, SupTransportInfo]]:
        q = (
            select(PcfLogisticsSegmentResult, SupTransportInfo)
            .join(
                SupTransportInfo,
                SupTransportInfo.id == PcfLogisticsSegmentResult.sup_transport_info_id,
            )
            .where(
                SupTransportInfo.supply_chain_node_id == supply_chain_node_id,
                PcfLogisticsSegmentResult.reporting_year == reporting_year,
                PcfLogisticsSegmentResult.reporting_month == reporting_month,
            )
            .order_by(PcfLogisticsSegmentResult.id)
        )
        r = await self._db.execute(q)
        return list(r.all())

    @staticmethod
    def is_submitted(s: SupDataSubmission | None) -> bool:
        if s is None:
            return False
        return s.status in (
            SupSubmissionStatus.SUBMITTED.value,
            SupSubmissionStatus.APPROVED.value,
        )

    @staticmethod
    def is_tier1_upstream_shared_to_opr(share: PcfUpstreamShare | None) -> bool:
        """1차 노드가 원청으로 전송 완료했는지(parent 노드 NULL + SHARED)."""
        if share is None:
            return False
        return (
            share.status == PcfShareStatus.SHARED.value
            and share.parent_supply_chain_node_id is None
        )
