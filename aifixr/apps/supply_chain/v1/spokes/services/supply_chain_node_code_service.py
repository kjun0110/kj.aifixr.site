"""
공급망 노드 `node_code` 부여 규칙.

- 1차(parent 없음): `{variant_prefix}_{k}` — variant_prefix = 제품 코드에서 유도한 짧은 태그 + 세부제품 순번(동일 제품 내 id 오름차순)
  예) 제품 코드 `prod_A`, 세부제품이 그 제품의 1번째 → `A1`, 첫 1차사 → `A1_1`
- 하위 차수: `{parent.node_code}{k}` — k는 동일 부모 아래 기존 자식 수 + 1
  예) `A1_1`의 첫 2차 → `A1_11`
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.hub.repositories.project_supply_chain_repository import (
    ProjectSupplyChainRepository,
)
from aifixr.apps.supply_chain.v1.models.bases import Product, ProductVariant, SupplyChainNode


def _slug_from_product_code(product_code: str) -> str:
    """`prod_A` → `A`, `PROD` → `P` 등 짧은 접두 한 글자(또는 한 토큰)."""
    code = (product_code or "P").strip().upper()
    if not code:
        return "P"
    if "_" in code:
        tail = code.rsplit("_", 1)[-1]
        if tail and tail.isalpha():
            return tail[0]
        if tail and tail.isdigit():
            head = code.split("_")[0]
            return head[0] if head else "P"
    return code[0]


def build_variant_prefix(product_code: str, variant_ordinal: int) -> str:
    """세부제품 슬롯 접두(예: A1). variant_ordinal은 제품 내 1..N."""
    return f"{_slug_from_product_code(product_code)}{variant_ordinal}"


def format_tier1_node_code(variant_prefix: str, sibling_order: int) -> str:
    return f"{variant_prefix}_{sibling_order}"


def format_child_node_code(parent_node_code: str, sibling_order: int) -> str:
    return f"{parent_node_code}{sibling_order}"


class SupplyChainNodeCodeService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def _variant_ordinal(
        self, project_id: int, product_id: int, variant_id: int
    ) -> int:
        repo = ProjectSupplyChainRepository(self._db)
        variants = await repo.list_product_variants_for_project(project_id, product_id)
        ids = [v.id for v in variants]
        try:
            return ids.index(variant_id) + 1
        except ValueError:
            return 1

    async def _count_tier1_roots(
        self, project_id: int, product_variant_id: int
    ) -> int:
        q = select(func.count()).select_from(SupplyChainNode).where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.product_variant_id == product_variant_id,
            SupplyChainNode.supply_chain_node_id.is_(None),
            SupplyChainNode.tier == 1,
        )
        r = await self._db.execute(q)
        return int(r.scalar_one() or 0)

    async def _count_children_of_parent(
        self, project_id: int, product_variant_id: int, parent_node_id: int
    ) -> int:
        q = select(func.count()).select_from(SupplyChainNode).where(
            SupplyChainNode.project_id == project_id,
            SupplyChainNode.product_variant_id == product_variant_id,
            SupplyChainNode.supply_chain_node_id == parent_node_id,
        )
        r = await self._db.execute(q)
        return int(r.scalar_one() or 0)

    async def allocate_node_code(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        parent_node_id: int | None,
        tier: int,
    ) -> str:
        variant = await self._db.get(ProductVariant, product_variant_id)
        if variant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품 변형을 찾을 수 없습니다.",
            )
        product = await self._db.get(Product, variant.product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="제품을 찾을 수 없습니다.",
            )

        ordinal = await self._variant_ordinal(
            project_id, variant.product_id, variant.id
        )
        prefix = build_variant_prefix(product.code, ordinal)

        if parent_node_id is None:
            if tier != 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="1차 노드만 상위 없이 생성할 수 있습니다.",
                )
            n = await self._count_tier1_roots(project_id, product_variant_id)
            return format_tier1_node_code(prefix, n + 1)

        parent = await self._db.get(SupplyChainNode, parent_node_id)
        if parent is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="공급망 상위 노드가 유효하지 않습니다.",
            )
        if (
            parent.product_variant_id != product_variant_id
            or parent.project_id != project_id
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="상위 노드와 세부제품·프로젝트가 일치하지 않습니다.",
            )
        if not parent.node_code:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="상위 공급망 노드에 node_code가 없습니다. 기존 데이터 보정 후 다시 시도하세요.",
            )

        n = await self._count_children_of_parent(
            project_id, product_variant_id, parent_node_id
        )
        return format_child_node_code(parent.node_code, n + 1)
