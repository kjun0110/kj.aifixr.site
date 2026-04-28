from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_contract.v1.hub.repositories import ContractRevisionRepository
from aifixr.apps.data_contract.v1.models.bases import DcContractRevision


class ContractRevisionOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._repo = ContractRevisionRepository(db)

    async def get_by_id(self, revision_id: int) -> DcContractRevision | None:
        return await self._repo.get_by_id(revision_id)

    async def get_current(self) -> DcContractRevision | None:
        return await self._repo.get_current()

    async def list_revisions(
        self,
        *,
        limit: int,
        offset: int,
        status: str | None,
    ) -> list[DcContractRevision]:
        return await self._repo.list_revisions(limit=limit, offset=offset, status=status)

    async def status_counts(self) -> dict[str, int]:
        return await self._repo.count_by_status()
