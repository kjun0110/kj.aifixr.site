"""
원청(OPR) 데이터 관리 API.
프론트 → 게이트웨이 → /api/data-mgmt/opr/...
"""
from __future__ import annotations

import csv
from io import BytesIO, StringIO
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.orchestrators import OprDataMgmtOrchestrator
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
    DataRequestCreateBody,
    DataRequestCreateResponse,
    SupUpstreamVisibleResponse,
)
from aifixr.apps.data_mgmt.v1.models.transfers.opr_tier0_factory import (
    OprTier0FactoryDataResponse,
    OprTier0FactoryDataSaveRequest,
    OprTier0FactoryDataSaveResponse,
    OprTier0ImportPreviewResponse,
)
from aifixr.core.database import get_db
from aifixr.apps.data_mgmt.v1.spokes.services.data_request_service import DataRequestService

router = APIRouter(prefix="/opr", tags=["data-mgmt-opr"])


def _content_disposition_attachment(filename: str) -> str:
    """한글 등 비ASCII 파일명: filename* (RFC 5987) + ASCII fallback."""
    ascii_chars: list[str] = []
    for c in filename:
        if ord(c) < 128 and c not in '\\/:*?"<>|':
            ascii_chars.append(c)
        else:
            ascii_chars.append("_")
    fb = "".join(ascii_chars).strip("._") or "export"
    if len(fb) > 180:
        fb = fb[:177] + "..."
    enc = quote(filename, safe="")
    return f'attachment; filename="{fb}"; filename*=UTF-8\'\'{enc}'


def _parse_team(raw: str | None) -> OprTeam:
    if raw is None or raw.strip() == "":
        return OprTeam.PURCHASE
    t = raw.strip().lower()
    if t in ("purchase", "구매"):
        return OprTeam.PURCHASE
    if t in ("esg", "pcf", "esg_team"):
        return OprTeam.ESG
    raise HTTPException(status_code=400, detail="team은 purchase 또는 esg(또는 pcf)만 허용됩니다.")


@router.post(
    "/data-requests",
    response_model=DataRequestCreateResponse,
    summary="데이터 요청 생성(원청)",
)
async def opr_create_data_request(
    body: DataRequestCreateBody,
    db: AsyncSession = Depends(get_db),
) -> DataRequestCreateResponse:
    return await DataRequestService(db).create_request(body, requester_owner_type="opr")


@router.post(
    "/query",
    response_model=OprQueryResponse,
    summary="조회(1·4번) — 제품 변형별 탭·요약",
)
async def opr_query(
    body: OprQueryRequest,
    db: AsyncSession = Depends(get_db),
) -> OprQueryResponse:
    return await OprDataMgmtOrchestrator(db).query(body)


@router.post(
    "/export/csv",
    summary="CSV 다운로드 — 조회된 전체 항목(공정활동 평탄화)",
    response_class=Response,
)
async def opr_export_csv(
    body: OprQueryRequest,
    db: AsyncSession = Depends(get_db),
) -> Response:
    orch = OprDataMgmtOrchestrator(db)
    filename = await orch.build_opr_flat_export_filename(body, "csv")
    rows = await orch.collect_export_flat_rows(body)
    buf = StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    else:
        buf.write("no_data\n")
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": _content_disposition_attachment(filename)},
    )


@router.post(
    "/export/xlsx",
    summary="XLSX 다운로드 — 조회된 전체 항목(공정활동 평탄화)",
)
async def opr_export_xlsx(
    body: OprQueryRequest,
    db: AsyncSession = Depends(get_db),
) -> Response:
    try:
        from openpyxl import Workbook
    except ImportError as e:
        raise HTTPException(
            status_code=500,
            detail="openpyxl 패키지가 필요합니다. requirements.txt에 openpyxl을 추가하세요.",
        ) from e
    orch = OprDataMgmtOrchestrator(db)
    filename = await orch.build_opr_flat_export_filename(body, "xlsx")
    rows = await orch.collect_export_flat_rows(body)
    wb = Workbook()
    ws = wb.active
    ws.title = "opr_export"
    if rows:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h) for h in headers])
    else:
        ws.append(["no_data"])
    bio = BytesIO()
    wb.save(bio)
    return Response(
        content=bio.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition_attachment(filename)},
    )


@router.get(
    "/anchor-company",
    response_model=OprAnchorCompanyResponse,
    summary="본법인(124-81-50000) 회사 마스터 — Tier 0 상세 등",
)
async def opr_anchor_company(
    db: AsyncSession = Depends(get_db),
) -> OprAnchorCompanyResponse:
    return await OprDataMgmtOrchestrator(db).anchor_company()


