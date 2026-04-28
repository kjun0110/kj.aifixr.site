"""협력사 데이터 관리 오케스트레이터.

저장 시 `sup_data_submissions`(draft) + `sup_monthly_data_states`(이상치 단계).
PCF 전송 후 알림은 `notification.on_pcf_transfer_completed`.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.transfers import (
    SupDetailResponse,
    SupProjectCardItem,
    SupProjectContextResponse,
    SupRequestLowerTierBody,
    SupRequestLowerTierResponse,
    SupSaveDeliveredAndActivitiesRequest,
    SupSaveResponse,
    SupSupplyChainTreeNode,
    SupSupplyChainTreeRequest,
    SupUpstreamVisibleResponse,
)
from aifixr.apps.data_mgmt.v1.spokes.services.sup_data_mgmt_service import SupDataMgmtService


class SupDataMgmtOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._service = SupDataMgmtService(db)

    async def list_project_cards(self, supplier_id: int) -> list[SupProjectCardItem]:
        return await self._service.list_project_cards(supplier_id)

    async def get_project_context(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
    ) -> SupProjectContextResponse:
        return await self._service.get_project_context(project_id, product_id, supplier_id)

    async def build_supply_chain_tree(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        body: SupSupplyChainTreeRequest,
    ) -> SupSupplyChainTreeNode:
        return await self._service.build_supply_chain_tree(project_id, product_id, supplier_id, body)

    async def request_lower_tier(self, body: SupRequestLowerTierBody) -> SupRequestLowerTierResponse:
        return await self._service.request_lower_tier(body)

    async def get_detail(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int | None = None,
    ) -> SupDetailResponse:
        return await self._service.get_detail(
            project_id,
            product_id,
            supplier_id,
            reporting_year,
            reporting_month,
            product_variant_id=product_variant_id,
        )

    async def save_delivered_and_activities(
        self,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        body: SupSaveDeliveredAndActivitiesRequest,
    ) -> SupSaveResponse:
        return await self._service.save_delivered_and_activities(
            project_id, product_id, supplier_id, reporting_year, reporting_month, body
        )

    async def get_upstream_visible_for_supplier(
        self,
        *,
        project_id: int,
        product_id: int,
        viewer_supplier_id: int,
        child_supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int,
    ) -> SupUpstreamVisibleResponse:
        return await self._service.get_upstream_visible_bundle(
            project_id=project_id,
            product_id=product_id,
            child_supplier_id=child_supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            product_variant_id=product_variant_id,
            viewer_supplier_id=viewer_supplier_id,
            allow_opr_esg=False,
        )

    async def sup_tier0_style_export_xlsx_bytes(
        self,
        *,
        project_id: int,
        product_id: int,
        supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int | None,
        sheet_tab_ids: set[int],
        filename_hint: str | None = None,
    ) -> tuple[bytes, str]:
        return await self._service.build_sup_tier0_style_export_xlsx_bytes(
            project_id=project_id,
            product_id=product_id,
            supplier_id=supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            product_variant_id=product_variant_id,
            sheet_tab_ids=sheet_tab_ids,
            filename_hint=filename_hint,
        )
