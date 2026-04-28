"""
협력사(SUP) 데이터 관리 API.
프론트 → 게이트웨이 → /api/data-mgmt/sup/...
"""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.hub.orchestrators import SupDataMgmtOrchestrator
from aifixr.apps.data_mgmt.v1.models.transfers.opr_tier0_factory import (
    OprTier0ImportPreviewResponse,
)
from aifixr.apps.data_mgmt.v1.models.transfers import (
    DataRequestCreateBody,
    DataRequestCreateResponse,
    DataRequestTargetCompleteBody,
    DataRequestTargetCompleteResponse,
    DataRequestTargetNavigationResponse,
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
from aifixr.core.database import get_db
from aifixr.apps.data_mgmt.v1.spokes.services.data_request_service import DataRequestService
from aifixr.apps.data_mgmt.v1.spokes.services.opr_tier0_excel_import_service import (
    parse_tier0_import_xlsx_bytes,
)

router = APIRouter(prefix="/sup", tags=["data-mgmt-sup"])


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


def _parse_sup_export_sheet_ids(sheets: str) -> set[int]:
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


@router.post(
    "/data-requests",
    response_model=DataRequestCreateResponse,
    summary="데이터 요청 생성(협력사)",
)
async def sup_create_data_request(
    body: DataRequestCreateBody,
    db: AsyncSession = Depends(get_db),
) -> DataRequestCreateResponse:
    return await DataRequestService(db).create_request(body, requester_owner_type="sup")


@router.post(
    "/data-requests/targets/{target_id}/complete",
    response_model=DataRequestTargetCompleteResponse,
    summary="요청 대상 회신 완료(부분산정 전송)",
)
async def sup_complete_data_request_target(
    target_id: int,
    body: DataRequestTargetCompleteBody,
    db: AsyncSession = Depends(get_db),
) -> DataRequestTargetCompleteResponse:
    return await DataRequestService(db).complete_target(target_id, body)


@router.get(
    "/data-requests/targets/{target_id}/navigation",
    response_model=DataRequestTargetNavigationResponse,
    summary="데이터 요청 대상 → 프로젝트·연월 네비게이션(알림 수신자)",
)
async def sup_data_request_target_navigation(
    target_id: int,
    supplier_id: int = Query(..., ge=1, description="수신 협력사(opr_suppliers.id) — 대상과 일치해야 함"),
    db: AsyncSession = Depends(get_db),
) -> DataRequestTargetNavigationResponse:
    return await DataRequestService(db).get_target_navigation_for_supplier(
        target_id,
        viewer_supplier_id=supplier_id,
    )


@router.get(
    "/suppliers/{supplier_id}/project-cards",
    response_model=list[SupProjectCardItem],
    summary="프로젝트 카드 목록(5번)",
    description="초대·프로젝트 연동은 invitation 등과 합칠 때 확장. 현재는 공급망 노드 기준 distinct(프로젝트,제품).",
)
async def sup_project_cards(
    supplier_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[SupProjectCardItem]:
    return await SupDataMgmtOrchestrator(db).list_project_cards(supplier_id)


@router.get(
    "/projects/{project_id}/products/{product_id}/context",
    response_model=SupProjectContextResponse,
    summary="프로젝트·제품 진입 컨텍스트(차수 등)",
)
async def sup_project_context(
    project_id: int,
    product_id: int,
    supplier_id: int = Query(..., ge=1, description="로그인 협력사(opr_suppliers.id)"),
    db: AsyncSession = Depends(get_db),
) -> SupProjectContextResponse:
    return await SupDataMgmtOrchestrator(db).get_project_context(project_id, product_id, supplier_id)


@router.post(
    "/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/supply-chain/tree",
    response_model=SupSupplyChainTreeNode,
    summary="공급망 트리(7번)",
)
async def sup_supply_chain_tree(
    project_id: int,
    product_id: int,
    supplier_id: int,
    body: SupSupplyChainTreeRequest,
    db: AsyncSession = Depends(get_db),
) -> SupSupplyChainTreeNode:
    return await SupDataMgmtOrchestrator(db).build_supply_chain_tree(
        project_id, product_id, supplier_id, body
    )


@router.post(
    "/request-lower-tier",
    response_model=SupRequestLowerTierResponse,
    summary="하위 협력사 데이터 요청(알림은 notification 앱)",
)
async def sup_request_lower_tier(
    body: SupRequestLowerTierBody,
    db: AsyncSession = Depends(get_db),
) -> SupRequestLowerTierResponse:
    return await SupDataMgmtOrchestrator(db).request_lower_tier(body)


@router.get(
    "/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/detail",
    response_model=SupDetailResponse,
    summary="상세(8번) — 식별/사업장/담당자는 열람 중심",
)
async def sup_detail(
    project_id: int,
    product_id: int,
    supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    product_variant_id: int | None = Query(
        None,
        ge=1,
        description="세부제품(변형) ID. 지정 시 해당 월에 저장된 납품·자재·에너지·운송 행을 함께 반환합니다.",
    ),
    db: AsyncSession = Depends(get_db),
) -> SupDetailResponse:
    return await SupDataMgmtOrchestrator(db).get_detail(
        project_id,
        product_id,
        supplier_id,
        reporting_year,
        reporting_month,
        product_variant_id=product_variant_id,
    )


@router.put(
    "/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/save",
    response_model=SupSaveResponse,
    summary="납품·활동 데이터 저장 — 검증만(상위 전송은 PCF)",
)
async def sup_save(
    project_id: int,
    product_id: int,
    supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    body: SupSaveDeliveredAndActivitiesRequest,
    db: AsyncSession = Depends(get_db),
) -> SupSaveResponse:
    return await SupDataMgmtOrchestrator(db).save_delivered_and_activities(
        project_id, product_id, supplier_id, reporting_year, reporting_month, body
    )


@router.post(
    "/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/import-preview",
    response_model=OprTier0ImportPreviewResponse,
    summary="월별 엑셀 미리보기 — Tier0/협력사 export와 동일 워크북 파싱(DB 미반영)",
)
async def sup_monthly_import_preview(
    project_id: int,
    product_id: int,
    supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    file: UploadFile = File(...),
) -> OprTier0ImportPreviewResponse:
    # 경로는 인증·감사 스코프용; 파싱은 파일 내용만 사용(원청 tier0/import-preview 와 동일 엔진)
    _ = (project_id, product_id, supplier_id, reporting_year, reporting_month)
    raw = await file.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="파일이 비었습니다.",
        )
    try:
        return parse_tier0_import_xlsx_bytes(raw)
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"엑셀을 읽을 수 없습니다: {e}",
        ) from e


