"""공급 계약 오케스트레이터."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.supply_chain.v1.models.transfers.supply_contract import OprSupplyContractItem
from aifixr.apps.supply_chain.v1.spokes.services.supply_contract_service import SupplyContractService


class SupplyContractOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._service = SupplyContractService(db)

    async def list_opr_supply_contracts(
        self,
        *,
        project_id: int,
        product_variant_id: int | None = None,
    ) -> list[OprSupplyContractItem]:
        return await self._service.list_opr_supply_contracts(
            project_id=project_id,
            product_variant_id=product_variant_id,
        )
