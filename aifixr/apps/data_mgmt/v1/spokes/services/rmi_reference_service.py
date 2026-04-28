"""RMI 스멜터 참조 조회 서비스."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.repositories.reference_rmi_repository import (
    ReferenceRmiRepository,
)
from aifixr.apps.data_mgmt.v1.models.transfers.ref_rmi_smelter import (
    RefRmiSmelterItem,
    RefRmiSmelterListResponse,
)


class RmiReferenceService:
    def __init__(self, db: AsyncSession) -> None:
        self._repo = ReferenceRmiRepository(db)

    async def search_smelters(
        self,
        *,
        q: str | None = None,
        report_type: str | None = None,
        metal: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> RefRmiSmelterListResponse:
        rows, total = await self._repo.search_smelters(
            q=q,
            report_type=report_type,
            metal=metal,
            limit=limit,
            offset=offset,
        )
        items = [
            RefRmiSmelterItem(
                id=r.id,
                report_type=r.report_type,
                metal=r.metal,
                smelter_reference=r.smelter_reference,
                standard_smelter_name=r.standard_smelter_name,
                country=r.country,
                smelter_id=r.smelter_id,
                city=r.city,
                state_province=r.state_province,
            )
            for r in rows
        ]
        return RefRmiSmelterListResponse(items=items, total=total)