@router.get(
    "/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/export.xlsx",
    summary="협력사 데이터 — Tier0와 동일 포맷 XLSX(프로젝트·세부제품·연월 스코프)",
    response_class=Response,
)
async def sup_monthly_export_xlsx(
    project_id: int,
    product_id: int,
    supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    product_variant_id: int | None = Query(
        None,
        ge=1,
        description="세부제품(opr_product_variants.id). 생략 시 해당 제품의 첫 변형",
    ),
    sheets: str = Query(
        "8,1,2,3,4,5,6,7,9",
        description=(
            "쉼표 구분 탭 ID: 8=기업기본정보, 1=사업장정보, 2=담당자정보, 3=설비정보(빈 시트), "
            "4=사업장담당자(빈 시트), 5=자재, 6=에너지, 7=생산(납품), 9=운송정보"
        ),
    ),
    filename_hint: str | None = Query(
        None,
        max_length=400,
        description="납품 제품명이 없을 때 파일명에 쓸 표시 라벨(예: 프로젝트 헤더의 납품 품목명)",
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    sheet_ids = _parse_sup_export_sheet_ids(sheets)
    content, filename = await SupDataMgmtOrchestrator(db).sup_tier0_style_export_xlsx_bytes(
        project_id=project_id,
        product_id=product_id,
        supplier_id=supplier_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        product_variant_id=product_variant_id,
        sheet_tab_ids=sheet_ids,
        filename_hint=filename_hint,
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition_attachment(filename)},
    )


@router.get(
    "/projects/{project_id}/products/{product_id}/upstream-visible/suppliers/{child_supplier_id}/months/{reporting_year}/{reporting_month}",
    response_model=SupUpstreamVisibleResponse,
    summary="전송 완료 하위 협력사 데이터 열람 (상위 협력사)",
)
async def sup_upstream_visible_child_data(
    project_id: int,
    product_id: int,
    child_supplier_id: int,
    reporting_year: int,
    reporting_month: int,
    viewer_supplier_id: int = Query(..., ge=1, description="열람하는 상위 협력사 opr_suppliers.id"),
    product_variant_id: int = Query(..., ge=1, description="제품 변형(BOM) ID"),
    db: AsyncSession = Depends(get_db),
) -> SupUpstreamVisibleResponse:
    if viewer_supplier_id == child_supplier_id:
        raise HTTPException(status_code=400, detail="하위와 동일한 협력사입니다.")
    return await SupDataMgmtOrchestrator(db).get_upstream_visible_for_supplier(
        project_id=project_id,
        product_id=product_id,
        viewer_supplier_id=viewer_supplier_id,
        child_supplier_id=child_supplier_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        product_variant_id=product_variant_id,
    )
