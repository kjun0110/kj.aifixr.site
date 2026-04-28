"""참조 RMI 스멜터(ref_rmi_smelters) 조회."""
from __future__ import annotations

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases.ref_rmi_smelter import RefRmiSmelter


class ReferenceRmiRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    def _search_conditions(
        self,
        q: str | None,
        report_type: str | None,
        metal: str | None,
    ):
        cond = []
        if report_type and report_type.strip():
            cond.append(RefRmiSmelter.report_type == report_type.strip().upper())
        if metal and metal.strip():
            cond.append(RefRmiSmelter.metal == metal.strip())
        if q and q.strip():
            term = f"%{q.strip()}%"
            cond.append(
                or_(
                    RefRmiSmelter.smelter_id.ilike(term),
                    RefRmiSmelter.smelter_reference.ilike(term),
                    RefRmiSmelter.standard_smelter_name.ilike(term),
                    RefRmiSmelter.metal.ilike(term),
                    RefRmiSmelter.country.ilike(term),
                    RefRmiSmelter.city.ilike(term),
                )
            )
        return and_(*cond) if cond else True

    async def search_smelters(
        self,
        *,
        q: str | None = None,
        report_type: str | None = None,
        metal: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RefRmiSmelter], int]:
        where_clause = self._search_conditions(q, report_type, metal)
        cnt_q = select(func.count()).select_from(RefRmiSmelter).where(where_clause)
        total = int((await self._db.execute(cnt_q)).scalar_one())

        list_q = (
            select(RefRmiSmelter)
            .where(where_clause)
            .order_by(
                RefRmiSmelter.report_type,
                RefRmiSmelter.metal,
                RefRmiSmelter.standard_smelter_name,
                RefRmiSmelter.id,
            )
            .limit(min(max(limit, 1), 200))
            .offset(max(offset, 0))
        )
        rows = list((await self._db.execute(list_q)).scalars().all())
        return rows, total
