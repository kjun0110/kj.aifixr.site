from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.data_mgmt.v1.models.bases import SupDataSubmission
from aifixr.apps.data_mgmt.v1.models.enums import SupSubmissionStatus
from aifixr.apps.invitation.v1.models.bases import InvInvitation
from aifixr.apps.invitation.v1.spokes.services.email.invitation_email_sender import (
    get_invitation_email_sender,
)
from aifixr.apps.notification.v1.hub.repositories import (
    DeliverySettingRepository,
    ModificationRequestRepository,
    NotificationRepository,
    ReminderRunRepository,
)
from aifixr.apps.notification.v1.spokes.services.modification_permission import can_send_modification_request
from aifixr.apps.notification.v1.spokes.services.supply_chain_user_resolver import (
    list_active_opr_user_ids,
    list_all_reminder_candidate_user_ids,
    list_all_upstream_user_ids_for_pcf_transfer,
    list_upstream_user_ids_for_invitation_parent,
    list_user_ids_for_supplier_project,
)
from aifixr.apps.notification.v1.models.enums import NotificationType
from aifixr.apps.notification.v1.spokes.services.delivery_service import deliver_nt_notification_safe
from aifixr.apps.supply_chain.v1.models.bases import (
    Product,
    ProductVariant,
    Project,
    Supplier,
    SupplyChainNode,
)

logger = logging.getLogger(__name__)


def _quarter_key(d: date) -> tuple[int, int]:
    """date → (year, quarter 1-4) for previous calendar quarter relative to reminder."""
    # 4/15 → remind Q1 (Jan-Mar) of same year
    if d.month == 1 and d.day == 15:
        return d.year - 1, 4
    if d.month == 4 and d.day == 15:
        return d.year, 1
    if d.month == 7 and d.day == 15:
        return d.year, 2
    if d.month == 10 and d.day == 15:
        return d.year, 3
    return d.year, (d.month - 1) // 3 + 1


def _months_for_quarter(year: int, quarter: int) -> list[tuple[int, int]]:
    start = (quarter - 1) * 3 + 1
    return [(year, start), (year, start + 1), (year, start + 2)]


def _tier_korean(tier: int) -> str:
    if tier < 1:
        return "1"
    if tier > 9:
        return str(tier)
    return str(tier)


