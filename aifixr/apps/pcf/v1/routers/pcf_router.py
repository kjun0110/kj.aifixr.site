"""
PCF 산정·이력·BOM·전송(상위 공유) API.
게이트웨이 → /api/pcf/...

제품 플로우: data_mgmt 「저장」(검증·이상치, 상위 미열람) → PCF 산정 → 본 앱 「전송」.
「전송」= `pcf_upstream_shares` 등으로 직상위 열람 개시(산정 내역 + 산정용 입력). 제출을 전송과 별도 단계로 두지 않음.
`/transfer/*` 는 협력사(SUP) 전용 — 원청(OPR)은 상위 전송 없음.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.invitation.v1.routers.invitation_deps import get_invitation_actor
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.apps.pcf.v1.hub.exceptions import PcfLogisticsIntegrationError
from aifixr.apps.pcf.v1.hub.orchestrators.pcf_orchestrator import PcfOrchestrator
from aifixr.apps.pcf.v1.models.transfers.pcf_api import (
    PcfLogisticsSegmentsOut,
    PcfReadinessOprOut,
    PcfReadinessSupplierOut,
    PcfRunDetailOut,
    PcfRunExecuteIn,
    PcfRunExecuteOut,
    PcfRunListItem,
    TransferReadinessOut,
    TransferShareIn,
    TransferShareOut,
)
from aifixr.apps.pcf.v1.routers.pcf_guards import (
    require_pcf_esg,
    require_pcf_esg_or_supplier,
    require_pcf_supplier,
)
from aifixr.apps.pcf.v1.spokes.services.pcf_excel_export import runs_to_workbook_bytes
from aifixr.core.database import get_db

router = APIRouter(prefix="/pcf", tags=["pcf"])


@router.get(
    "/bom-preview",
    summary="세부제품별 BOM·공급망 노드 미리보기 (원청 ESG·협력사)",
)
async def get_bom_preview(
    project_id: int = Query(..., ge=1),
    product_variant_id: int = Query(..., ge=1),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    orch = PcfOrchestrator(db)
    out = await orch.bom_preview(project_id, product_variant_id)
    if out is None:
        raise HTTPException(status_code=404, detail="세부제품을 찾을 수 없습니다.")
    return out


@router.get(
    "/readiness/opr",
    response_model=PcfReadinessOprOut,
    summary="원청 ESG: 1차 협력사 원청 전송(shared) 현황·산정 가능 여부",
)
async def get_readiness_opr(
    project_id: int = Query(..., ge=1),
    product_id: int = Query(..., ge=1),
    product_variant_id: int = Query(..., ge=1),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg(actor)
    orch = PcfOrchestrator(db)
    out = await orch.readiness_opr_esg(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
    )
    if out is None:
        raise HTTPException(status_code=400, detail="프로젝트·제품·세부제품 조합이 올바르지 않습니다.")
    return out


@router.get(
    "/readiness/supplier",
    response_model=PcfReadinessSupplierOut,
    summary="협력사: 하위 전송·자사 입력준비(after_outlier)·산정 가능 여부",
)
async def get_readiness_supplier(
    project_id: int = Query(..., ge=1),
    product_id: int | None = Query(
        default=None,
        ge=1,
        description="선택. supply_chain_node_id만 주면 노드·세부제품에서 유도",
    ),
    product_variant_id: int | None = Query(
        default=None,
        ge=1,
        description="선택. supply_chain_node_id만 주면 무시",
    ),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    supply_chain_node_id: int | None = Query(
        default=None,
        ge=1,
        description="본인 공급망 노드 ID(프로젝트 상세·모식도). 있으면 제품·세부제품 쿼리 없이 조회 가능",
    ),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    if supply_chain_node_id is None and (
        product_id is None or product_variant_id is None
    ):
        raise HTTPException(
            status_code=400,
            detail="supply_chain_node_id가 없으면 product_id와 product_variant_id가 필요합니다.",
        )
    orch = PcfOrchestrator(db)
    out = await orch.readiness_supplier(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        supplier_id=actor.supplier_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        supply_chain_node_id=supply_chain_node_id,
        actor_user_id=actor.user_id,
    )
    if out is None:
        raise HTTPException(
            status_code=404,
            detail="해당 공급망 노드를 찾을 수 없거나 프로젝트·협력사와 일치하지 않습니다.",
        )
    return out


@router.post(
    "/runs/execute/opr",
    response_model=PcfRunExecuteOut,
    summary="원청 ESG: PCF 산정 실행 (1차 전부 원청 전송 완료 시)",
)
async def post_run_execute_opr(
    body: PcfRunExecuteIn,
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg(actor)
    orch = PcfOrchestrator(db)
    out, err = await orch.execute_run_opr_esg(body, actor)
    if err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err)
    assert out is not None
    await db.commit()
    return out


@router.post(
    "/runs/execute/supplier",
    response_model=PcfRunExecuteOut,
    summary="협력사: PCF 산정 실행 (하위 전송 완료·자사 입력준비 완료 시)",
)
async def post_run_execute_supplier(
    body: PcfRunExecuteIn,
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_supplier(actor)
    orch = PcfOrchestrator(db)
    try:
        out, err = await orch.execute_run_supplier(body, actor)
    except PcfLogisticsIntegrationError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e
    if err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err)
    assert out is not None
    await db.commit()
    return out


@router.get(
    "/logistics/segments",
    response_model=PcfLogisticsSegmentsOut,
    summary="노드·연월별 운송 구간 Climatiq 산정 결과 목록",
)
async def get_logistics_segments(
    project_id: int = Query(..., ge=1),
    product_id: int = Query(..., ge=1),
    product_variant_id: int = Query(..., ge=1),
    supply_chain_node_id: int = Query(..., ge=1),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    orch = PcfOrchestrator(db)
    out, err = await orch.list_logistics_segments(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        supply_chain_node_id=supply_chain_node_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        actor=actor,
    )
    if err:
        if "본인 노드" in err or "협력사만" in err:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=err)
        raise HTTPException(status_code=404, detail=err)
    assert out is not None
    return out


@router.get(
    "/runs",
    response_model=list[PcfRunListItem],
    summary="산정 이력 목록 (원청: 프로젝트 단위 / 협력사: 본인 노드 실행만)",
)
async def list_runs(
    project_id: int = Query(..., ge=1),
    product_id: int | None = Query(None, ge=1),
    product_variant_id: int | None = Query(None, ge=1),
    reporting_year: int | None = Query(None, ge=2000, le=2100),
    reporting_month: int | None = Query(None, ge=1, le=12),
    supply_chain_node_id: int | None = Query(
        default=None,
        ge=1,
        description="복수 초대 시 본인 공급망 노드 ID",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    orch = PcfOrchestrator(db)
    subject_node: int | None = None
    if actor.user_type == IamUserType.SUP.value:
        if actor.supplier_id is None:
            raise HTTPException(
                status_code=403,
                detail="협력사 프로필이 없습니다.",
            )
        if supply_chain_node_id is not None:
            subject_node = await orch.supplier_subject_node_id(
                project_id,
                product_variant_id,
                actor.supplier_id,
                supply_chain_node_id,
                actor_user_id=actor.user_id,
            )
        else:
            if product_variant_id is None:
                raise HTTPException(
                    status_code=400,
                    detail="협력사는 supply_chain_node_id 또는 product_variant_id를 지정해야 이력을 조회할 수 있습니다.",
                )
            subject_node = await orch.supplier_subject_node_id(
                project_id,
                product_variant_id,
                actor.supplier_id,
                None,
                actor_user_id=actor.user_id,
            )
        if subject_node is None:
            raise HTTPException(
                status_code=404,
                detail="해당 공급망 노드를 찾을 수 없거나 프로젝트·협력사와 일치하지 않습니다.",
            )
    runs = await orch.list_runs(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        subject_node_id=subject_node if actor.user_type == IamUserType.SUP.value else None,
        only_opr_executed_runs=actor.user_type == IamUserType.OPR.value,
        limit=limit,
        offset=offset,
    )
    return runs


@router.get(
    "/runs/{run_id}",
    response_model=PcfRunDetailOut,
    summary="산정 실행 단건 상세(분야별 배출 포함)",
)
async def get_run_detail(
    run_id: int,
    project_id: int = Query(..., ge=1),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    orch = PcfOrchestrator(db)
    out, err = await orch.get_run_detail(run_id=run_id, project_id=project_id, actor=actor)
    if err:
        if "권한" in err:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=err)
        raise HTTPException(status_code=404, detail=err)
    assert out is not None
    return out


@router.get(
    "/runs/export",
    summary="산정 이력 엑셀보내기",
    response_class=Response,
)
async def export_runs_excel(
    project_id: int = Query(..., ge=1),
    product_id: int | None = Query(None, ge=1),
    product_variant_id: int | None = Query(None, ge=1),
    reporting_year: int | None = Query(None, ge=2000, le=2100),
    reporting_month: int | None = Query(None, ge=1, le=12),
    supply_chain_node_id: int | None = Query(default=None, ge=1),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_esg_or_supplier(actor)
    orch = PcfOrchestrator(db)
    subject_node: int | None = None
    if actor.user_type == IamUserType.SUP.value:
        if actor.supplier_id is None:
            raise HTTPException(
                status_code=403,
                detail="협력사 프로필이 없습니다.",
            )
        if supply_chain_node_id is not None:
            subject_node = await orch.supplier_subject_node_id(
                project_id,
                product_variant_id,
                actor.supplier_id,
                supply_chain_node_id,
                actor_user_id=actor.user_id,
            )
        else:
            if product_variant_id is None:
                raise HTTPException(
                    status_code=400,
                    detail="협력사는 supply_chain_node_id 또는 product_variant_id를 지정해야 합니다.",
                )
            subject_node = await orch.supplier_subject_node_id(
                project_id,
                product_variant_id,
                actor.supplier_id,
                None,
                actor_user_id=actor.user_id,
            )
        if subject_node is None:
            raise HTTPException(
                status_code=404,
                detail="해당 공급망 노드를 찾을 수 없거나 프로젝트·협력사와 일치하지 않습니다.",
            )
    runs = await orch.list_runs(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        subject_node_id=subject_node if actor.user_type == IamUserType.SUP.value else None,
        only_opr_executed_runs=actor.user_type == IamUserType.OPR.value,
        limit=500,
        offset=0,
    )
    data = runs_to_workbook_bytes(runs)
    filename = f"pcf_runs_{project_id}.xlsx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/transfer/readiness",
    response_model=TransferReadinessOut,
    summary="협력사: 상위 전송 준비 상태",
)
async def get_transfer_readiness(
    project_id: int = Query(..., ge=1),
    product_id: int | None = Query(default=None, ge=1),
    product_variant_id: int | None = Query(default=None, ge=1),
    reporting_year: int = Query(..., ge=2000, le=2100),
    reporting_month: int = Query(..., ge=1, le=12),
    supply_chain_node_id: int | None = Query(default=None, ge=1),
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_supplier(actor)
    if actor.supplier_id is None:
        raise HTTPException(status_code=403, detail="협력사 프로필이 없습니다.")
    if supply_chain_node_id is None and (
        product_id is None or product_variant_id is None
    ):
        raise HTTPException(
            status_code=400,
            detail="supply_chain_node_id가 없으면 product_id와 product_variant_id가 필요합니다.",
        )
    orch = PcfOrchestrator(db)
    out = await orch.transfer_readiness(
        project_id=project_id,
        product_id=product_id,
        product_variant_id=product_variant_id,
        supplier_id=actor.supplier_id,
        reporting_year=reporting_year,
        reporting_month=reporting_month,
        supply_chain_node_id=supply_chain_node_id,
        actor_user_id=actor.user_id,
    )
    if out is None:
        # 노드 미해석 등 — 404는 브라우저 네트워크 탭에 빨간 오류로만 남으므로, 전송 불가 상태로 200 응답
        scn = supply_chain_node_id if supply_chain_node_id is not None else 1
        pid = product_id if product_id is not None else 1
        pvid = product_variant_id if product_variant_id is not None else 1
        return TransferReadinessOut(
            project_id=project_id,
            product_id=pid,
            product_variant_id=pvid,
            supply_chain_node_id=scn,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
            own_pcf_input_ready=False,
            all_children_transferred=False,
            pcf_calculation_done=False,
            can_transfer=False,
            already_transferred=False,
        )
    return out


@router.post(
    "/transfer/share",
    response_model=TransferShareOut,
    summary="협력사: 직상위 차사로 데이터 패키지 전송 (pcf_upstream_shares)",
)
async def post_transfer_share(
    body: TransferShareIn,
    actor: InvitationActorContext = Depends(get_invitation_actor),
    db: AsyncSession = Depends(get_db),
):
    require_pcf_supplier(actor)
    assert actor.supplier_id is not None
    orch = PcfOrchestrator(db)
    out, err = await orch.transfer_share_to_parent(
        project_id=body.project_id,
        product_id=body.product_id,
        product_variant_id=body.product_variant_id,
        supplier_id=actor.supplier_id,
        reporting_year=body.reporting_year,
        reporting_month=body.reporting_month,
        result_kind=body.result_kind,
        supply_chain_node_id=body.supply_chain_node_id,
        actor_user_id=actor.user_id,
    )
    if err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err)
    assert out is not None
    await db.commit()
    return out


@router.get("/health", summary="PCF 모듈 헬스")
async def pcf_health() -> dict[str, str]:
    return {"module": "pcf", "status": "ok"}
