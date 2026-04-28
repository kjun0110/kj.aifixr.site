"""원청 데이터 관리 오케스트레이터."""
from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.enums import OprTeam
from aifixr.apps.data_mgmt.v1.models.transfers import (
    BomAndPeriodBrief,
    OprAnchorCompanyResponse,
    OprMonthlyOverviewResponse,
    OprPcfReadinessResponse,
    OprTier0RowContextResponse,
    OprProcessActivityListResponse,
    OprProcessActivitySaveRequest,
    OprProcessActivitySaveResponse,
    OprQueryRequest,
    OprQueryResponse,
    SupUpstreamVisibleResponse,
)
from aifixr.apps.data_mgmt.v1.models.transfers.opr_tier0_factory import (
    OprTier0FactoryDataResponse,
    OprTier0FactoryDataSaveRequest,
    OprTier0FactoryDataSaveResponse,
    OprTier0ImportPreviewResponse,
)
from aifixr.apps.data_mgmt.v1.spokes.services.opr_data_mgmt_service import OprDataMgmtService
from aifixr.apps.data_mgmt.v1.spokes.services.sup_data_mgmt_service import SupDataMgmtService


class OprDataMgmtOrchestrator:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._service = OprDataMgmtService(db)

    async def query(self, body: OprQueryRequest) -> OprQueryResponse:
        return await self._service.query(body)

    async def collect_export_flat_rows(self, body: OprQueryRequest) -> list[dict[str, Any]]:
        return await self._service.collect_export_flat_rows(body)

    async def build_opr_flat_export_filename(self, body: OprQueryRequest, ext: str) -> str:
        return await self._service.build_opr_flat_export_filename(body, ext)

    async def get_bom_and_period(
        self, cust_branch_id: int, product_variant_id: int
    ) -> BomAndPeriodBrief:
        return await self._service.get_bom_and_period(cust_branch_id, product_variant_id)

    async def anchor_company(self) -> OprAnchorCompanyResponse:
        return await self._service.anchor_company()

    async def tier0_row_context(
        self, cust_branch_id: int, product_variant_id: int
    ) -> OprTier0RowContextResponse:
        return await self._service.tier0_row_context(
            cust_branch_id, product_variant_id
        )

    async def monthly_overview(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprMonthlyOverviewResponse:
        return await self._service.monthly_overview(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
        )

    async def pcf_readiness(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprPcfReadinessResponse:
        return await self._service.pcf_readiness(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
        )

    async def list_process_activities(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
    ) -> OprProcessActivityListResponse:
        return await self._service.list_process_activities(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
            team,
        )

    async def save_process_activities(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
        body: OprProcessActivitySaveRequest,
    ) -> OprProcessActivitySaveResponse:
        return await self._service.save_process_activities(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
            team,
            body,
        )

    async def get_upstream_visible_for_opr_esg(
        self,
        *,
        project_id: int,
        product_id: int,
        child_supplier_id: int,
        reporting_year: int,
        reporting_month: int,
        product_variant_id: int,
    ) -> SupUpstreamVisibleResponse:
        return await SupDataMgmtService(self._db).get_upstream_visible_bundle(
            project_id=project_id,
            product_id=product_id,
            child_supplier_id=child_supplier_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            product_variant_id=product_variant_id,
            viewer_supplier_id=None,
            allow_opr_esg=True,
        )

    async def tier0_export_xlsx_bytes(
        self,
        *,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        sheet_tab_ids: set[int],
        actor_user_id: int | None = None,
    ) -> tuple[bytes, str]:
        return await self._service.build_tier0_export_xlsx_bytes(
            cust_branch_id=cust_branch_id,
            product_variant_id=product_variant_id,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            sheet_tab_ids=sheet_tab_ids,
            actor_user_id=actor_user_id,
        )

    def preview_tier0_factory_import_xlsx(self, file_bytes: bytes) -> OprTier0ImportPreviewResponse:
        return self._service.preview_tier0_factory_import_xlsx(file_bytes)

    async def get_tier0_factory_data(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
    ) -> OprTier0FactoryDataResponse:
        return await self._service.get_tier0_factory_data(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
        )

    async def save_tier0_factory_data(
        self,
        cust_branch_id: int,
        product_variant_id: int,
        reporting_year: int,
        reporting_month: int,
        team: OprTeam,
        body: OprTier0FactoryDataSaveRequest,
    ) -> OprTier0FactoryDataSaveResponse:
        return await self._service.save_tier0_factory_data(
            cust_branch_id,
            product_variant_id,
            reporting_year,
            reporting_month,
            team,
            body,
        )
