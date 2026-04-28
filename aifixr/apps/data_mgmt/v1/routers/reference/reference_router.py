"""
참조 데이터 API — /api/data-mgmt/reference/...
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.transfers.ref_epr_co2e import (
    RefEprCo2eDatasetListResponse,
    RefEprCo2eFactorListResponse,
)
from aifixr.apps.data_mgmt.v1.models.transfers.ref_rmi_smelter import (
    RefRmiSmelterListResponse,
)
from aifixr.apps.data_mgmt.v1.spokes.services.epr_reference_service import EprReferenceService
from aifixr.apps.data_mgmt.v1.spokes.services.rmi_reference_service import RmiReferenceService
from aifixr.core.database import get_db

router = APIRouter(prefix="/reference", tags=["data-mgmt-reference"])


@router.get(
    "/epr-co2e/datasets",
    response_model=RefEprCo2eDatasetListResponse,
    summary="탄소 참조 계수 데이터셋 목록",
)
async def epr_co2e_datasets(
    db: AsyncSession = Depends(get_db),
) -> RefEprCo2eDatasetListResponse:
    return await EprReferenceService(db).list_datasets()


@router.get(
    "/epr-co2e/factors",
    response_model=RefEprCo2eFactorListResponse,
    summary="탄소 참조 계수 검색",
)
async def epr_co2e_factors_search(
    dataset_key: str | None = Query(None, description="미지정 시 기본 데이터셋"),
    q: str | None = Query(None, description="항목명·대분류·구분 부분 일치"),
    major_category: str | None = None,
    sub_category: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> RefEprCo2eFactorListResponse:
    return await EprReferenceService(db).search_factors(
        dataset_key,
        q=q,
        major_category=major_category,
        sub_category=sub_category,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/epr-co2e/filters/majors",
    response_model=list[str],
    summary="대분류 목록",
)
async def epr_co2e_filters_majors(
    dataset_key: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[str]:
    return await EprReferenceService(db).list_majors(dataset_key)


@router.get(
    "/epr-co2e/filters/subs",
    response_model=list[str],
    summary="구분 목록 (대분류 선택 시 해당 범위)",
)
async def epr_co2e_filters_subs(
    dataset_key: str | None = Query(None),
    major_category: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[str]:
    return await EprReferenceService(db).list_subs(dataset_key, major_category)


@router.get(
    "/rmi-smelters",
    response_model=RefRmiSmelterListResponse,
    summary="RMI 스멜터 검색",
)
async def rmi_smelters_search(
    q: str | None = Query(None, description="smelter_id, 명칭, 국가, 도시 부분 일치"),
    report_type: str | None = Query(None, description="CMRT | AMRT | EMRT"),
    metal: str | None = Query(None, description="Metal 정확 일치"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> RefRmiSmelterListResponse:
    return await RmiReferenceService(db).search_smelters(
        q=q,
        report_type=report_type,
        metal=metal,
        limit=limit,
        offset=offset,
    )
