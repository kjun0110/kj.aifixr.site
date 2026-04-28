"""
프로젝트/공급망 관리(원청·구매팀) — 규칙 기반 비즈니스 로직.
1차 협력사는 SRM 인터페이스(opr_suppliers)에 있는 제품 소속 협력사만 선택 가능.
추가 시 노드 status=added (초대/가입/승인 전, 데이터 수집 대상 아님).
"""
from __future__ import annotations

from fastapi import HTTPException, status

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.hub.repositories import ProjectSupplyChainRepository
from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.supply_chain.v1.spokes.services.supply_chain_node_dedupe import (
    dedupe_supply_chain_nodes_for_tree,
)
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

_UNSET_PARENT = object()


def _node_to_item(
    node: SupplyChainNode,
    parent_node_id: int | None | object = _UNSET_PARENT,
) -> SupplyChainNodeItem:
    sup = node.supplier
    org = sup.organization
    if parent_node_id is _UNSET_PARENT:
        pid: int | None = node.supply_chain_node_id
    else:
        pid = parent_node_id  # type: ignore[assignment]
    return SupplyChainNodeItem(
        id=node.id,
        product_variant_id=node.product_variant_id,
        supplier_id=node.supplier_id,
        supplier_name=sup.name,
        supplier_code=sup.code,
        supplier_organization_id=org.id,
        supplier_organization_code=org.code,
        parent_node_id=pid,
        tier=node.tier,
        status=node.status,
        approved_at=node.approved_at,
        invitation_id=node.invitation_id,
        node_code=node.node_code,
    )


class ProjectSupplyChainService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = ProjectSupplyChainRepository(db)

    async def list_customers(self) -> list[CustomerBrief]:
        rows = await self._repo.list_customers()
        return [CustomerBrief.model_validate(r) for r in rows]

    async def list_branches(self, customer_id: int) -> list[BranchBrief]:
        c = await self._repo.get_customer(customer_id)
        if c is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="고객사를 찾을 수 없습니다.",
            )
        rows = await self._repo.list_branches_by_customer(customer_id)
        return [BranchBrief.model_validate(r) for r in rows]

    async def get_project_for_branch(self, branch_id: int) -> ProjectBrief:
        b = await self._repo.get_branch(branch_id)
        if b is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지사를 찾을 수 없습니다.",
            )
        p = await self._repo.get_project_by_branch_id(branch_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="해당 지사에 연결된 프로젝트가 없습니다.",
            )
        return ProjectBrief.model_validate(p)

    async def list_products(self, project_id: int) -> list[ProductBrief]:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        rows = await self._repo.list_products_by_project(project_id)
        return [
            ProductBrief(
                id=p.id,
                project_id=project_id,
                name=p.name,
                code=p.code,
            )
            for p in rows
        ]

    async def list_product_variants(
        self, project_id: int, product_id: int
    ) -> list[ProductVariantBrief]:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        pr = await self._repo.get_product(product_id)
        if pr is None or not await self._repo.project_has_product(project_id, product_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품을 찾을 수 없습니다.",
            )
        rows = await self._repo.list_product_variants_for_project(
            project_id, product_id
        )
        return [ProductVariantBrief.model_validate(r) for r in rows]

    async def get_bom_for_product_variant(
        self, project_id: int, product_variant_id: int
    ) -> BomBrief:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None or not await self._repo.project_has_product(
            project_id, sp.product_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품 변형을 찾을 수 없습니다.",
            )
        bom = await self._repo.get_bom_by_product_variant_id(product_variant_id)
        if bom is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="해당 제품 변형에 연결된 BOM이 없습니다.",
            )
        return BomBrief.model_validate(bom)

    async def list_suppliers_for_product(
        self,
        project_id: int,
        product_id: int,
        product_variant_id: int | None = None,
    ) -> list[SupplierBrief]:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        pr = await self._repo.get_product(product_id)
        if pr is None or not await self._repo.project_has_product(project_id, product_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품을 찾을 수 없습니다.",
            )
        if product_variant_id is not None:
            sp = await self._repo.get_product_variant(product_variant_id)
            if sp is None or sp.product_id != product_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="제품 변형을 찾을 수 없습니다.",
                )
        rows = await self._repo.list_suppliers_by_product(
            project_id,
            product_id,
            product_variant_id=product_variant_id,
        )
        return [SupplierBrief.model_validate(r) for r in rows]

    async def list_supply_chain_nodes(
        self, project_id: int, product_variant_id: int
    ) -> list[SupplyChainNodeItem]:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None or not await self._repo.project_has_product(
            project_id, sp.product_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품 변형을 찾을 수 없습니다.",
            )
        rows = await self._repo.list_nodes_for_product_variant(
            project_id, product_variant_id
        )
        rows, parent_by_id = dedupe_supply_chain_nodes_for_tree(rows)
        return [_node_to_item(n, parent_by_id[n.id]) for n in rows]

    async def list_supply_chain_nodes_for_variants(
        self, project_id: int, product_variant_ids: list[int]
    ) -> list[SupplyChainNodeItem]:
        """다이어그램 '세부제품 전체' 등 여러 BOM을 한 번에 조회할 때 사용. 단일 변형이면 단일 조회와 동일."""
        if not product_variant_ids:
            return []
        uniq = list(dict.fromkeys(product_variant_ids))
        if len(uniq) == 1:
            return await self.list_supply_chain_nodes(project_id, uniq[0])
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        for vid in uniq:
            sp = await self._repo.get_product_variant(vid)
            if sp is None or not await self._repo.project_has_product(
                project_id, sp.product_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="제품 변형을 찾을 수 없습니다.",
                )
        rows = await self._repo.list_nodes_for_product_variants(project_id, uniq)
        rows, parent_by_id = dedupe_supply_chain_nodes_for_tree(rows)
        return [_node_to_item(n, parent_by_id[n.id]) for n in rows]

    async def add_tier1_supplier(
        self,
        project_id: int,
        product_variant_id: int,
        body: AddTier1SupplierRequest,
    ) -> AddTier1SupplierResponse:
        p = await self._repo.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        sp = await self._repo.get_product_variant(product_variant_id)
        if sp is None or not await self._repo.project_has_product(
            project_id, sp.product_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품 변형을 찾을 수 없습니다.",
            )
        supplier = await self._repo.get_supplier(body.supplier_id)
        if supplier is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="협력사를 찾을 수 없습니다.",
            )
        if supplier.product_id != sp.product_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="선택한 협력사는 이 제품 변형이 속한 제품의 SRM 1차 협력사 목록에 없습니다.",
            )
        if await self._repo.supplier_has_lower_tier_node_for_product(
            body.supplier_id, sp.product_id
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="1차 협력사가 등록한 직하위 협력사는 원청 1차 추가 대상이 아닙니다.",
            )
        existing = await self._repo.find_tier1_node(
            project_id, product_variant_id, body.supplier_id
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 해당 제품 변형에 동일 협력사가 1차로 등록되어 있습니다.",
            )
        node = SupplyChainNode(
            project_id=project_id,
            product_variant_id=product_variant_id,
            supplier_id=body.supplier_id,
            supply_chain_node_id=None,
            # Tier is finalized at approval time.
            tier=None,
            status=SupplyChainNodeStatus.ADDED.value,
            node_code=None,
        )
        saved = await self._repo.add_supply_chain_node(node)
        return AddTier1SupplierResponse(node=_node_to_item(saved))
