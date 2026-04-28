from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.notification.v1.models.bases import SupModificationRequest


class ModificationRequestRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        *,
        project_id: int,
        product_variant_id: int,
        from_supplier_id: int | None,
        to_supplier_id: int,
        content: str,
    ) -> SupModificationRequest:
        row = SupModificationRequest(
            project_id=project_id,
            product_variant_id=product_variant_id,
            from_supplier_id=from_supplier_id,
            to_supplier_id=to_supplier_id,
            content=content,
            status="requested",
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def get(self, request_id: int) -> SupModificationRequest | None:
        r = await self._db.execute(select(SupModificationRequest).where(SupModificationRequest.id == request_id))
        return r.scalar_one_or_none()

    async def update_status(self, request_id: int, status: str) -> SupModificationRequest | None:
        row = await self.get(request_id)
        if row is None:
            return None
        row.status = status
        await self._db.flush()
        await self._db.refresh(row)
        return row
