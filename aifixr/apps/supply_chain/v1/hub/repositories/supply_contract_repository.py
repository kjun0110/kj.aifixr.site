"""opr_supply_contracts / sup_supply_contracts 조회·삽입."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.models.bases import OprSupplyContract, SupSupplyContract


class SupplyContractRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_opr_supply_contracts(
        self,
        *,
        project_id: int,
        product_variant_id: int | None = None,
    ) -> list[OprSupplyContract]:
        q = select(OprSupplyContract).where(OprSupplyContract.project_id == project_id)
        if product_variant_id is not None:
            q = q.where(OprSupplyContract.product_variant_id == product_variant_id)
        q = q.order_by(OprSupplyContract.id)
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def add_sup_supply_contract(self, row: SupSupplyContract) -> SupSupplyContract:
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row
