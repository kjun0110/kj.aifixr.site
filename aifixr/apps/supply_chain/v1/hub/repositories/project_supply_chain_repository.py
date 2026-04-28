"""
프로젝트/공급망 관리용 규칙 기반 CRUD·조회.
opr_* 마스터(SRM 인터페이스) + opr_supply_chain_nodes(우리 시스템 관리).
"""

from __future__ import annotations

from sqlalchemy import exists, not_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from aifixr.apps.supply_chain.v1.models.bases import (
    Bom,
    Branch,
    Customer,
    Product,
    ProductVariant,
    Project,
    ProjectProduct,
    ProjectProductVariantScope,
    Supplier,
    SupplyChainNode,
)


class ProjectSupplyChainRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_customer(self, customer_id: int) -> Customer | None:
        q = (
            select(Customer)
            .where(Customer.id == customer_id)
            .options(selectinload(Customer.organization))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_branch(self, branch_id: int) -> Branch | None:
        q = select(Branch).where(Branch.id == branch_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_customers(self) -> list[Customer]:
        q = (
            select(Customer)
            .options(selectinload(Customer.organization))
            .order_by(Customer.name)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def list_branches_by_customer(self, customer_id: int) -> list[Branch]:
        q = (
            select(Branch)
            .where(Branch.customer_id == customer_id)
            .order_by(Branch.name)
        )
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def get_project_by_branch_id(self, branch_id: int) -> Project | None:
        q = select(Project).where(Project.cust_branch_id == branch_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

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

    async def list_products_by_project(self, project_id: int) -> list[Product]:
        q = (
            select(Product)
            .join(ProjectProduct, ProjectProduct.product_id == Product.id)
            .where(ProjectProduct.project_id == project_id)
            .order_by(Product.name)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def list_product_variants_for_project(
        self,
        project_id: int,
        product_id: int | None = None,
    ) -> list[ProductVariant]:
        """프로젝트에 포함된 제품 변형만.

        `opr_project_product_variant_scope`에 해당 (project, 제품)이 한 건이라도 있으면
        매핑된 변형만 반환. 없으면 레거시와 동일하게 product_id 기준 전체 변형.
        """
        inner_pv = aliased(ProductVariant)
        scope_for_outer_product = exists(
            select(1)
            .select_from(ProjectProductVariantScope)
            .join(inner_pv, inner_pv.id == ProjectProductVariantScope.product_variant_id)
            .where(
                ProjectProductVariantScope.project_id == project_id,
                inner_pv.product_id == ProductVariant.product_id,
            )
        )
        in_scope = exists(
            select(1)
            .select_from(ProjectProductVariantScope)
            .where(
                ProjectProductVariantScope.project_id == project_id,
                ProjectProductVariantScope.product_variant_id == ProductVariant.id,
            )
        )
        q = (
            select(ProductVariant)
            .join(
                ProjectProduct,
                ProjectProduct.product_id == ProductVariant.product_id,
            )
            .where(ProjectProduct.project_id == project_id)
            .where(or_(not_(scope_for_outer_product), in_scope))
            .order_by(ProductVariant.id)
        )
        if product_id is not None:
            q = q.where(ProductVariant.product_id == product_id)
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def get_product_variant(
        self, product_variant_id: int
    ) -> ProductVariant | None:
        q = select(ProductVariant).where(ProductVariant.id == product_variant_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_bom_by_product_variant_id(
        self, product_variant_id: int
    ) -> Bom | None:
        q = select(Bom).where(Bom.product_variant_id == product_variant_id)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_suppliers_by_product(
        self,
        project_id: int,
        product_id: int,
        *,
        product_variant_id: int | None = None,
    ) -> list[Supplier]:
        """제품별 SRM 1차 후보만.

        1차 협력사가 직하위 등록·초대 승인 등으로 만든 협력사는 ``opr_suppliers``에도
        같은 ``product_id``로 들어가므로, **어느 프로젝트의 공급망 트리에서든** 해당 제품
        변형 아래에 상위 노드가 있는 노드로 붙어 있는 협력사는 제외한다.
        (지사·프로젝트가 달라도 동일 제품이면 목록에서 빠진다.)

        ``product_variant_id``가 주어지면, **해당 프로젝트·세부제품(BOM) 트리에 이미 1차
        루트 노드**(상위 노드 NULL)가 있는 협력사도 제외한다.
        """
        has_lower_tier_placement = exists(
            select(1)
            .select_from(SupplyChainNode)
            .join(
                ProductVariant,
                ProductVariant.id == SupplyChainNode.product_variant_id,
            )
            .where(
                SupplyChainNode.supplier_id == Supplier.id,
                ProductVariant.product_id == product_id,
                SupplyChainNode.supply_chain_node_id.is_not(None),
            )
        )
        q = (
            select(Supplier)
            .where(Supplier.product_id == product_id)
            .where(~has_lower_tier_placement)
            .options(selectinload(Supplier.organization))
            .order_by(Supplier.name)
        )
        if product_variant_id is not None:
            already_tier1_on_variant = exists(
                select(1)
                .select_from(SupplyChainNode)
                .where(
                    SupplyChainNode.supplier_id == Supplier.id,
                    SupplyChainNode.project_id == project_id,
                    SupplyChainNode.product_variant_id == product_variant_id,
                    SupplyChainNode.supply_chain_node_id.is_(None),
                )
            )
            q = q.where(~already_tier1_on_variant)
        r = await self._db.execute(q)
        rows = list(r.scalars().all())
        return self._dedupe_suppliers_by_organization(rows)

    @staticmethod
    def _dedupe_suppliers_by_organization(rows: list[Supplier]) -> list[Supplier]:
        """동일 제품·동일 법인(organization)에 행이 둘 이상이면 한 건만 노출.

        SRM 시드와 직하위 등록 등으로 ``opr_suppliers``가 중복될 수 있다.
        협력사 코드가 있는 행을 우선하고, 같으면 더 작은 ``id``를 택한다.
        """
        by_org: dict[int, Supplier] = {}
        for s in rows:
            prev = by_org.get(s.organization_id)
            if prev is None:
                by_org[s.organization_id] = s
                continue
            a, b = prev, s
            a_code, b_code = a.code is not None, b.code is not None
            if a_code and not b_code:
                continue
            if b_code and not a_code:
                by_org[s.organization_id] = s
            elif a.id <= b.id:
                continue
            else:
                by_org[s.organization_id] = s
        return sorted(by_org.values(), key=lambda x: x.name)

    async def supplier_has_lower_tier_node_for_product(
        self, supplier_id: int, product_id: int
    ) -> bool:
        """해당 제품에 대해 어느 프로젝트에서든 상위 노드 아래 노드가 있으면 1차 추가 후보 아님."""
        q = (
            select(SupplyChainNode.id)
            .join(
                ProductVariant,
                ProductVariant.id == SupplyChainNode.product_variant_id,
            )
            .where(
                SupplyChainNode.supplier_id == supplier_id,
                ProductVariant.product_id == product_id,
                SupplyChainNode.supply_chain_node_id.is_not(None),
            )
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None

    async def get_supplier(self, supplier_id: int) -> Supplier | None:
        q = (
            select(Supplier)
            .where(Supplier.id == supplier_id)
            .options(selectinload(Supplier.organization))
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def find_tier1_node(
        self,
        project_id: int,
        product_variant_id: int,
        supplier_id: int,
    ) -> SupplyChainNode | None:
        q = select(SupplyChainNode).where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.product_variant_id == product_variant_id,
            SupplyChainNode.supplier_id == supplier_id,
            SupplyChainNode.supply_chain_node_id.is_(None),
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
                selectinload(SupplyChainNode.supplier).selectinload(
                    Supplier.organization
                )
            )
            .order_by(SupplyChainNode.tier, SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def list_nodes_for_product_variants(
        self, project_id: int, product_variant_ids: list[int]
    ) -> list[SupplyChainNode]:
        if not product_variant_ids:
            return []
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id.in_(product_variant_ids),
            )
            .options(
                selectinload(SupplyChainNode.supplier).selectinload(
                    Supplier.organization
                )
            )
            .order_by(
                SupplyChainNode.product_variant_id,
                SupplyChainNode.tier,
                SupplyChainNode.id,
            )
        )
        r = await self._db.execute(q)
        return list(r.scalars().unique().all())

    async def add_supply_chain_node(self, node: SupplyChainNode) -> SupplyChainNode:
        self._db.add(node)
        await self._db.flush()
        await self._db.refresh(node)
        q = (
            select(SupplyChainNode)
            .where(SupplyChainNode.id == node.id)
            .options(
                selectinload(SupplyChainNode.supplier).selectinload(
                    Supplier.organization
                )
            )
        )
        r = await self._db.execute(q)
        out = r.scalar_one()
        return out
