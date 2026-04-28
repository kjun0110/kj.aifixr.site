from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_contract.v1.models.bases import DcContractRevision
from aifixr.apps.data_contract.v1.models.enums import DcRevisionStatus


class ContractRevisionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, revision_id: int) -> DcContractRevision | None:
        return await self._db.get(DcContractRevision, revision_id)

    async def get_current(self) -> DcContractRevision | None:
        q = select(DcContractRevision).where(DcContractRevision.is_current.is_(True)).limit(1)
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def get_current_for_opr_invite(self) -> DcContractRevision | None:
        """is_current 이고 status=active 인 개정만 초대 첨부에 사용."""
        q = (
            select(DcContractRevision)
            .where(
                DcContractRevision.is_current.is_(True),
                DcContractRevision.status == DcRevisionStatus.ACTIVE.value,
            )
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none()

    async def list_revisions(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
    ) -> list[DcContractRevision]:
        q = select(DcContractRevision).order_by(DcContractRevision.effective_from.desc())
        if status:
            q = q.where(DcContractRevision.status == status)
        q = q.offset(offset).limit(limit)
        r = await self._db.execute(q)
        return list(r.scalars().all())

    async def count_by_status(self) -> dict[str, int]:
        q = select(DcContractRevision.status, func.count()).group_by(DcContractRevision.status)
        r = await self._db.execute(q)
        rows = r.all()
        out: dict[str, int] = {s.value: 0 for s in DcRevisionStatus}
        for st, cnt in rows:
            key = str(st)
            out[key] = int(cnt)
        return out
