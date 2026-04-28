"""
초대·공통 액터 컨텍스트 (VO/경계 값). JWT 전까지 X-Actor-User-Id로 식별된 사용자 스냅샷.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InvitationActorContext:
    user_id: int
    user_type: str
    opr_department: str | None
    supplier_id: int | None
