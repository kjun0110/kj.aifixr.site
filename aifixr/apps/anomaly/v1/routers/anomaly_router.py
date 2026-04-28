from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.anomaly.v1.models.transfers.anomaly_api import (
    AnomalyEvaluateOut,
    AnomalyNarrativeOut,
    ElectricityMonthlyEvaluateIn,
    ElectricityMonthlyRowLookupOut,
    ElectricityMonthlyRowOut,
)
from aifixr.apps.anomaly.v1.spokes.agents.anomaly_narrative_service import AnomalyNarrativeService
from aifixr.apps.anomaly.v1.spokes.services.anomaly_evaluate_service import AnomalyEvaluateService
from aifixr.apps.anomaly.v1.spokes.services.anomaly_electricity_monthly_read_service import (
    AnomalyElectricityMonthlyReadService,
)
from aifixr.core.database import get_db

router = APIRouter(prefix="/anomaly/v1", tags=["anomaly"])


@router.get(
    "/electricity-monthly/by-period",
    response_model=ElectricityMonthlyRowOut,
    summary="사업장·년·월로 DB에 저장된 월별 지표 조회 (프론트 표시용)",
)
async def get_electricity_monthly_by_period(
    workplace_name: str = Query(..., min_length=1, max_length=255, description="사업장명( evaluate 시와 동일 권장)"),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    db: AsyncSession = Depends(get_db),
) -> ElectricityMonthlyRowOut:
    out = await AnomalyElectricityMonthlyReadService(db).get_by_workplace_period(
        workplace_name=workplace_name.strip(),
        reporting_year=reporting_year,
        reporting_month=reporting_month,
    )
    if out is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 사업장·월에 저장된 데이터가 없습니다. 이상치 탐지로 먼저 적재하거나 시드를 넣으세요.",
        )
    return out


@router.get(
    "/electricity-monthly/lookup-by-period",
    response_model=ElectricityMonthlyRowLookupOut,
    summary="사업장·년·월 조회 (없으면 found=false, 항상 200 — 프론트 404 콘솔 노이즈 완화)",
)
async def lookup_electricity_monthly_by_period(
    workplace_name: str = Query(..., min_length=1, max_length=255),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    db: AsyncSession = Depends(get_db),
) -> ElectricityMonthlyRowLookupOut:
    out = await AnomalyElectricityMonthlyReadService(db).get_by_workplace_period(
        workplace_name=workplace_name.strip(),
        reporting_year=reporting_year,
        reporting_month=reporting_month,
    )
    if out is None:
        return ElectricityMonthlyRowLookupOut(found=False, row=None)
    return ElectricityMonthlyRowLookupOut(found=True, row=out)


@router.post(
    "/electricity-monthly/evaluate",
    response_model=AnomalyEvaluateOut,
    summary="월별 지표 적재(upsert) + 규칙기반 이상치 평가 (MVP 동기)",
)
async def evaluate_electricity_monthly(
    body: ElectricityMonthlyEvaluateIn,
    db: AsyncSession = Depends(get_db),
) -> AnomalyEvaluateOut:
    return await AnomalyEvaluateService(db).evaluate_electricity_monthly(body)


@router.post(
    "/electricity-monthly/{anomaly_id}/narrative",
    response_model=AnomalyNarrativeOut,
    summary="화면용 설명 — DB 규칙 평가 + 임베딩(있으면)을 반영해 Gemini 생성",
)
async def anomaly_display_narrative(
    anomaly_id: int,
    db: AsyncSession = Depends(get_db),
) -> AnomalyNarrativeOut:
    return await AnomalyNarrativeService(db).build_display_narrative(anomaly_id)
