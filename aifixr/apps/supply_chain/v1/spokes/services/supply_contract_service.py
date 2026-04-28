"""공급 계약 조회 서비스."""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.hub.repositories import (
    ProjectSupplyChainRepository,
    SupplyContractRepository,
)
from aifixr.apps.supply_chain.v1.models.transfers.supply_contract import OprSupplyContractItem


class SupplyContractService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._contracts = SupplyContractRepository(db)
        self._projects = ProjectSupplyChainRepository(db)

    async def list_opr_supply_contracts(
        self,
        *,
        project_id: int,
        product_variant_id: int | None = None,
    ) -> list[OprSupplyContractItem]:
        p = await self._projects.get_project(project_id)
        if p is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="프로젝트를 찾을 수 없습니다.",
            )
        rows = await self._contracts.list_opr_supply_contracts(
            project_id=project_id,
            product_variant_id=product_variant_id,
        )
        return [OprSupplyContractItem.model_validate(x) for x in rows]
