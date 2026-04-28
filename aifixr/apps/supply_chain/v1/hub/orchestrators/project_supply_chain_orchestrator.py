"""
프로젝트/공급망 관리 오케스트레이터.
라우터 → 오케스트레이터 → 서비스(spokes). DB 세션은 라우터에서 주입.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.models.transfers.project_supply_chain import (
    AddTier1SupplierRequest,
    AddTier1SupplierResponse,
    BomBrief,
    BranchBrief,
    CustomerBrief,
    ProductBrief,
    ProductVariantBrief,
    ProjectBrief,
    SupplierBrief,
    SupplyChainNodeItem,
)
from aifixr.apps.supply_chain.v1.spokes.services import ProjectSupplyChainService


class ProjectSupplyChainOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._service = ProjectSupplyChainService(db)

    async def list_customers(self) -> list[CustomerBrief]:
        return await self._service.list_customers()

    async def list_branches(self, customer_id: int) -> list[BranchBrief]:
        return await self._service.list_branches(customer_id)

    async def get_project_for_branch(self, branch_id: int) -> ProjectBrief:
        return await self._service.get_project_for_branch(branch_id)

    async def list_products(self, project_id: int) -> list[ProductBrief]:
        return await self._service.list_products(project_id)

    async def list_product_variants(
        self, project_id: int, product_id: int
    ) -> list[ProductVariantBrief]:
        return await self._service.list_product_variants(project_id, product_id)

    async def get_bom_for_product_variant(
        self, project_id: int, product_variant_id: int
    ) -> BomBrief:
        return await self._service.get_bom_for_product_variant(
            project_id, product_variant_id
        )

    async def list_suppliers_for_product(
        self,
        project_id: int,
        product_id: int,
        product_variant_id: int | None = None,
    ) -> list[SupplierBrief]:
        return await self._service.list_suppliers_for_product(
            project_id, product_id, product_variant_id
        )

    async def list_supply_chain_nodes(
        self, project_id: int, product_variant_id: int
    ) -> list[SupplyChainNodeItem]:
        return await self._service.list_supply_chain_nodes(
            project_id, product_variant_id
        )

    async def list_supply_chain_nodes_for_variants(
        self, project_id: int, product_variant_ids: list[int]
    ) -> list[SupplyChainNodeItem]:
        return await self._service.list_supply_chain_nodes_for_variants(
            project_id, product_variant_ids
        )

    async def add_tier1_supplier(
        self,
        project_id: int,
        product_variant_id: int,
        body: AddTier1SupplierRequest,
    ) -> AddTier1SupplierResponse:
        return await self._service.add_tier1_supplier(
            project_id, product_variant_id, body
        )
