"""환경성적표지 등 참조 탄소 계수 조회."""
from __future__ import annotations

import os

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.repositories.reference_epr_repository import ReferenceEprRepository
from aifixr.apps.data_mgmt.v1.models.transfers.ref_epr_co2e import (
    RefEprCo2eDatasetItem,
    RefEprCo2eDatasetListResponse,
    RefEprCo2eFactorItem,
    RefEprCo2eFactorListResponse,
)


def _default_dataset_key_from_env() -> str | None:
    v = os.getenv("EPR_CO2E_DEFAULT_DATASET_KEY", "").strip()
    return v or None


class EprReferenceService:
    def __init__(self, db: AsyncSession) -> None:
        self._repo = ReferenceEprRepository(db)

    def _pick_default_dataset(self, stats: list[tuple[str, int]]) -> str | None:
        env_key = _default_dataset_key_from_env()
        if env_key and any(k == env_key for k, _ in stats):
            return env_key
        if not stats:
            return None
        return max(stats, key=lambda x: x[1])[0]

    async def list_datasets(self) -> RefEprCo2eDatasetListResponse:
        stats = await self._repo.list_dataset_stats()
        items = [RefEprCo2eDatasetItem(dataset_key=k, row_count=n) for k, n in stats]
        return RefEprCo2eDatasetListResponse(
            items=items,
            default_dataset_key=self._pick_default_dataset(stats),
        )

    async def search_factors(
        self,
        dataset_key: str | None,
        *,
        q: str | None = None,
        major_category: str | None = None,
        sub_category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> RefEprCo2eFactorListResponse:
        stats = await self._repo.list_dataset_stats()
        key = (dataset_key or "").strip() or self._pick_default_dataset(stats)
        if not key:
            return RefEprCo2eFactorListResponse(items=[], total=0)

        rows, total = await self._repo.search_factors(
            key,
            q=q,
            major_category=major_category,
            sub_category=sub_category,
            limit=limit,
            offset=offset,
        )
        items = [
            RefEprCo2eFactorItem(
                id=r.id,
                dataset_key=r.dataset_key,
                major_category=r.major_category,
                sub_category=r.sub_category,
                item_name=r.item_name,
                activity_unit=r.activity_unit,
                co2e_factor=str(r.co2e_factor) if r.co2e_factor is not None else "0",
            )
            for r in rows
        ]
        return RefEprCo2eFactorListResponse(items=items, total=total)

    async def list_majors(self, dataset_key: str | None) -> list[str]:
        stats = await self._repo.list_dataset_stats()
        key = (dataset_key or "").strip() or self._pick_default_dataset(stats)
        if not key:
            return []
        return await self._repo.list_distinct_majors(key)

    async def list_subs(self, dataset_key: str | None, major_category: str | None) -> list[str]:
        stats = await self._repo.list_dataset_stats()
        key = (dataset_key or "").strip() or self._pick_default_dataset(stats)
        if not key:
            return []
        return await self._repo.list_distinct_subs(key, major_category)
