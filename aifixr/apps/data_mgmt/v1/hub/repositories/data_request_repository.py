from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases import (
    DmDataRequest,
    DmDataRequestResponse,
    DmDataRequestTarget,
)
from aifixr.apps.supply_chain.v1.models.bases import SupplyChainNode


class DataRequestRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_supply_chain_node(self, node_id: int) -> SupplyChainNode | None:
        r = await self._db.execute(
            select(SupplyChainNode).where(SupplyChainNode.id == node_id)
        )
        return r.scalar_one_or_none()

    async def create_request(
        self,
        *,
        project_id: int,
        product_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        request_mode: str,
        requester_owner_type: str,
        requester_supply_chain_node_id: int | None,
        requester_supplier_id: int | None,
        requester_tier_snapshot: int | None,
        requested_by_user_id: int | None,
        message: str | None,
        due_date,
    ) -> DmDataRequest:
        row = DmDataRequest(
            project_id=project_id,
            product_id=product_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            request_mode=request_mode,
            requester_owner_type=requester_owner_type,
            requester_supply_chain_node_id=requester_supply_chain_node_id,
            requester_supplier_id=requester_supplier_id,
            requester_tier_snapshot=requester_tier_snapshot,
            requested_by_user_id=requested_by_user_id,
            message=message,
            due_date=due_date,
            status="requested",
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def create_targets(
        self,
        *,
        data_request_id: int,
        target_nodes: list[SupplyChainNode],
    ) -> list[DmDataRequestTarget]:
        now = datetime.now(timezone.utc)
        out: list[DmDataRequestTarget] = []
        for node in target_nodes:
            row = DmDataRequestTarget(
                data_request_id=data_request_id,
                target_supply_chain_node_id=node.id,
                target_supplier_id=node.supplier_id,
                target_tier_snapshot=node.tier,
                status="requested",
                assigned_at=now,
            )
            self._db.add(row)
            out.append(row)
        await self._db.flush()
        return out

    async def get_target(self, target_id: int) -> DmDataRequestTarget | None:
        r = await self._db.execute(
            select(DmDataRequestTarget).where(DmDataRequestTarget.id == target_id)
        )
        return r.scalar_one_or_none()

    async def get_request(self, request_id: int) -> DmDataRequest | None:
        r = await self._db.execute(
            select(DmDataRequest).where(DmDataRequest.id == request_id)
        )
        return r.scalar_one_or_none()

    async def complete_target(
        self,
        *,
        target: DmDataRequestTarget,
        response_message: str | None,
        sup_data_submission_id: int | None,
        pcf_calculation_run_id: int | None,
        pcf_product_result_id: int | None,
    ) -> DmDataRequestResponse:
        now = datetime.now(timezone.utc)
        target.status = "completed"
        target.responded_at = now
        res = DmDataRequestResponse(
            data_request_target_id=target.id,
            response_message=response_message,
            sup_data_submission_id=sup_data_submission_id,
            pcf_calculation_run_id=pcf_calculation_run_id,
            pcf_product_result_id=pcf_product_result_id,
            sent_to_requester_at=now,
        )
        self._db.add(res)
        await self._db.flush()
        await self._db.refresh(res)
        return res

    async def count_uncompleted_targets(self, request_id: int) -> int:
        c = await self._db.scalar(
            select(func.count())
            .select_from(DmDataRequestTarget)
            .where(
                DmDataRequestTarget.data_request_id == request_id,
                DmDataRequestTarget.status != "completed",
            )
        )
        return int(c or 0)
