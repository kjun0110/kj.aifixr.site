"""가입 신청 승인/반려 (초대한 직상위 담당자)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.iam.v1.hub.repositories import (
    InvitationRepository,
    SignupRequestRepository,
    SupProfileRepository,
    UserOAuthAccountRepository,
    UserRepository,
)
from aifixr.apps.iam.v1.models.enums import IamSignupRequestStatus
from aifixr.apps.invitation.v1.models.enums import InvitationStatus
from aifixr.apps.notification.v1.hub.orchestrators.notification_orchestrator import notification_orchestrator
from aifixr.apps.supply_chain.v1.models.bases import (
    Organization,
    Supplier,
    SupplyChainNode,
)
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.apps.supply_chain.v1.spokes.services.organization_profile_service import (
    sync_organization_legal_from_signup,
)
from aifixr.apps.supply_chain.v1.spokes.services.supply_chain_node_code_service import (
    SupplyChainNodeCodeService,
)


class SignupReviewService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._signup_repo = SignupRequestRepository(db)
        self._inv_repo = InvitationRepository(db)
        self._user_repo = UserRepository(db)
        self._profile_repo = SupProfileRepository(db)
        self._oauth_repo = UserOAuthAccountRepository(db)

    async def _find_reusable_added_child_node(
        self,
        *,
        inv,
        signup_company_name: str | None,
        signup_business_reg_no: str | None,
    ) -> SupplyChainNode | None:
        """협력사가 직하위 등록만 해 둔 added 노드가 있으면 가입 승인 시 재사용."""
        parent_id = inv.parent_supply_chain_node_id
        if parent_id is None:
            return None
        q = (
            select(SupplyChainNode)
            .options(
                selectinload(SupplyChainNode.supplier).selectinload(Supplier.organization)
            )
            .where(
                SupplyChainNode.supply_chain_node_id == parent_id,
                SupplyChainNode.project_id == inv.project_id,
                SupplyChainNode.product_variant_id == inv.product_variant_id,
                SupplyChainNode.status == SupplyChainNodeStatus.ADDED.value,
            )
        )
        r = await self._db.execute(q)
        rows = list(r.scalars().unique().all())
        hint = (inv.invitee_company_hint or "").strip().lower()
        sn_name = (signup_company_name or "").strip().lower()
        brn_digits = "".join(c for c in (signup_business_reg_no or "") if c.isdigit())
        expected_code = (
            f"SUP{inv.product_id}_{brn_digits}"[:64] if brn_digits else None
        )
        for node in rows:
            sup = node.supplier
            org = sup.organization
            name_match_inv = sup.name.strip().lower() == hint
            name_match_signup = bool(sn_name) and sup.name.strip().lower() == sn_name
            brn_match = bool(expected_code and org.code == expected_code)
            if name_match_inv or name_match_signup or brn_match:
                return node
        return None

    async def _approve_with_existing_added_node(
        self,
        *,
        req,
        inv,
        reviewer_user_id: int,
        user,
        node: SupplyChainNode,
    ) -> dict:
        parent_id = inv.parent_supply_chain_node_id
        assert parent_id is not None
        parent = await self._db.get(SupplyChainNode, parent_id)
        if parent is None:
            raise HTTPException(status_code=400, detail="공급망 상위 노드가 유효하지 않습니다.")
        tier = int(parent.tier) + 1 if parent.tier is not None else 2

        supplier = node.supplier
        if not node.node_code:
            code_svc = SupplyChainNodeCodeService(self._db)
            node.node_code = await code_svc.allocate_node_code(
                project_id=inv.project_id,
                product_variant_id=inv.product_variant_id,
                parent_node_id=parent_id,
                tier=tier,
            )
        node.tier = tier
        node.status = SupplyChainNodeStatus.APPROVED.value
        node.approved_at = datetime.now(timezone.utc)
        node.invitation_id = inv.id
        await self._db.flush()

        await self._profile_repo.create_profile(
            user_id=user.id,
            project_id=inv.project_id,
            supplier_id=supplier.id,
            sup_signup_request_id=req.id,
            business_reg_no=req.business_reg_no or "",
            company_name=req.company_name or "",
            department_name=req.department_name,
            position=req.position,
            name=req.name or "",
            email=req.email,
            contact=req.contact,
            data_contract_revision_id=req.data_contract_revision_id,
        )

        await sync_organization_legal_from_signup(
            self._db,
            organization_id=supplier.organization_id,
            supplier=supplier,
            req=req,
        )

        if req.oauth_provider and req.oauth_refresh_token_encrypted:
            await self._oauth_repo.create_or_update_oauth_account(
                user_id=user.id,
                provider=req.oauth_provider,
                provider_user_id=req.oauth_provider_user_id,
                provider_email=req.oauth_provider_email,
                scope=req.oauth_scope,
                refresh_token_encrypted=req.oauth_refresh_token_encrypted,
            )

        await self._signup_repo.mark_approved(
            req.id,
            reviewed_by_user_id=reviewer_user_id,
            reviewed_at=datetime.now(timezone.utc),
        )
        inv.status = InvitationStatus.COMPLETED.value
        inv.completed_at = datetime.now(timezone.utc)
        await self._db.flush()

        n = await notification_orchestrator.broadcast_signup_approved(
            self._db,
            invitation=inv,
            approved_company_name=req.company_name or "",
            approved_tier=int(node.tier) if node.tier is not None else 1,
        )
        await notification_orchestrator.mark_signup_submitted_read_by_signup_request(self._db, req.id)
        return {
            "ok": True,
            "user_id": user.id,
            "supplier_id": supplier.id,
            "node_code": node.node_code,
            "notifications_sent": n,
            "reused_added_node": True,
        }

    async def _approve_reusing_tier1_invited_node(
        self,
        *,
        req,
        inv,
        reviewer_user_id: int,
        user,
        node: SupplyChainNode,
    ) -> dict:
        """
        원청이 SRM에 등록한 1차 노드에 초대를 건 경우, 승인 시 새 Supplier를 만들지 않고
        해당 노드·opr_suppliers 행을 그대로 쓴다 (opr_supply_contracts.tier1_supplier_id 와 정합).
        """
        supplier = node.supplier
        if supplier is None:
            raise HTTPException(
                status_code=400,
                detail="초대에 연결된 공급망 노드에 협력사 마스터가 없습니다.",
            )
        if not node.node_code:
            code_svc = SupplyChainNodeCodeService(self._db)
            node.node_code = await code_svc.allocate_node_code(
                project_id=inv.project_id,
                product_variant_id=inv.product_variant_id,
                parent_node_id=None,
                tier=1,
            )
        node.tier = 1
        node.status = SupplyChainNodeStatus.APPROVED.value
        node.approved_at = datetime.now(timezone.utc)
        await self._db.flush()

        await self._profile_repo.create_profile(
            user_id=user.id,
            project_id=inv.project_id,
            supplier_id=supplier.id,
            sup_signup_request_id=req.id,
            business_reg_no=req.business_reg_no or "",
            company_name=req.company_name or "",
            department_name=req.department_name,
            position=req.position,
            name=req.name or "",
            email=req.email,
            contact=req.contact,
            data_contract_revision_id=req.data_contract_revision_id,
        )

        await sync_organization_legal_from_signup(
            self._db,
            organization_id=supplier.organization_id,
            supplier=supplier,
            req=req,
        )

        if req.oauth_provider and req.oauth_refresh_token_encrypted:
            await self._oauth_repo.create_or_update_oauth_account(
                user_id=user.id,
                provider=req.oauth_provider,
                provider_user_id=req.oauth_provider_user_id,
                provider_email=req.oauth_provider_email,
                scope=req.oauth_scope,
                refresh_token_encrypted=req.oauth_refresh_token_encrypted,
            )

        await self._signup_repo.mark_approved(
            req.id,
            reviewed_by_user_id=reviewer_user_id,
            reviewed_at=datetime.now(timezone.utc),
        )
        inv.status = InvitationStatus.COMPLETED.value
        inv.completed_at = datetime.now(timezone.utc)
        await self._db.flush()

        n = await notification_orchestrator.broadcast_signup_approved(
            self._db,
            invitation=inv,
            approved_company_name=req.company_name or "",
            approved_tier=1,
        )
        await notification_orchestrator.mark_signup_submitted_read_by_signup_request(self._db, req.id)
        return {
            "ok": True,
            "user_id": user.id,
            "supplier_id": supplier.id,
            "node_code": node.node_code,
            "notifications_sent": n,
            "reused_tier1_invited_node": True,
        }

    async def approve(self, signup_request_id: int, *, reviewer_user_id: int) -> dict:
        import time
        t0 = time.time()
        
        req = await self._signup_repo.get_by_id(signup_request_id)
        print(f"[TIMING-APPROVE] 신청 조회: {time.time() - t0:.3f}초")
        
        if req is None or req.status != IamSignupRequestStatus.PENDING_APPROVAL.value:
            raise HTTPException(status_code=404, detail="승인 대기 신청을 찾을 수 없습니다.")
        if not req.login_id:
            raise HTTPException(
                status_code=400,
                detail="로그인 정보가 없는 신청은 이 API에서 승인할 수 없습니다.",
            )
        
        t1 = time.time()
        inv = await self._inv_repo.get_by_id(req.invitation_id)
        print(f"[TIMING-APPROVE] 초대 조회: {time.time() - t1:.3f}초")
        
        if inv is None:
            raise HTTPException(status_code=404, detail="초대를 찾을 수 없습니다.")
        if inv.inviter_user_id != reviewer_user_id:
            raise HTTPException(status_code=403, detail="초대를 보낸 담당자만 승인할 수 있습니다.")

        t2 = time.time()
        earliest_id = await self._signup_repo.get_earliest_pending_signup_id_for_review_slot(
            inviter_user_id=reviewer_user_id,
            product_variant_id=inv.product_variant_id,
            parent_supply_chain_node_id=inv.parent_supply_chain_node_id,
        )
        print(f"[TIMING-APPROVE] 순서 체크: {time.time() - t2:.3f}초")
        
        if earliest_id is not None and earliest_id != req.id:
            raise HTTPException(
                status_code=409,
                detail="같은 공급망 슬롯에서 먼저 대기 중인 가입 신청이 있습니다. 제출 순서대로 승인해 주세요.",
            )

        t3 = time.time()
        user = await self._user_repo.get_by_login_id(req.login_id)
        print(f"[TIMING-APPROVE] 사용자 조회: {time.time() - t3:.3f}초")
        
        if user is None:
            raise HTTPException(
                status_code=400,
                detail="회원가입 제출로 생성된 계정을 찾을 수 없습니다. 초대 링크에서 가입을 먼저 완료해 주세요.",
            )
        
        # 한 사용자가 여러 프로젝트·협력사 참여 가능 (1:N)
        # 중복 체크는 DB UNIQUE 제약에 위임 (user_id, project_id, supplier_id)

        t4 = time.time()
        added_match = await self._find_reusable_added_child_node(
            inv=inv,
            signup_company_name=req.company_name,
            signup_business_reg_no=req.business_reg_no,
        )
        print(f"[TIMING-APPROVE] 재사용 노드 검색: {time.time() - t4:.3f}초")
        
        if added_match is not None:
            t5 = time.time()
            result = await self._approve_with_existing_added_node(
                req=req,
                inv=inv,
                reviewer_user_id=reviewer_user_id,
                user=user,
                node=added_match,
            )
            print(f"[TIMING-APPROVE] 기존 노드로 승인 완료: {time.time() - t5:.3f}초")
            return result

        parent_id = inv.parent_supply_chain_node_id
        tier = 1
        if parent_id is not None:
            parent = await self._db.get(SupplyChainNode, parent_id)
            if parent is None:
                raise HTTPException(status_code=400, detail="공급망 상위 노드가 유효하지 않습니다.")
            tier = int(parent.tier) + 1 if parent.tier is not None else 2
        else:
            t6 = time.time()
            inv_node_r = await self._db.execute(
                select(SupplyChainNode)
                .options(selectinload(SupplyChainNode.supplier))
                .where(
                    SupplyChainNode.invitation_id == inv.id,
                    SupplyChainNode.project_id == inv.project_id,
                    SupplyChainNode.product_variant_id == inv.product_variant_id,
                )
                .limit(1)
            )
            inv_node = inv_node_r.scalar_one_or_none()
            print(f"[TIMING-APPROVE] 초대 노드 조회: {time.time() - t6:.3f}초")
            
            if inv_node is not None:
                t7 = time.time()
                result = await self._approve_reusing_tier1_invited_node(
                    req=req,
                    inv=inv,
                    reviewer_user_id=reviewer_user_id,
                    user=user,
                    node=inv_node,
                )
                print(f"[TIMING-APPROVE] Tier1 노드로 승인 완료: {time.time() - t7:.3f}초")
                return result

        t8 = time.time()
        org = Organization(
            code=f"sup_signup_{req.id}"[:64],
            name=(req.company_name or "협력사")[:255],
        )
        self._db.add(org)
        await self._db.flush()
        print(f"[TIMING-APPROVE] Organization 생성: {time.time() - t8:.3f}초")

        t9 = time.time()
        supplier = Supplier(
            organization_id=org.id,
            product_id=inv.product_id,
            name=req.company_name or "협력사",
            code=None,
        )
        self._db.add(supplier)
        await self._db.flush()
        await self._db.refresh(supplier)
        print(f"[TIMING-APPROVE] Supplier 생성: {time.time() - t9:.3f}초")

        t10 = time.time()
        code_svc = SupplyChainNodeCodeService(self._db)
        node_code = await code_svc.allocate_node_code(
            project_id=inv.project_id,
            product_variant_id=inv.product_variant_id,
            parent_node_id=parent_id,
            tier=tier,
        )
        print(f"[TIMING-APPROVE] 노드 코드 할당: {time.time() - t10:.3f}초")

        t11 = time.time()
        node = SupplyChainNode(
            project_id=inv.project_id,
            product_variant_id=inv.product_variant_id,
            supplier_id=supplier.id,
            supply_chain_node_id=parent_id,
            tier=tier,
            status=SupplyChainNodeStatus.APPROVED.value,
            approved_at=datetime.now(timezone.utc),
            invitation_id=inv.id,
            node_code=node_code,
        )
        self._db.add(node)
        await self._db.flush()
        print(f"[TIMING-APPROVE] SupplyChainNode 생성: {time.time() - t11:.3f}초")

        t12 = time.time()
        await self._profile_repo.create_profile(
            user_id=user.id,
            project_id=inv.project_id,
            supplier_id=supplier.id,
            sup_signup_request_id=req.id,
            business_reg_no=req.business_reg_no or "",
            company_name=req.company_name or "",
            department_name=req.department_name,
            position=req.position,
            name=req.name or "",
            email=req.email,
            contact=req.contact,
            data_contract_revision_id=req.data_contract_revision_id,
        )
        print(f"[TIMING-APPROVE] Profile 생성: {time.time() - t12:.3f}초")

        t13 = time.time()
        await sync_organization_legal_from_signup(
            self._db,
            organization_id=supplier.organization_id,
            supplier=supplier,
            req=req,
        )
        print(f"[TIMING-APPROVE] Organization 법인 정보 동기화: {time.time() - t13:.3f}초")

        # Google OAuth로 가입한 경우 oauth_accounts 테이블로 이동
        if req.oauth_provider and req.oauth_refresh_token_encrypted:
            t14 = time.time()
            await self._oauth_repo.create_or_update_oauth_account(
                user_id=user.id,
                provider=req.oauth_provider,
                provider_user_id=req.oauth_provider_user_id,
                provider_email=req.oauth_provider_email,
                scope=req.oauth_scope,
                refresh_token_encrypted=req.oauth_refresh_token_encrypted,
            )
            print(f"[TIMING-APPROVE] OAuth 계정 생성/업데이트: {time.time() - t14:.3f}초")

        t15 = time.time()
        await self._signup_repo.mark_approved(
            req.id,
            reviewed_by_user_id=reviewer_user_id,
            reviewed_at=datetime.now(timezone.utc),
        )
        inv.status = InvitationStatus.COMPLETED.value
        inv.completed_at = datetime.now(timezone.utc)
        await self._db.flush()
        print(f"[TIMING-APPROVE] 승인 상태 업데이트: {time.time() - t15:.3f}초")

        t16 = time.time()
        n = await notification_orchestrator.broadcast_signup_approved(
            self._db,
            invitation=inv,
            approved_company_name=req.company_name or "",
            approved_tier=int(tier),
        )
        print(f"[TIMING-APPROVE] 승인 알림 발송: {time.time() - t16:.3f}초")
        
        t17 = time.time()
        await notification_orchestrator.mark_signup_submitted_read_by_signup_request(self._db, req.id)
        print(f"[TIMING-APPROVE] 제출 알림 읽음 처리: {time.time() - t17:.3f}초")
        
        print(f"[TIMING-APPROVE] 전체 승인 프로세스 완료: {time.time() - t0:.3f}초")
        
        return {
            "ok": True,
            "user_id": user.id,
            "supplier_id": supplier.id,
            "node_code": node_code,
            "notifications_sent": n,
        }

    async def reject(
        self,
        signup_request_id: int,
        *,
        reviewer_user_id: int,
        reason: str | None,
    ) -> dict:
        req = await self._signup_repo.get_by_id(signup_request_id)
        if req is None or req.status != IamSignupRequestStatus.PENDING_APPROVAL.value:
            raise HTTPException(status_code=404, detail="승인 대기 신청을 찾을 수 없습니다.")
        inv = await self._inv_repo.get_by_id(req.invitation_id)
        if inv is None:
            raise HTTPException(status_code=404, detail="초대를 찾을 수 없습니다.")
        if inv.inviter_user_id != reviewer_user_id:
            raise HTTPException(status_code=403, detail="초대를 보낸 담당자만 반려할 수 있습니다.")

        await self._signup_repo.mark_rejected(
            req.id,
            reviewed_by_user_id=reviewer_user_id,
            reviewed_at=datetime.now(timezone.utc),
            rejection_reason=reason,
        )
        await notification_orchestrator.mark_signup_submitted_read_by_signup_request(self._db, req.id)
        if req.email:
            await notification_orchestrator.notify_signup_rejected(
                self._db,
                recipient_email=req.email,
                reason=reason,
            )
        return {"ok": True}