@router.get(
    "/tier0-row-context",
    response_model=OprTier0RowContextResponse,
    summary="Tier 0 상세 — 고객/지사/제품/세부제품·기간·M-BOM·본법인 사업장",
    description=(
        "데이터뷰 카드 키 `card-{cust_branch_id}-{product_variant_id}-{idx}-{YYYY-MM}-tier0` "
        "에서 앞 두 ID로 조회합니다."
    ),
)
async def opr_tier0_row_context(
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id"),
    product_variant_id: int = Query(..., ge=1, description="opr_product_variants.id"),
    db: AsyncSession = Depends(get_db),
) -> OprTier0RowContextResponse:
    return await OprDataMgmtOrchestrator(db).tier0_row_context(
        cust_branch_id, product_variant_id
    )


def _parse_tier0_export_sheet_ids(sheets: str) -> set[int]:
    out: set[int] = set()
    for part in sheets.split(","):
        p = part.strip()
        if not p:
            continue
        try:
            out.add(int(p))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"잘못된 시트 ID: {p!r}",
            ) from None
    return out


@router.get(
    "/tier0/export.xlsx",
    summary="Tier0 XLSX — 기업기본·사업장·담당자·설비·사업장담당자·자재·에너지·생산·운송 시트 선택",
    response_class=Response,
)
async def opr_tier0_export_xlsx(
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id"),
    product_variant_id: int = Query(..., ge=1, description="opr_product_variants.id"),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    sheets: str = Query(
        "8,1,2,3,4,5,6,7,9",
        description=(
            "쉼표 구분 탭 ID: 8=기업기본정보(첫 시트 권장), 1=사업장정보, 2=담당자정보(IAM·X-Actor-User-Id 필요), "
            "3=설비정보, 4=사업장담당자, 5=자재, 6=에너지, 7=생산, 9=운송정보"
        ),
    ),
    x_actor_user_id: int | None = Header(None, alias="X-Actor-User-Id"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    sheet_ids = _parse_tier0_export_sheet_ids(sheets)
    if 2 in sheet_ids and x_actor_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="담당자 정보 시트(2)를 포함하려면 X-Actor-User-Id 헤더가 필요합니다.",
        )
    orch = OprDataMgmtOrchestrator(db)
    content, filename = await orch.tier0_export_xlsx_bytes(
        cust_branch_id=cust_branch_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        sheet_tab_ids=sheet_ids,
        actor_user_id=x_actor_user_id,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition_attachment(filename)},
    )


@router.post(
    "/tier0/import-preview",
    response_model=OprTier0ImportPreviewResponse,
    summary="Tier0 엑셀 미리보기 — export.xlsx 와 동일 포맷, DB 미반영",
)
async def opr_tier0_import_preview(
    file: UploadFile = File(..., description="다운로드한 tier0 xlsx"),
    db: AsyncSession = Depends(get_db),
) -> OprTier0ImportPreviewResponse:
    raw = await file.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="파일이 비어 있습니다.",
        )
    fn = (file.filename or "").lower()
    if not fn.endswith((".xlsx", ".xlsm")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="xlsx(xlsm) 파일만 업로드하세요.",
        )
    return OprDataMgmtOrchestrator(db).preview_tier0_factory_import_xlsx(raw)


@router.get(
    "/tier0/factory-data",
    response_model=OprTier0FactoryDataResponse,
    summary="Tier0 공장 입력 탭(4~7) DB 조회 — 화면 초기 로드",
)
async def opr_tier0_factory_data_get(
    cust_branch_id: int = Query(..., ge=1),
    product_variant_id: int = Query(..., ge=1),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    db: AsyncSession = Depends(get_db),
) -> OprTier0FactoryDataResponse:
    return await OprDataMgmtOrchestrator(db).get_tier0_factory_data(
        cust_branch_id=cust_branch_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
    )


@router.put(
    "/tier0/factory-data",
    response_model=OprTier0FactoryDataSaveResponse,
    summary="Tier0 공장 입력 탭(4~7) 저장 — ESG(PCF)만",
)
async def opr_tier0_factory_data_save(
    body: OprTier0FactoryDataSaveRequest,
    cust_branch_id: int = Query(..., ge=1),
    product_variant_id: int = Query(..., ge=1),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    team: str | None = Query(None, description="esg 또는 pcf 필수"),
    db: AsyncSession = Depends(get_db),
) -> OprTier0FactoryDataSaveResponse:
    return await OprDataMgmtOrchestrator(db).save_tier0_factory_data(
        cust_branch_id=cust_branch_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        team=_parse_team(team),
        body=body,
    )


