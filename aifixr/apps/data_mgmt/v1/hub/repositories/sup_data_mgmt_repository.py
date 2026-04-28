"""
협력사(SUP) 데이터 관리 — 규칙 기반 CRUD·조회.
supply_chain 노드 + data_mgmt sup_* 테이블.
"""
from __future__ import annotations

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases import (
    SupCompanyOrg,
    SupContact,
    SupDataSubmission,
    SupDeliveredProduct,
    SupEnergyInfo,
    SupMaterialInfo,
    SupMonthlyDataState,
    SupTransportInfo,
    SupWorkplace,
)
from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType, SupSubmissionStatus
from aifixr.apps.supply_chain.v1.hub.repositories.project_supply_chain_repository import (
    ProjectSupplyChainRepository,
)
from aifixr.apps.supply_chain.v1.models.bases import (
    Product,
    ProductVariant,
    Project,
    ProjectProduct,
    Supplier,
    SupplyChainNode,
)
from aifixr.apps.supply_chain.v1.models.enums import PartnerTier


class SupDataMgmtRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_project(self, project_id: int) -> Project | None:
        q = select(Project).where(Project.id == project_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_product(self, product_id: int) -> Product | None:
        q = select(Product).where(Product.id == product_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def project_has_product(self, project_id: int, product_id: int) -> bool:
        q = select(ProjectProduct.id).where(
            ProjectProduct.project_id == project_id,
            ProjectProduct.product_id == product_id,
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None

    async def get_supplier(self, supplier_id: int) -> Supplier | None:
        q = select(Supplier).where(Supplier.id == supplier_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_nodes_for_product_subproducts(
        self,
        project_id: int,
        product_id: int,
    ) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .join(ProductVariant, ProductVariant.id == SupplyChainNode.product_variant_id)
            .where(
                SupplyChainNode.project_id == project_id,
                ProductVariant.product_id == product_id,
            )
            .options(selectinload(SupplyChainNode.supplier))
            .order_by(SupplyChainNode.product_variant_id, SupplyChainNode.tier, SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def get_supply_chain_node_by_id(self, node_id: int) -> SupplyChainNode | None:
        q = select(SupplyChainNode).where(SupplyChainNode.id == node_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def find_node_for_supplier_on_product_variant(
        self,
        project_id: int,
        product_variant_id: int,
        supplier_id: int,
    ) -> SupplyChainNode | None:
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id == product_variant_id,
                SupplyChainNode.supplier_id == supplier_id,
            )
            .options(selectinload(SupplyChainNode.supplier))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_node_by_id(self, node_id: int) -> SupplyChainNode | None:
        q = (
            select(SupplyChainNode)
            .where(SupplyChainNode.id == node_id)
            .options(selectinload(SupplyChainNode.supplier))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_child_nodes(self, parent_node_id: int) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .where(SupplyChainNode.supply_chain_node_id == parent_node_id)
            .options(selectinload(SupplyChainNode.supplier))
            .order_by(SupplyChainNode.tier, SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_product_variants_for_project_product(
        self, project_id: int, product_id: int
    ) -> list[ProductVariant]:
        sc = ProjectSupplyChainRepository(self._db)
        return await sc.list_product_variants_for_project(project_id, product_id)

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

    async def list_company_org_scope(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
    ) -> list[SupCompanyOrg]:
        q = select(SupCompanyOrg).where(
            SupCompanyOrg.owner_type == DataOwnerType.SUP.value,
            SupCompanyOrg.tier != PartnerTier.OPR.value,
            SupCompanyOrg.project_id == project_id,
            SupCompanyOrg.product_id == product_id,
            SupCompanyOrg.supplier_id == supplier_id,
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_delivered_products(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> list[SupDeliveredProduct]:
        q = select(SupDeliveredProduct).where(
            SupDeliveredProduct.owner_type == DataOwnerType.SUP.value,
            SupDeliveredProduct.project_id == project_id,
            SupDeliveredProduct.product_id == product_id,
            SupDeliveredProduct.supplier_id == supplier_id,
            SupDeliveredProduct.reporting_year == reporting_year,
            SupDeliveredProduct.reporting_month == reporting_month,
            SupDeliveredProduct.supply_chain_node_id == supply_chain_node_id,
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_material_infos(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> list[SupMaterialInfo]:
        q = select(SupMaterialInfo).where(
            SupMaterialInfo.owner_type == DataOwnerType.SUP.value,
            SupMaterialInfo.project_id == project_id,
            SupMaterialInfo.product_id == product_id,
            SupMaterialInfo.supplier_id == supplier_id,
            SupMaterialInfo.reporting_year == reporting_year,
            SupMaterialInfo.reporting_month == reporting_month,
            SupMaterialInfo.supply_chain_node_id == supply_chain_node_id,
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_energy_infos(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> list[SupEnergyInfo]:
        q = select(SupEnergyInfo).where(
            SupEnergyInfo.owner_type == DataOwnerType.SUP.value,
            SupEnergyInfo.project_id == project_id,
            SupEnergyInfo.product_id == product_id,
            SupEnergyInfo.supplier_id == supplier_id,
            SupEnergyInfo.reporting_year == reporting_year,
            SupEnergyInfo.reporting_month == reporting_month,
            SupEnergyInfo.supply_chain_node_id == supply_chain_node_id,
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_transport_infos(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> list[SupTransportInfo]:
        q = select(SupTransportInfo).where(
            SupTransportInfo.owner_type == DataOwnerType.SUP.value,
            SupTransportInfo.project_id == project_id,
            SupTransportInfo.product_id == product_id,
            SupTransportInfo.supplier_id == supplier_id,
            SupTransportInfo.reporting_year == reporting_year,
            SupTransportInfo.reporting_month == reporting_month,
            SupTransportInfo.supply_chain_node_id == supply_chain_node_id,
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_workplaces(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        *,
        for_supply_chain_node_id: int | None = None,
    ) -> list[SupWorkplace]:
        q = select(SupWorkplace).where(
            SupWorkplace.owner_type == DataOwnerType.SUP.value,
            SupWorkplace.project_id == project_id,
            SupWorkplace.product_id == product_id,
            SupWorkplace.supplier_id == supplier_id,
            SupWorkplace.reporting_year == reporting_year,
            SupWorkplace.reporting_month == reporting_month,
        )
        if for_supply_chain_node_id is not None:
            q = q.where(
                or_(
                    SupWorkplace.supply_chain_node_id.is_(None),
                    SupWorkplace.supply_chain_node_id == for_supply_chain_node_id,
                )
            )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_contacts(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        *,
        for_supply_chain_node_id: int | None = None,
    ) -> list[SupContact]:
        q = select(SupContact).where(
            SupContact.owner_type == DataOwnerType.SUP.value,
            SupContact.project_id == project_id,
            SupContact.product_id == product_id,
            SupContact.supplier_id == supplier_id,
            SupContact.reporting_year == reporting_year,
            SupContact.reporting_month == reporting_month,
        )
        if for_supply_chain_node_id is not None:
            q = q.where(
                or_(
                    SupContact.supply_chain_node_id.is_(None),
                    SupContact.supply_chain_node_id == for_supply_chain_node_id,
                )
            )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def get_sup_workplace_for_activity_ref(
        self,
        workplace_id: int,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
        tier: int,
    ) -> SupWorkplace | None:
        """명세 행이 참조할 수 있는 사업장 마스터(동일 스코프·연월·차수, 전역 또는 현재 노드)."""
        q = select(SupWorkplace).where(
            SupWorkplace.id == workplace_id,
            SupWorkplace.owner_type == DataOwnerType.SUP.value,
            SupWorkplace.project_id == project_id,
            SupWorkplace.product_id == product_id,
            SupWorkplace.supplier_id == supplier_id,
            SupWorkplace.reporting_year == reporting_year,
            SupWorkplace.reporting_month == reporting_month,
            SupWorkplace.tier == tier,
            or_(
                SupWorkplace.supply_chain_node_id.is_(None),
                SupWorkplace.supply_chain_node_id == supply_chain_node_id,
            ),
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_sup_contact_for_activity_ref(
        self,
        contact_id: int,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
        tier: int,
    ) -> SupContact | None:
        """명세 행이 참조할 수 있는 담당자 마스터(동일 스코프·연월·차수, 전역 또는 현재 노드)."""
        q = select(SupContact).where(
            SupContact.id == contact_id,
            SupContact.owner_type == DataOwnerType.SUP.value,
            SupContact.project_id == project_id,
            SupContact.product_id == product_id,
            SupContact.supplier_id == supplier_id,
            SupContact.reporting_year == reporting_year,
            SupContact.reporting_month == reporting_month,
            SupContact.tier == tier,
            or_(
                SupContact.supply_chain_node_id.is_(None),
                SupContact.supply_chain_node_id == supply_chain_node_id,
            ),
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_nodes_for_supplier(self, supplier_id: int) -> list[SupplyChainNode]:
        q = (
            select(SupplyChainNode)
            .where(SupplyChainNode.supplier_id == supplier_id)
            .options(
                selectinload(SupplyChainNode.supplier),
                selectinload(SupplyChainNode.project),
                selectinload(SupplyChainNode.product_variant).selectinload(
                    ProductVariant.product
                ),
            )
            .order_by(SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def delete_delivered_products_scope(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> None:
        await self._db.execute(
            delete(SupDeliveredProduct).where(
                SupDeliveredProduct.owner_type == DataOwnerType.SUP.value,
                SupDeliveredProduct.project_id == project_id,
                SupDeliveredProduct.product_id == product_id,
                SupDeliveredProduct.supplier_id == supplier_id,
                SupDeliveredProduct.reporting_year == reporting_year,
                SupDeliveredProduct.reporting_month == reporting_month,
                SupDeliveredProduct.supply_chain_node_id == supply_chain_node_id,
            )
        )

    async def delete_material_infos_scope(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> None:
        await self._db.execute(
            delete(SupMaterialInfo).where(
                SupMaterialInfo.owner_type == DataOwnerType.SUP.value,
                SupMaterialInfo.project_id == project_id,
                SupMaterialInfo.product_id == product_id,
                SupMaterialInfo.supplier_id == supplier_id,
                SupMaterialInfo.reporting_year == reporting_year,
                SupMaterialInfo.reporting_month == reporting_month,
                SupMaterialInfo.supply_chain_node_id == supply_chain_node_id,
            )
        )

    async def delete_energy_infos_scope(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> None:
        await self._db.execute(
            delete(SupEnergyInfo).where(
                SupEnergyInfo.owner_type == DataOwnerType.SUP.value,
                SupEnergyInfo.project_id == project_id,
                SupEnergyInfo.product_id == product_id,
                SupEnergyInfo.supplier_id == supplier_id,
                SupEnergyInfo.reporting_year == reporting_year,
                SupEnergyInfo.reporting_month == reporting_month,
                SupEnergyInfo.supply_chain_node_id == supply_chain_node_id,
            )
        )

    async def delete_transport_infos_scope(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        supply_chain_node_id: int,
    ) -> None:
        await self._db.execute(
            delete(SupTransportInfo).where(
                SupTransportInfo.owner_type == DataOwnerType.SUP.value,
                SupTransportInfo.project_id == project_id,
                SupTransportInfo.product_id == product_id,
                SupTransportInfo.supplier_id == supplier_id,
                SupTransportInfo.reporting_year == reporting_year,
                SupTransportInfo.reporting_month == reporting_month,
                SupTransportInfo.supply_chain_node_id == supply_chain_node_id,
            )
        )

    async def add_delivered_product(self, row: SupDeliveredProduct) -> SupDeliveredProduct:
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def ensure_submission_after_save(
        self,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        supply_chain_node_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> SupDataSubmission:
        """저장 성공 후 제출 행 보장. 전송 완료(submitted/approved)는 덮어쓰지 않음."""
        row = await self.get_submission_for_node(
            supply_chain_node_id, reporting_year, reporting_month
        )
        if row is None:
            row = SupDataSubmission(
                project_id=project_id,
                product_id=product_id,
                supplier_id=supplier_id,
                supply_chain_node_id=supply_chain_node_id,
                reporting_year=reporting_year,
                reporting_month=reporting_month,
                status=SupSubmissionStatus.DRAFT.value,
            )
            self._db.add(row)
            await self._db.flush()
            await self._db.refresh(row)
            return row
        if row.status not in (
            SupSubmissionStatus.SUBMITTED.value,
            SupSubmissionStatus.APPROVED.value,
        ):
            row.status = SupSubmissionStatus.DRAFT.value
        await self._db.flush()
        return row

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

    async def upsert_sup_monthly_state(self, state: SupMonthlyDataState) -> SupMonthlyDataState:
        existing = await self.get_sup_monthly_state(
            state.supply_chain_node_id,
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

    async def mark_submission_submitted(
        self,
        submission: SupDataSubmission,
    ) -> SupDataSubmission:
        from datetime import datetime, timezone

        submission.status = SupSubmissionStatus.SUBMITTED.value
        submission.submitted_at = datetime.now(timezone.utc)
        await self._db.flush()
        await self._db.refresh(submission)
        return submission