class NotificationOrchestrator:
    async def broadcast_signup_approved(
        self,
        db: AsyncSession,
        *,
        invitation: InvInvitation,
        approved_company_name: str,
        approved_tier: int,
    ) -> int:
        uids = await list_upstream_user_ids_for_invitation_parent(
            db,
            project_id=invitation.project_id,
            parent_supply_chain_node_id=invitation.parent_supply_chain_node_id,
        )
        uids |= await list_active_opr_user_ids(db)
        proj = await db.get(Project, invitation.project_id)
        p_name = (proj.name if proj else f"프로젝트#{invitation.project_id}") or "프로젝트"
        tk = _tier_korean(int(approved_tier))
        company = (approved_company_name or "협력사").strip() or "협력사"
        title = "협력사 공급망 진입"
        body = f"「{p_name}」에 「{company}」이(가) {tk}차 협력사로 진입하였습니다."
        repo = NotificationRepository(db)
        n = 0
        for uid in uids:
            row = await repo.create(
                recipient_user_id=uid,
                notification_type=NotificationType.SIGNUP_APPROVED_BROADCAST.value,
                title=title,
                body=body,
                invitation_id=invitation.id,
            )
            await deliver_nt_notification_safe(db, row)
            n += 1
        return n

    async def notify_signup_rejected(
        self,
        db: AsyncSession,
        *,
        recipient_email: str,
        reason: str | None,
    ) -> None:
        try:
            sender = get_invitation_email_sender()
            base = (
                "프로젝트·제품 공급망 진입 요청이 반려되었습니다. "
                "계정(로그인)은 유지되며, 이 초대에 해당하는 프로젝트·제품 메뉴는 제공되지 않습니다."
            )
            detail = f"\n\n사유: {reason}" if reason else ""
            await sender.send_invitation_email(
                to_email=recipient_email,
                subject="[KJ] 프로젝트 진입 요청 반려",
                text_body=base + detail,
            )
        except Exception:
            logger.exception("반려 메일 발송 실패")

    async def notify_month_first_submitted_upstream(
        self,
        db: AsyncSession,
        *,
        submission: SupDataSubmission,
    ) -> int:
        cnt = await db.scalar(
            select(func.count())
            .select_from(SupDataSubmission)
            .where(
                SupDataSubmission.supply_chain_node_id
                == submission.supply_chain_node_id,
                SupDataSubmission.reporting_year == submission.reporting_year,
                SupDataSubmission.reporting_month == submission.reporting_month,
                SupDataSubmission.status == SupSubmissionStatus.SUBMITTED.value,
                SupDataSubmission.id != submission.id,
            )
        )
        if cnt and cnt > 0:
            return 0

        subq = select(ProductVariant.id).where(ProductVariant.product_id == submission.product_id)
        r = await db.execute(
            select(SupplyChainNode)
            .where(
                SupplyChainNode.product_variant_id.in_(subq),
                SupplyChainNode.supplier_id == submission.supplier_id,
            )
            .limit(1)
        )
        node = r.scalar_one_or_none()
        parent_id = node.supply_chain_node_id if node else None
        uids = await list_upstream_user_ids_for_invitation_parent(
            db,
            project_id=submission.project_id,
            parent_supply_chain_node_id=parent_id,
        )
        srow = await db.get(Supplier, submission.supplier_id)
        sname = srow.name if srow else f"협력사#{submission.supplier_id}"
        proj = await db.get(Project, submission.project_id)
        prod = await db.get(Product, submission.product_id)
        p_name = proj.name if proj else ""
        pr_name = prod.name if prod else ""
        title = "데이터 전송 알림"
        body = (
            f"프로젝트「{p_name}」제품「{pr_name}」의 {sname}이(가) "
            f"{submission.reporting_year}년 {submission.reporting_month}월 데이터를 전송했습니다."
        )
        repo = NotificationRepository(db)
        n = 0
        for uid in uids:
            row = await repo.create(
                recipient_user_id=uid,
                notification_type=NotificationType.DATA_MONTH_FIRST_SUBMITTED_UPSTREAM.value,
                title=title,
                body=body,
                sup_data_submission_id=submission.id,
            )
            await deliver_nt_notification_safe(db, row)
            n += 1
        return n

    async def notify_pcf_transfer_all_upstream(
        self,
        db: AsyncSession,
        *,
        project_id: int,
        child_supply_chain_node_id: int,
        submission: SupDataSubmission,
    ) -> int:
        """PCF 전송 완료 시 조상 협력사 + 원청 사용자에게 알림."""
        uids = await list_all_upstream_user_ids_for_pcf_transfer(
            db,
            project_id=project_id,
            child_supply_chain_node_id=child_supply_chain_node_id,
        )
        srow = await db.get(Supplier, submission.supplier_id)
        sname = srow.name if srow else f"협력사#{submission.supplier_id}"
        proj = await db.get(Project, submission.project_id)
        prod = await db.get(Product, submission.product_id)
        p_name = proj.name if proj else ""
        pr_name = prod.name if prod else ""
        title = "PCF·데이터 전송 알림"
        body = (
            f"프로젝트「{p_name}」제품「{pr_name}」의 {sname}이(가) "
            f"{submission.reporting_year}년 {submission.reporting_month}월 "
            "데이터·산정 패키지를 상위로 전송했습니다."
        )
        repo = NotificationRepository(db)
        n = 0
        for uid in uids:
            row = await repo.create(
                recipient_user_id=uid,
                notification_type=NotificationType.PCF_TRANSFER_UPSTREAM.value,
                title=title,
                body=body,
                sup_data_submission_id=submission.id,
            )
            await deliver_nt_notification_safe(db, row)
            n += 1
        return n

    async def create_modification_request_and_notify(
        self,
        db: AsyncSession,
        *,
        project_id: int,
        product_variant_id: int,
        from_supplier_id: int | None,
        to_supplier_id: int,
        content: str,
        actor_is_opr: bool,
    ) -> tuple[int, list[int]]:
        ok = await can_send_modification_request(
            db,
            product_variant_id=product_variant_id,
            from_supplier_id=from_supplier_id,
            to_supplier_id=to_supplier_id,
            actor_is_opr=actor_is_opr,
        )
        if not ok:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="수정요청 권한이 없습니다.")
        mrepo = ModificationRequestRepository(db)
        req = await mrepo.create(
            project_id=project_id,
            product_variant_id=product_variant_id,
            from_supplier_id=from_supplier_id,
            to_supplier_id=to_supplier_id,
            content=content,
        )
        notify_ids: list[int] = []
        repo = NotificationRepository(db)
        for uid in await list_user_ids_for_supplier_project(db, project_id, to_supplier_id):
            row = await repo.create(
                recipient_user_id=uid,
                notification_type=NotificationType.MODIFICATION_REQUEST.value,
                title="데이터 수정 요청",
                body=content,
                reference_type="modification_request",
                reference_id=str(req.id),
            )
            await deliver_nt_notification_safe(db, row)
            notify_ids.append(row.id)
        return req.id, notify_ids

    async def supplier_ids_completed_quarter(
        self,
        db: AsyncSession,
        *,
        year: int,
        quarter: int,
    ) -> set[int]:
        """해당 연도·쿼터 3개월 모두 submitted 인 supplier_id (프로젝트·제품 무관 집계, MVP)."""
        months = _months_for_quarter(year, quarter)
        res = await db.execute(select(SupDataSubmission.supplier_id).distinct())
        sids = [row[0] for row in res.all()]
        completed: set[int] = set()
        for sid in sids:
            ok = True
            for y, m in months:
                c = await db.scalar(
                    select(func.count())
                    .select_from(SupDataSubmission)
                    .where(
                        SupDataSubmission.supplier_id == sid,
                        SupDataSubmission.reporting_year == y,
                        SupDataSubmission.reporting_month == m,
                        SupDataSubmission.status == SupSubmissionStatus.SUBMITTED.value,
                    )
                )
                if not c:
                    ok = False
                    break
            if ok:
                completed.add(sid)
        return completed

    async def run_reminders(self, db: AsyncSession, target_date: Optional[date] = None) -> int:
        d = target_date or date.today()
        rrepo = ReminderRunRepository(db)
        nrepo = NotificationRepository(db)
        created = 0

        if d.day == 1:
            prev_month = d.month - 1 or 12
            prev_year = d.year if d.month > 1 else d.year - 1
            uids = await list_all_reminder_candidate_user_ids(db)
            title = "전월 데이터 입력 안내"
            body = (
                "매월 1일 자동 알림: 전월데이터 입력을 진행해주세요. "
                f"대상 기간은 {prev_year}년 {prev_month}월입니다."
            )
            for uid in uids:
                dk = f"monthly_prev:{d.year}-{d.month:02d}:u{uid}"
                if await rrepo.exists(dk):
                    continue
                await rrepo.record(dk)
                row = await nrepo.create(
                    recipient_user_id=uid,
                    notification_type=NotificationType.REMINDER_MONTHLY.value,
                    title=title,
                    body=body,
                )
                await deliver_nt_notification_safe(db, row)
                created += 1

        if d.month in (1, 4, 7, 10) and d.day == 15:
            q_year, q = _quarter_key(d)
            q_label = f"{q_year}-Q{q}"
            excluded = await self.supplier_ids_completed_quarter(db, year=q_year, quarter=q)
            from aifixr.apps.iam.v1.models.bases import IamSupplierProfile, IamUser

            r = await db.execute(
                select(IamUser.id, IamSupplierProfile.supplier_id)
                .outerjoin(IamSupplierProfile, IamSupplierProfile.user_id == IamUser.id)
                .where(IamUser.is_active.is_(True))
            )
            targets: list[int] = []
            for uid, sup_id in r.all():
                if sup_id is not None and sup_id in excluded:
                    continue
                targets.append(uid)

            for uid in targets:
                dk = f"quarter:{q_label}:u{uid}"
                if await rrepo.exists(dk):
                    continue
                await rrepo.record(dk)
                row = await nrepo.create(
                    recipient_user_id=uid,
                    notification_type=NotificationType.REMINDER_QUARTER.value,
                    title="분기 데이터 입력 안내",
                    body=f"분기({q_label}) 데이터를 이번 달 말일까지 입력을 완료해 주세요.",
                )
                await deliver_nt_notification_safe(db, row)
                created += 1

        return created

    async def list_notifications(
        self,
        db: AsyncSession,
        recipient_user_id: int,
        *,
        unread_only: bool = False,
        notification_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ):
        return await NotificationRepository(db).list_for_recipient(
            recipient_user_id,
            unread_only=unread_only,
            notification_type=notification_type,
            limit=limit,
            offset=offset,
        )

    async def mark_read(
        self,
        db: AsyncSession,
        notification_id: int,
        recipient_user_id: int,
    ):
        return await NotificationRepository(db).mark_read(notification_id, recipient_user_id)

    async def mark_signup_submitted_read_by_signup_request(
        self,
        db: AsyncSession,
        signup_request_id: int,
    ) -> int:
        return await NotificationRepository(db).mark_signup_submitted_read_by_signup_request(
            signup_request_id
        )

    async def put_delivery_setting(
        self,
        db: AsyncSession,
        user_id: int,
        *,
        slack_webhook_url: str | None = None,
        notification_email: str | None = None,
    ):
        return await DeliverySettingRepository(db).upsert(
            user_id,
            slack_webhook_url=slack_webhook_url,
            notification_email=notification_email,
        )

    async def get_delivery_setting(self, db: AsyncSession, user_id: int):
        return await DeliverySettingRepository(db).get_by_user(user_id)


notification_orchestrator = NotificationOrchestrator()
