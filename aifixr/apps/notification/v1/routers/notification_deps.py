"""
알림 API용 FastAPI Depends.

JWT 연동 전까지 `X-Actor-User-Id` 규약은 invitation 액터와 동일합니다.
알림 전용 분기(예: JWT, 스코프)는 이 파일에서만 확장하면 됩니다.
"""
from __future__ import annotations

from aifixr.apps.invitation.v1.models.transfers import InvitationActorContext
from aifixr.apps.invitation.v1.routers.invitation_deps import get_invitation_actor

# 타입·의존성 주입용 공개 이름 (라우터는 invitation 경로를 직접 import 하지 않음)
NotificationActorContext = InvitationActorContext
get_notification_actor = get_invitation_actor

__all__ = ["NotificationActorContext", "get_notification_actor"]
