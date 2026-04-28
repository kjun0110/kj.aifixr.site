"""참조 탄소발자국 계수(ref_epr_co2e_factors) 조회."""
from __future__ import annotations

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases.ref_epr_co2e_factor import RefEprCo2eFactor


class ReferenceEprRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    def _search_conditions(
        self,
        dataset_key: str,
        q: str | None,
        major_category: str | None,
        sub_category: str | None,
    ):
        cond = [RefEprCo2eFactor.dataset_key == dataset_key]
        if major_category and major_category.strip():
            cond.append(RefEprCo2eFactor.major_category == major_category.strip())
        if sub_category and sub_category.strip():
            cond.append(RefEprCo2eFactor.sub_category == sub_category.strip())
        if q and q.strip():
            term = f"%{q.strip()}%"
            cond.append(
                or_(
                    RefEprCo2eFactor.item_name.ilike(term),
                    RefEprCo2eFactor.major_category.ilike(term),
                    RefEprCo2eFactor.sub_category.ilike(term),
                )
            )
        return and_(*cond)

    async def list_dataset_stats(self) -> list[tuple[str, int]]:
        q = (
            select(RefEprCo2eFactor.dataset_key, func.count(RefEprCo2eFactor.id))
            .group_by(RefEprCo2eFactor.dataset_key)
            .order_by(RefEprCo2eFactor.dataset_key.desc())
        )
        r = await self._db.execute(q)
        return [(str(row[0]), int(row[1])) for row in r.all()]

    async def search_factors(
        self,
        dataset_key: str,
        *,
        q: str | None = None,
        major_category: str | None = None,
        sub_category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RefEprCo2eFactor], int]:
        where_clause = self._search_conditions(dataset_key, q, major_category, sub_category)
        cnt_q = select(func.count()).select_from(RefEprCo2eFactor).where(where_clause)
        total = int((await self._db.execute(cnt_q)).scalar_one())

        list_q = (
            select(RefEprCo2eFactor)
            .where(where_clause)
            .order_by(
                RefEprCo2eFactor.major_category,
                RefEprCo2eFactor.sub_category,
                RefEprCo2eFactor.item_name,
                RefEprCo2eFactor.id,
            )
            .limit(min(max(limit, 1), 200))
            .offset(max(offset, 0))
        )
        rows = list((await self._db.execute(list_q)).scalars().all())
        return rows, total

    async def list_distinct_majors(self, dataset_key: str) -> list[str]:
        q = (
            select(RefEprCo2eFactor.major_category)
            .where(RefEprCo2eFactor.dataset_key == dataset_key)
            .distinct()
            .order_by(RefEprCo2eFactor.major_category)
        )
        r = await self._db.execute(q)
        return [str(x[0]) for x in r.all() if x[0] is not None]

    async def list_distinct_subs(self, dataset_key: str, major_category: str | None) -> list[str]:
        cond = [RefEprCo2eFactor.dataset_key == dataset_key]
        if major_category and major_category.strip():
            cond.append(RefEprCo2eFactor.major_category == major_category.strip())
        q = (
            select(RefEprCo2eFactor.sub_category)
            .where(and_(*cond))
            .distinct()
            .order_by(RefEprCo2eFactor.sub_category)
        )
        r = await self._db.execute(q)
        return [str(x[0]) for x in r.all() if x[0] is not None]
