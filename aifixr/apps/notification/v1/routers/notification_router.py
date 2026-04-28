from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.hub.repositories.signup_request_repository import SignupRequestRepository
from aifixr.apps.iam.v1.models.enums import IamUserType
from aifixr.apps.notification.v1.hub.orchestrators.notification_orchestrator import notification_orchestrator
from aifixr.apps.notification.v1.routers.notification_deps import (
    NotificationActorContext,
    get_notification_actor,
)
from aifixr.apps.notification.v1.models.transfers.notification_api import (
    DeliverySettingIn,
    DeliverySettingOut,
    ModificationRequestCreateIn,
    ModificationRequestCreateOut,
    NotificationOut,
)
from aifixr.core.database import get_db

router = APIRouter(prefix="/notification", tags=["notification"])


@router.get("/items", response_model=list[NotificationOut])
async def list_my_notifications(
    unread_only: bool = Query(False),
    notification_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    actor: NotificationActorContext = Depends(get_notification_actor),
    db: AsyncSession = Depends(get_db),
):
    rows = await notification_orchestrator.list_notifications(
        db,
        actor.user_id,
        unread_only=unread_only,
        notification_type=notification_type,
        limit=limit,
        offset=offset,
    )
    sr_ids = list({r.signup_request_id for r in rows if r.signup_request_id is not None})
    status_map: dict[int, str] = {}
    if sr_ids:
        status_map = await SignupRequestRepository(db).get_status_map_for_ids(sr_ids)
    out: list[NotificationOut] = []
    for row in rows:
        st = status_map.get(row.signup_request_id) if row.signup_request_id is not None else None
        base = NotificationOut.model_validate(row)
        if st is not None:
            base = base.model_copy(update={"signup_request_status": st})
        out.append(base)
    return out


@router.post("/items/{notification_id}/read", response_model=NotificationOut)
async def mark_notification_read(
    notification_id: int,
    actor: NotificationActorContext = Depends(get_notification_actor),
    db: AsyncSession = Depends(get_db),
):
    row = await notification_orchestrator.mark_read(db, notification_id, actor.user_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="알림을 찾을 수 없습니다.")
    return NotificationOut.model_validate(row)


@router.get("/delivery-settings", response_model=DeliverySettingOut | None)
async def get_delivery_settings(
    actor: NotificationActorContext = Depends(get_notification_actor),
    db: AsyncSession = Depends(get_db),
):
    s = await notification_orchestrator.get_delivery_setting(db, actor.user_id)
    return DeliverySettingOut.model_validate(s) if s else None


@router.put("/delivery-settings", response_model=DeliverySettingOut)
async def put_delivery_settings(
    body: DeliverySettingIn,
    actor: NotificationActorContext = Depends(get_notification_actor),
    db: AsyncSession = Depends(get_db),
):
    s = await notification_orchestrator.put_delivery_setting(
        db,
        actor.user_id,
        slack_webhook_url=body.slack_webhook_url,
        notification_email=body.notification_email,
    )
    return DeliverySettingOut.model_validate(s)


@router.post("/modification-requests", response_model=ModificationRequestCreateOut)
async def create_modification_request(
    body: ModificationRequestCreateIn,
    actor: NotificationActorContext = Depends(get_notification_actor),
    db: AsyncSession = Depends(get_db),
):
    actor_is_opr = actor.user_type == IamUserType.OPR.value
    from_supplier_id: int | None = None if actor_is_opr else actor.supplier_id
    if not actor_is_opr and from_supplier_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="협력사 프로필이 없습니다.")
    req_id, nids = await notification_orchestrator.create_modification_request_and_notify(
        db,
        project_id=body.project_id,
        product_variant_id=body.product_variant_id,
        from_supplier_id=from_supplier_id,
        to_supplier_id=body.to_supplier_id,
        content=body.content,
        actor_is_opr=actor_is_opr,
    )
    return ModificationRequestCreateOut(modification_request_id=req_id, notification_ids=nids)
