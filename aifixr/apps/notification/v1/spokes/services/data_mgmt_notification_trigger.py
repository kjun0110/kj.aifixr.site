"""
data_mgmt → notification 연동 진입점 (타 앱에서 import).

허브 오케스트레이터를 직접 노출하지 않고, 순환 import·의존 방향을
`spokes/services` 한곳으로 모은다.

PCF `transfer/share` 성공 시 `on_pcf_transfer_completed` 가 조상·원청 알림을 보냄.
`on_sup_submission_submitted` 는 레거시(별도 연결 없으면 미사용).
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases import SupDataSubmission


async def on_pcf_transfer_completed(
    db: AsyncSession,
    *,
    child_supply_chain_node_id: int,
    submission: SupDataSubmission,
) -> int:
    """`transfer/share` 성공 후: 조상 협력사·원청 사용자 알림."""
    from aifixr.apps.notification.v1.hub.orchestrators.notification_orchestrator import (
        notification_orchestrator,
    )

    return await notification_orchestrator.notify_pcf_transfer_all_upstream(
        db,
        project_id=submission.project_id,
        child_supply_chain_node_id=child_supply_chain_node_id,
        submission=submission,
    )


async def on_sup_submission_submitted(db: AsyncSession, submission: SupDataSubmission) -> int:
    """직상위 열람이 열린 뒤 호출(연동 시). 동일 월·스코프 최초면 상위 체인 알림.

    제품: 열람 개시 = PCF 전송 완료에 맞추는 것이 자연스러움. 이름은 submission 레거시.
    현재 호출처 없음.
    """
    from aifixr.apps.notification.v1.hub.orchestrators.notification_orchestrator import (
        notification_orchestrator,
    )

    return await notification_orchestrator.notify_month_first_submitted_upstream(db, submission=submission)