@router.get(
    "/product-variants/{product_variant_id}/bom-period",
    response_model=BomAndPeriodBrief,
    summary="제품 변형 BOM 코드·프로젝트 기간(원천)",
)
async def opr_bom_period(
    product_variant_id: int,
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id (지사)"),
    db: AsyncSession = Depends(get_db),
) -> BomAndPeriodBrief:
    return await OprDataMgmtOrchestrator(db).get_bom_and_period(
        cust_branch_id, product_variant_id
    )


@router.get(
    "/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/overview",
    response_model=OprMonthlyOverviewResponse,
    summary="월별 티어 요약(2·4번 테이블)",
)
async def opr_monthly_overview(
    product_variant_id: int,
    reporting_year: int,
    reporting_month: int,
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id (지사)"),
    db: AsyncSession = Depends(get_db),
) -> OprMonthlyOverviewResponse:
    return await OprDataMgmtOrchestrator(db).monthly_overview(
        cust_branch_id, product_variant_id, reporting_year, reporting_month
    )


@router.get(
    "/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/pcf-readiness",
    response_model=OprPcfReadinessResponse,
    summary="PCF 산정 준비도 — 자사 입력·협력사 제출 집계",
)
async def opr_pcf_readiness(
    product_variant_id: int,
    reporting_year: int,
    reporting_month: int,
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id (지사)"),
    db: AsyncSession = Depends(get_db),
) -> OprPcfReadinessResponse:
    return await OprDataMgmtOrchestrator(db).pcf_readiness(
        cust_branch_id, product_variant_id, reporting_year, reporting_month
    )


@router.get(
    "/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/process-activities",
    response_model=OprProcessActivityListResponse,
    summary="공정 활동 데이터 조회(3번)",
    description="team=purchase(구매)면 열람만(저장 API는 403). team=esg 또는 pcf면 편집 가능.",
)
async def opr_list_process_activities(
    product_variant_id: int,
    reporting_year: int,
    reporting_month: int,
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id (지사)"),
    team: str | None = Query(None, description="purchase | esg | pcf"),
    db: AsyncSession = Depends(get_db),
) -> OprProcessActivityListResponse:
    return await OprDataMgmtOrchestrator(db).list_process_activities(
        cust_branch_id,
        product_variant_id,
        reporting_year,
        reporting_month,
        _parse_team(team),
    )


@router.put(
    "/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/process-activities",
    response_model=OprProcessActivitySaveResponse,
    summary="공정 활동 데이터 저장 — 검증·이상치 단계",
)
async def opr_save_process_activities(
    product_variant_id: int,
    reporting_year: int,
    reporting_month: int,
    body: OprProcessActivitySaveRequest,
    cust_branch_id: int = Query(..., ge=1, description="opr_cust_branches.id (지사)"),
    team: str | None = Query(None, description="esg 또는 pcf 필수(저장). purchase는 403."),
    db: AsyncSession = Depends(get_db),
) -> OprProcessActivitySaveResponse:
    return await OprDataMgmtOrchestrator(db).save_process_activities(
        cust_branch_id,
        product_variant_id,
        reporting_year,
        reporting_month,
        _parse_team(team),
        body,
    )


@router.get(
    "/projects/{project_id}/products/{product_id}/upstream-visible/suppliers/{child_supplier_id}/months/{reporting_year}/{reporting_month}",
    response_model=SupUpstreamVisibleResponse,
    summary="전송 완료 하위 협력사 입력·납품 열람 (원청 ESG)",
)
async def opr_upstream_visible_child_data(
    project_id: int,
    product_id: int,
    child_supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    product_variant_id: int = Query(..., ge=1, description="제품 변형(BOM) ID"),
    team: str | None = Query(None, description="esg 또는 pcf 필수"),
    db: AsyncSession = Depends(get_db),
) -> SupUpstreamVisibleResponse:
    if _parse_team(team) != OprTeam.ESG:
        raise HTTPException(
            status_code=403,
            detail="원청 ESG(pcf) 팀만 전송 완료 데이터를 열람할 수 있습니다.",
        )
    return await OprDataMgmtOrchestrator(db).get_upstream_visible_for_opr_esg(
        project_id=project_id,
        product_id=product_id,
        child_supplier_id=child_supplier_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        product_variant_id=product_variant_id,
    )
