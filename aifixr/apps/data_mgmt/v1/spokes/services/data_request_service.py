from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.repositories import DataRequestRepository
from aifixr.apps.data_mgmt.v1.models.transfers import (
    DataRequestCreateBody,
    DataRequestCreateResponse,
    DataRequestTargetCompleteBody,
    DataRequestTargetCompleteResponse,
    DataRequestTargetNavigationResponse,
)
from aifixr.apps.notification.v1.hub.repositories import NotificationRepository
from aifixr.apps.notification.v1.models.enums import NotificationType
from aifixr.apps.notification.v1.spokes.services.delivery_service import (
    deliver_nt_notification_safe,
)
from aifixr.apps.notification.v1.spokes.services.supply_chain_user_resolver import (
    list_user_ids_for_supplier_project,
)


class DataRequestService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = DataRequestRepository(db)

    async def create_request(
        self,
        body: DataRequestCreateBody,
        *,
        requester_owner_type: str,
    ) -> DataRequestCreateResponse:
        if body.request_mode not in ("chain", "direct"):
            raise HTTPException(status_code=400, detail="request_mode는 chain 또는 direct만 허용됩니다.")

        requester_supplier_id: int | None = None
        requester_tier_snapshot: int | None = None
        if body.requester_supply_chain_node_id is not None:
            req_node = await self._repo.get_supply_chain_node(body.requester_supply_chain_node_id)
            if req_node is None:
                raise HTTPException(status_code=404, detail="요청자 공급망 노드를 찾을 수 없습니다.")
            requester_supplier_id = req_node.supplier_id
            requester_tier_snapshot = req_node.tier
            if req_node.tier not in (0, 1):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="원청 또는 1차 협력사만 데이터 요청을 생성할 수 있습니다.",
                )

        target_nodes = []
        seen: set[int] = set()
        for node_id in body.target_supply_chain_node_ids:
            if node_id in seen:
                continue
            seen.add(node_id)
            node = await self._repo.get_supply_chain_node(node_id)
            if node is None:
                raise HTTPException(status_code=404, detail=f"요청 대상 노드를 찾을 수 없습니다: {node_id}")
            if node.project_id != body.project_id or node.product_variant_id != body.product_variant_id:
                raise HTTPException(status_code=400, detail="요청 대상 노드의 프로젝트/제품 변형이 일치하지 않습니다.")
            target_nodes.append(node)
        if not target_nodes:
            raise HTTPException(status_code=400, detail="요청 대상이 비어 있습니다.")

        row = await self._repo.create_request(
            project_id=body.project_id,
            product_id=body.product_id,
            product_variant_id=body.product_variant_id,
            reporting_year=body.reporting_year,
            reporting_month=body.reporting_month,
            request_mode=body.request_mode,
            requester_owner_type=requester_owner_type,
            requester_supply_chain_node_id=body.requester_supply_chain_node_id,
            requester_supplier_id=requester_supplier_id,
            requester_tier_snapshot=requester_tier_snapshot,
            requested_by_user_id=body.requested_by_user_id,
            message=body.message,
            due_date=body.due_date,
        )
        targets = await self._repo.create_targets(data_request_id=row.id, target_nodes=target_nodes)

        # 대상 수신자 알림
        nrepo = NotificationRepository(self._db)
        title = "데이터 요청 도착"
        msg = (row.message or "").strip()
        msg_display = msg if msg else "(작성된 요청 메시지가 없습니다.)"
        intro_block = (
            f"{row.reporting_year}년 {row.reporting_month}월 데이터 요청이 도착했습니다.\n"
            "데이터 입력 후 부분산정 결과를 전송해 주세요."
        )
        request_msg_block = f"요청 메시지:\n{msg_display}"
        if row.due_date is not None:
            due_line = f"제출 기한: {row.due_date.isoformat()}"
            body_text = f"{due_line}\n\n{intro_block}\n\n{request_msg_block}"
        else:
            body_text = f"{intro_block}\n\n{request_msg_block}"
        for t in targets:
            for uid in await list_user_ids_for_supplier_project(self._db, row.project_id, t.target_supplier_id):
                nt = await nrepo.create(
                    recipient_user_id=uid,
                    notification_type=NotificationType.DATA_REQUEST_RECEIVED.value,
                    title=title,
                    body=body_text,
                    reference_type="data_request_target",
                    reference_id=str(t.id),
                )
                await deliver_nt_notification_safe(self._db, nt)

        await self._db.commit()
        return DataRequestCreateResponse(
            request_id=row.id,
            status=row.status,
            target_count=len(targets),
            message="데이터 요청을 생성했습니다.",
        )

    async def get_target_navigation_for_supplier(
        self,
        target_id: int,
        *,
        viewer_supplier_id: int,
    ) -> DataRequestTargetNavigationResponse:
        target = await self._repo.get_target(target_id)
        if target is None:
            raise HTTPException(status_code=404, detail="요청 대상을 찾을 수 없습니다.")
        if int(target.target_supplier_id) != int(viewer_supplier_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="이 데이터 요청의 수신 협력사만 조회할 수 있습니다.",
            )
        req = await self._repo.get_request(target.data_request_id)
        if req is None:
            raise HTTPException(status_code=404, detail="데이터 요청을 찾을 수 없습니다.")
        return DataRequestTargetNavigationResponse(
            project_id=req.project_id,
            product_id=req.product_id,
            product_variant_id=req.product_variant_id,
            reporting_year=req.reporting_year,
            reporting_month=req.reporting_month,
            target_supply_chain_node_id=target.target_supply_chain_node_id,
        )

    async def complete_target(
        self,
        target_id: int,
        body: DataRequestTargetCompleteBody,
    ) -> DataRequestTargetCompleteResponse:
        target = await self._repo.get_target(target_id)
        if target is None:
            raise HTTPException(status_code=404, detail="요청 대상을 찾을 수 없습니다.")
        req = await self._repo.get_request(target.data_request_id)
        if req is None:
            raise HTTPException(status_code=404, detail="요청 헤더를 찾을 수 없습니다.")

        completed_at = datetime.now(timezone.utc)
        await self._repo.complete_target(
            target=target,
            response_message=body.response_message,
            sup_data_submission_id=body.sup_data_submission_id,
            pcf_calculation_run_id=body.pcf_calculation_run_id,
            pcf_product_result_id=body.pcf_product_result_id,
        )

        remaining = await self._repo.count_uncompleted_targets(req.id)
        if remaining == 0:
            req.status = "completed"

        # 요청자 알림
        if req.requester_supplier_id is not None:
            nrepo = NotificationRepository(self._db)
            for uid in await list_user_ids_for_supplier_project(self._db, req.project_id, req.requester_supplier_id):
                nt = await nrepo.create(
                    recipient_user_id=uid,
                    notification_type=NotificationType.DATA_REQUEST_RESPONSE_RECEIVED.value,
                    title="데이터 요청 회신 도착",
                    body=f"{req.reporting_year}년 {req.reporting_month}월 요청에 대한 회신이 도착했습니다.",
                    reference_type="data_request_target",
                    reference_id=str(target.id),
                )
                await deliver_nt_notification_safe(self._db, nt)

        await self._db.commit()
        return DataRequestTargetCompleteResponse(
            target_id=target.id,
            target_status=target.status,
            request_id=req.id,
            request_status=req.status,
            completed_at=completed_at,
        )
