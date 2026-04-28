"""
초대 도메인: 생성·발송·공개 수락·동의·클레임 쿠키.
"""
from __future__ import annotations

import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aifixr.apps.data_contract.v1.models.bases import DcContractRevision
from aifixr.apps.data_contract.v1.spokes.services import DataContractDomainService
from aifixr.apps.iam.v1.hub.repositories.user_oauth_account_repository import UserOAuthAccountRepository
from aifixr.apps.iam.v1.hub.repositories.signup_request_repository import SignupRequestRepository
from aifixr.apps.iam.v1.models.bases import IamSupplierProfile, IamUser
from aifixr.apps.iam.v1.models.enums.iam_signup_request_status import IamSignupRequestStatus
from aifixr.apps.invitation.v1.models.transfers.invitation_actor_context import InvitationActorContext
from aifixr.apps.invitation.v1.hub.repositories import InvitationAppRepository
from aifixr.apps.invitation.v1.models.bases import InvInvitation, InvInvitationAttachment, InvInvitationEvent
from aifixr.apps.invitation.v1.models.enums import (
    InvitationChannel,
    InvitationEventType,
    InvitationPurpose,
    InvitationStatus,
)
from aifixr.apps.invitation.v1.models.transfers.invitation_dto import (
    OprInviteCreateRequest,
    PublicInvitePreviewResponse,
    SupInviteCreateRequest,
)
from aifixr.apps.invitation.v1.spokes.services.email.invitation_email_sender import (
    get_invitation_email_sender,
)
from aifixr.apps.supply_chain.v1.models.bases import ProductVariant, Supplier, SupplyChainNode
from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.shared.email import GmailMailer, GmailSettings

logger = logging.getLogger(__name__)


CLAIM_COOKIE_NAME = "inv_link_claim"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _norm(s: str) -> str:
    return s.strip().lower()


def _brn_digits_from_organization_code(org_code: str | None, product_id: int) -> str | None:
    """직하위 등록 API의 `_org_code_for_supplier_brn` 규칙으로 만든 org.code 에서 번호 복원."""
    if not org_code:
        return None
    prefix = f"SUP{product_id}_"
    if not org_code.startswith(prefix):
        return None
    tail = org_code[len(prefix) :].strip()
    return tail or None


class InvitationDomainService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = InvitationAppRepository(db)
        self._oauth_repo = UserOAuthAccountRepository(db)

    def _get_fernet(self) -> Fernet | None:
        """Fernet 키 가져오기."""
        raw = (os.getenv("OAUTH_TOKEN_FERNET_KEY") or "").strip()
        if not raw:
            return None
        try:
            return Fernet(raw.encode("ascii"))
        except Exception:
            logger.exception("OAUTH_TOKEN_FERNET_KEY가 유효한 Fernet 키가 아닙니다.")
            return None

    def _decrypt_token(self, encrypted: str | None) -> str | None:
        """암호화된 토큰 복호화."""
        if encrypted is None:
            return None
        f = self._get_fernet()
        if f is None:
            if os.getenv("OAUTH_TOKEN_PLAINTEXT_FALLBACK", "").lower() in ("1", "true", "yes"):
                logger.warning("OAUTH_TOKEN_PLAINTEXT_FALLBACK 활성: 토큰이 평문으로 저장되어 있습니다.")
                return encrypted
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="OAUTH_TOKEN_FERNET_KEY가 설정되지 않았습니다.",
            )
        try:
            return f.decrypt(encrypted.encode("ascii")).decode("utf-8")
        except Exception:
            logger.exception("토큰 복호화 실패")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="토큰 복호화 실패",
            )

    async def _generate_unique_public_token(self) -> str:
        for _ in range(20):
            t = secrets.token_urlsafe(32)
            if len(t) > 64:
                t = t[:64]
            if not await self._repo.public_token_exists(t):
                return t
        raise RuntimeError("public_token 생성 실패")

    async def _resolve_contract_revision_id(self, explicit: int | None) -> int | None:
        if explicit is not None:
            rev = await self._db.get(DcContractRevision, explicit)
            return rev.id if rev else None
        q = select(DcContractRevision).where(DcContractRevision.is_current.is_(True)).limit(1)
        r = await self._db.execute(q)
        rev = r.scalar_one_or_none()
        return rev.id if rev else None

    async def _existing_supplier_match(self, company_name: str, email: str) -> bool:
        cn = _norm(company_name)
        em = _norm(str(email))
        q = (
            select(IamSupplierProfile.id)
            .join(IamUser, IamUser.id == IamSupplierProfile.user_id)
            .where(
                func.lower(func.trim(IamSupplierProfile.company_name)) == cn,
                func.lower(func.trim(IamSupplierProfile.email)) == em,
                IamUser.is_active.is_(True),
            )
            .limit(1)
        )
        r = await self._db.execute(q)
        return r.scalar_one_or_none() is not None

    async def _invitee_business_registration_hint(self, inv: InvInvitation) -> str | None:
        """added 직하위 노드·회사명이 초대와 일치할 때만 사업자등록번호(숫자) 힌트."""
        if inv.parent_supply_chain_node_id is None:
            return None
        hint_name = (inv.invitee_company_hint or "").strip()
        if not hint_name:
            return None
        want = _norm(hint_name)
        q = (
            select(SupplyChainNode)
            .options(selectinload(SupplyChainNode.supplier).selectinload(Supplier.organization))
            .where(
                SupplyChainNode.supply_chain_node_id == inv.parent_supply_chain_node_id,
                SupplyChainNode.project_id == inv.project_id,
                SupplyChainNode.product_variant_id == inv.product_variant_id,
            )
        )
        r = await self._db.execute(q)
        rows = list(r.scalars().unique().all())
        matches = [
            n
            for n in rows
            if n.supplier and n.supplier.name and _norm(n.supplier.name) == want
        ]
        if len(matches) != 1:
            return None
        org = matches[0].supplier.organization
        if org is None:
            return None
        return _brn_digits_from_organization_code(org.code, inv.product_id)

    async def _find_tier1_node(
        self,
        project_id: int,
        product_variant_id: int,
        supplier_id: int,
    ) -> SupplyChainNode | None:
        q = (
            select(SupplyChainNode)
            .where(
                SupplyChainNode.project_id == project_id,
                SupplyChainNode.product_variant_id == product_variant_id,
                SupplyChainNode.supplier_id == supplier_id,
                or_(
                    SupplyChainNode.tier.is_(None),
                    SupplyChainNode.tier == 0,  # backward compatibility for interim data
                    SupplyChainNode.tier == 1,
                ),
                SupplyChainNode.supply_chain_node_id.is_(None),
            )
            .order_by(SupplyChainNode.id)
        )
        r = await self._db.execute(q)
        rows = list(r.scalars().all())
        if not rows:
            return None
        if len(rows) > 1:
            logger.warning(
                "opr invite: duplicate tier1 root nodes project_id=%s product_variant_id=%s "
                "supplier_id=%s count=%s; using node id=%s",
                project_id,
                product_variant_id,
                supplier_id,
                len(rows),
                rows[0].id,
            )
        return rows[0]

    async def _load_product_variant_chain(
        self,
        product_variant_id: int,
        *,
        project_id_hint: int | None = None,
    ) -> tuple[int, int]:
        sp = await self._db.get(ProductVariant, product_variant_id)
        if sp is None:
            raise HTTPException(status_code=404, detail="제품 변형을 찾을 수 없습니다.")
        if project_id_hint is None:
            raise HTTPException(status_code=400, detail="프로젝트 컨텍스트가 필요합니다.")
        return project_id_hint, sp.product_id

    def _verify_claim(self, inv: InvInvitation, cookie_value: str | None) -> bool:
        if inv.link_claim_secret is None:
            return False
        expected = f"{inv.id}.{inv.link_claim_secret}"
        return cookie_value == expected

    async def _append_event(
        self,
        invitation_id: int,
        event_type: str,
        *,
        actor_user_id: int | None = None,
        message: str | None = None,
    ) -> None:
        await self._repo.add_event(
            InvInvitationEvent(
                invitation_id=invitation_id,
                event_type=event_type,
                actor_user_id=actor_user_id,
                message=message,
            )
        )

    async def _data_contract_pdf_attachment(
        self, revision_id: int
    ) -> tuple[str, bytes]:
        """초대 메일 첨부용 PDF (DB BYTEA)."""
        rev = await self._db.get(DcContractRevision, revision_id)
        if rev is None:
            raise HTTPException(
                status_code=500,
                detail="동의서 개정 정보를 찾을 수 없습니다.",
            )
        raw = rev.document_content
        if not raw:
            raise HTTPException(
                status_code=503,
                detail="제3자 제공 동의서 PDF가 서버에 저장되어 있지 않습니다. 데이터 관리에서 PDF를 등록한 뒤 다시 시도하세요.",
            )
        fn = (rev.document_storage_key or "").strip()
        if not fn.lower().endswith(".pdf"):
            fn = f"{rev.version_code}.pdf"
        return (fn, bytes(raw))

    async def create_and_send_opr(
        self,
        body: OprInviteCreateRequest,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        node = await self._find_tier1_node(
            body.project_id,
            body.product_variant_id,
            body.supplier_id,
        )
        if node is None:
            raise HTTPException(
                status_code=400,
                detail="해당 프로젝트·제품 변형에 등록된 1차 협력사 노드가 없거나 supplier_id가 일치하지 않습니다.",
            )
        project_id, product_id = await self._load_product_variant_chain(
            body.product_variant_id,
            project_id_hint=node.project_id,
        )
        rev_id = await DataContractDomainService(self._db).require_current_revision_id_for_opr_invite()

        inv = InvInvitation(
            purpose=InvitationPurpose.SUPPLIER_SIGNUP.value,
            channel=InvitationChannel.EMAIL.value,
            status=InvitationStatus.DRAFT.value,
            project_id=project_id,
            product_id=product_id,
            product_variant_id=body.product_variant_id,
            parent_supply_chain_node_id=None,
            inviter_user_id=actor.user_id,
            invitee_email=str(body.invitee.email),
            invitee_company_hint=body.invitee.company_name,
            invitee_name=body.invitee.contact_name,
            public_token=await self._generate_unique_public_token(),
            expires_at=_utcnow() + timedelta(days=body.expire_days),
            data_contract_revision_id=rev_id,
        )
        inv = await self._repo.add_invitation(inv)
        await self._append_event(inv.id, InvitationEventType.CREATED, actor_user_id=actor.user_id)

        if rev_id:
            rev = await self._db.get(DcContractRevision, rev_id)
            if rev:
                await self._repo.add_attachment(
                    InvInvitationAttachment(
                        invitation_id=inv.id,
                        storage_object_key=rev.document_storage_key,
                        original_filename=f"{rev.version_code}_contract.pdf",
                        mime_type="application/pdf",
                        display_order=0,
                    )
                )

        # Gmail 연동 확인 (즉시 실패 처리)
        oauth_account = await self._oauth_repo.get_by_user_and_provider(
            inv.inviter_user_id, "google"
        )
        has_gmail_scope = False
        if oauth_account and oauth_account.refresh_token_encrypted:
            scope_str = oauth_account.scope or ""
            has_gmail_scope = "gmail.send" in scope_str
        
        if not has_gmail_scope:
            raise HTTPException(
                status_code=428,
                detail="Gmail 연동이 필요합니다. 설정에서 Google 계정을 연동해주세요.",
            )
        
        # 이메일 발송은 백그라운드로 처리 (응답 속도 개선)
        import asyncio
        asyncio.create_task(
            self._send_email_for_invitation_background(
                inv.id,
                actor_label="원청",
                custom_subject=body.email_subject,
                custom_body=body.email_body,
                actor_user_id=actor.user_id,
            )
        )
        
        inv.status = InvitationStatus.SENT.value
        inv.sent_at = _utcnow()
        # 이메일 발송 이벤트는 백그라운드 작업에서 기록
        # 데이터 관리 등에서 "원천 등록만" 노드와 구분: 초대 발송 시 노드와 초대를 연결
        # 이미 승인된 노드는 재초대로 상태를 되돌리지 않는다.
        if node.status != SupplyChainNodeStatus.APPROVED.value:
            node.status = SupplyChainNodeStatus.INVITED.value
        node.invitation_id = inv.id
        await self._db.flush()
        return inv

    async def create_and_send_sup(
        self,
        body: SupInviteCreateRequest,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        assert actor.supplier_id is not None
        parent = await self._db.get(SupplyChainNode, body.parent_supply_chain_node_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="상위 공급망 노드를 찾을 수 없습니다.")
        if parent.supplier_id != actor.supplier_id:
            raise HTTPException(status_code=403, detail="본인 노드에서만 하위 초대를 보낼 수 있습니다.")

        child_for_invite: SupplyChainNode | None = None
        if body.child_supply_chain_node_id is not None:
            cr = await self._db.execute(
                select(SupplyChainNode)
                .options(selectinload(SupplyChainNode.supplier).selectinload(Supplier.organization))
                .where(SupplyChainNode.id == body.child_supply_chain_node_id)
            )
            child = cr.scalar_one_or_none()
            if child is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="등록된 직하위 노드를 찾을 수 없습니다.",
                )
            if child.supply_chain_node_id != body.parent_supply_chain_node_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="선택한 노드가 현재 공급망 노드의 직하위가 아닙니다.",
                )
            if child.project_id != parent.project_id or child.product_variant_id != parent.product_variant_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="프로젝트 또는 세부제품이 일치하지 않습니다.",
                )
            # added뿐 아니라 초대·가입·승인 완료 후에도 동일 직하위에 추가 담당자 초대 허용
            if child.status not in {
                SupplyChainNodeStatus.ADDED.value,
                SupplyChainNodeStatus.INVITED.value,
                SupplyChainNodeStatus.SIGNED_UP.value,
                SupplyChainNodeStatus.APPROVED.value,
            }:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="유효한 직하위 공급망 노드만 선택할 수 있습니다.",
                )
            cn = (body.invitee.company_name or "").strip().lower()
            sn = (child.supplier.name or "").strip().lower()
            if cn != sn:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="초대 회사명이 직하위 등록 시 입력한 회사명과 일치해야 합니다.",
                )
            child_for_invite = child

        project_id, product_id = await self._load_product_variant_chain(
            parent.product_variant_id,
            project_id_hint=parent.project_id,
        )

        rev_id = await DataContractDomainService(self._db).require_current_revision_id_for_opr_invite()
        inv = InvInvitation(
            purpose=InvitationPurpose.SUPPLIER_SIGNUP.value,
            channel=InvitationChannel.EMAIL.value,
            status=InvitationStatus.DRAFT.value,
            project_id=project_id,
            product_id=product_id,
            product_variant_id=parent.product_variant_id,
            parent_supply_chain_node_id=parent.id,
            inviter_user_id=actor.user_id,
            invitee_email=str(body.invitee.email),
            invitee_company_hint=body.invitee.company_name,
            invitee_name=body.invitee.contact_name,
            public_token=await self._generate_unique_public_token(),
            expires_at=_utcnow() + timedelta(days=body.expire_days),
            data_contract_revision_id=rev_id,
        )
        inv = await self._repo.add_invitation(inv)
        await self._append_event(inv.id, InvitationEventType.CREATED, actor_user_id=actor.user_id)

        if rev_id:
            rev = await self._db.get(DcContractRevision, rev_id)
            if rev:
                await self._repo.add_attachment(
                    InvInvitationAttachment(
                        invitation_id=inv.id,
                        storage_object_key=rev.document_storage_key,
                        original_filename=f"{rev.version_code}_contract.pdf",
                        mime_type="application/pdf",
                        display_order=0,
                    )
                )

        # Gmail 연동 확인 (즉시 실패 처리)
        oauth_account = await self._oauth_repo.get_by_user_and_provider(
            inv.inviter_user_id, "google"
        )
        has_gmail_scope = False
        if oauth_account and oauth_account.refresh_token_encrypted:
            scope_str = oauth_account.scope or ""
            has_gmail_scope = "gmail.send" in scope_str
        
        if not has_gmail_scope:
            raise HTTPException(
                status_code=428,
                detail="Gmail 연동이 필요합니다. 설정에서 Google 계정을 연동해주세요.",
            )
        
        # 이메일 발송은 백그라운드로 처리 (응답 속도 개선)
        import asyncio
        asyncio.create_task(
            self._send_email_for_invitation_background(
                inv.id,
                actor_label="협력사",
                custom_subject=body.email_subject,
                custom_body=body.email_body,
                actor_user_id=actor.user_id,
            )
        )
        
        inv.status = InvitationStatus.SENT.value
        inv.sent_at = _utcnow()
        # 이메일 발송 이벤트는 백그라운드 작업에서 기록
        if child_for_invite is not None:
            # 이미 승인된 하위 노드는 추가 담당자 초대 시에도 approved 유지.
            if child_for_invite.status != SupplyChainNodeStatus.APPROVED.value:
                child_for_invite.status = SupplyChainNodeStatus.INVITED.value
            child_for_invite.invitation_id = inv.id
        await self._db.flush()
        return inv

    async def _send_email_for_invitation(
        self, 
        inv: InvInvitation, 
        *, 
        actor_label: str,
        custom_subject: str | None = None,
        custom_body: str | None = None,
    ) -> None:
        import time
        start_time = time.time()
        print(f"[TIMING] 초대 이메일 발송 시작 (invitation_id={inv.id})")
        
        sup_signup_base = os.getenv("SUP_SIGNUP_BASE_URL", "").rstrip("/")
        frontend_base = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
        base = sup_signup_base or frontend_base
        if not base:
            raise HTTPException(
                status_code=500,
                detail="SUP_SIGNUP_BASE_URL 또는 FRONTEND_BASE_URL 환경변수가 필요합니다.",
            )
        link = f"{base}/signup/{inv.public_token}"
        # 표시용 링크 (www.aifixr.site로 표시)
        display_link = f"https://www.aifixr.site/signup/{inv.public_token}"
        
        # 프론트엔드에서 전달받은 제목과 본문 사용, 없으면 기본값
        if custom_subject:
            subject = custom_subject
        else:
            subject = "[AIFIX] 공급망 관리 시스템 회원가입 안내"
        
        if custom_body:
            # 본문에 {link} 플레이스홀더가 있으면 치환 (HTML 링크로)
            html_link = f'<a href="{link}">{display_link}</a>'
            text = custom_body.replace("{link}", html_link)
            # 만료 시간 추가
            text = f"{text}\n\n만료: {inv.expires_at}"
        else:
            # 기본 본문 (HTML 형식)
            text = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <p>안녕하세요,</p>
    
    <p>귀사는 우리회사의 직하위 협력사로,<br>
    공급망 탄소데이터 및 PCF 산정을 위해 AIFIX 시스템 등록이 필요합니다.</p>
    
    <p>아래 링크를 통해 회원가입을 진행해 주시기 바랍니다.</p>
    
    <p><a href="{link}" style="color: #5B3BFA; text-decoration: none;">{display_link}</a></p>
    
    <p style="font-size: 0.9em; color: #666;">(발송 시 수신자별 보안 링크로 치환됩니다.)</p>
    
    <p>회원가입 시 제3자 제공 동의서 동의가 필요하며, 메일에 PDF가 첨부됩니다.</p>
    
    <p>감사합니다.</p>
    
    <p style="font-size: 0.9em; color: #999;">만료: {inv.expires_at}</p>
</body>
</html>"""
        if not inv.invitee_email:
            raise HTTPException(status_code=400, detail="수신 이메일이 없습니다.")
        
        try:
            oauth_account = await self._oauth_repo.get_by_user_and_provider(
                inv.inviter_user_id, "google"
            )

            has_gmail_scope = False
            if oauth_account and oauth_account.refresh_token_encrypted:
                scope_str = oauth_account.scope or ""
                has_gmail_scope = "gmail.send" in scope_str

            if not has_gmail_scope:
                logger.warning(f"사용자 {inv.inviter_user_id}의 Gmail 연동 없음")
                raise HTTPException(
                    status_code=428,
                    detail="Gmail 연동이 필요합니다. 설정에서 Google 계정을 연동해주세요.",
                )
            
            logger.info(f"사용자 {inv.inviter_user_id}의 Gmail 계정으로 발송")
            refresh_token = self._decrypt_token(oauth_account.refresh_token_encrypted)
            if not refresh_token:
                raise HTTPException(
                    status_code=500,
                    detail="사용자의 Gmail refresh token 복호화 실패",
                )
            
            client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
            client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
            if not client_id or not client_secret:
                raise HTTPException(
                    status_code=500,
                    detail="GOOGLE_CLIENT_ID 또는 GOOGLE_CLIENT_SECRET이 설정되지 않았습니다.",
                )
            
            user_email = oauth_account.provider_email or "me"
            user_settings = GmailSettings(
                client_id=client_id,
                client_secret=client_secret,
                refresh_token=refresh_token,
                sender_name="AIFIX",
                sender_email=user_email,
            )
            user_mailer = GmailMailer(user_settings)
            
            pdf_start = time.time()
            attachments: list[tuple[str, bytes]] | None = None
            if inv.data_contract_revision_id:
                attachments = [
                    await self._data_contract_pdf_attachment(inv.data_contract_revision_id)
                ]
            pdf_elapsed = time.time() - pdf_start
            print(f"[TIMING] PDF 첨부파일 생성: {pdf_elapsed:.3f}초")
            
            send_start = time.time()
            mid = await user_mailer.send(
                to_email=inv.invitee_email,
                subject=subject,
                text_body=text,
                attachments=attachments,
            )
            send_elapsed = time.time() - send_start
            print(f"[TIMING] Gmail 발송: {send_elapsed:.3f}초")
            
            inv.email_subject = subject
            inv.email_body_snapshot = text[:20000]
            _ = mid
            
            total_elapsed = time.time() - start_time
            print(f"[TIMING] 이메일 발송 완료: 총 {total_elapsed:.3f}초")
        except HTTPException:
            raise
        except Exception as e:
            await self._append_event(
                inv.id,
                InvitationEventType.EMAIL_FAILED,
                message=str(e)[:2000],
            )
            raise HTTPException(status_code=502, detail=f"메일 발송 실패: {e}") from e

    async def _send_email_for_invitation_background(
        self,
        invitation_id: int,
        *,
        actor_label: str,
        custom_subject: str | None = None,
        custom_body: str | None = None,
        actor_user_id: int | None = None,
    ) -> None:
        """백그라운드에서 이메일 발송 (DB 세션 재생성 필요)"""
        import time
        from aifixr.core.database.session import AsyncSessionLocal
        
        start_time = time.time()
        print(f"[TIMING-BG] 백그라운드 이메일 발송 시작 (invitation_id={invitation_id})")
        
        try:
            async with AsyncSessionLocal() as db:
                # 초대 정보 다시 조회
                inv = await db.get(InvInvitation, invitation_id)
                if inv is None:
                    print(f"[ERROR-BG] 초대 정보를 찾을 수 없음 (invitation_id={invitation_id})")
                    return
                
                # 기존 이메일 발송 로직 재사용
                sup_signup_base = os.getenv("SUP_SIGNUP_BASE_URL", "").rstrip("/")
                frontend_base = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
                base = sup_signup_base or frontend_base
                if not base:
                    print(f"[ERROR-BG] SUP_SIGNUP_BASE_URL 또는 FRONTEND_BASE_URL 환경변수가 필요합니다.")
                    return
                
                link = f"{base}/signup/{inv.public_token}"
                display_link = f"https://www.aifixr.site/signup/{inv.public_token}"
                
                if custom_subject:
                    subject = custom_subject
                else:
                    subject = "[AIFIX] 공급망 관리 시스템 회원가입 안내"
                
                if custom_body:
                    html_link = f'<a href="{link}">{display_link}</a>'
                    text = custom_body.replace("{link}", html_link)
                    text = f"{text}\n\n만료: {inv.expires_at}"
                else:
                    text = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <p>안녕하세요,</p>
    
    <p>귀사는 우리회사의 직하위 협력사로,<br>
    공급망 탄소데이터 및 PCF 산정을 위해 AIFIX 시스템 등록이 필요합니다.</p>
    
    <p>아래 링크를 통해 회원가입을 진행해 주시기 바랍니다.</p>
    
    <p><a href="{link}" style="color: #5B3BFA; text-decoration: none;">{display_link}</a></p>
    
    <p style="font-size: 0.9em; color: #666;">(발송 시 수신자별 보안 링크로 치환됩니다.)</p>
    
    <p>회원가입 시 제3자 제공 동의서 동의가 필요하며, 메일에 PDF가 첨부됩니다.</p>
    
    <p>감사합니다.</p>
    
    <p style="font-size: 0.9em; color: #999;">만료: {inv.expires_at}</p>
</body>
</html>"""
                
                if not inv.invitee_email:
                    print(f"[ERROR-BG] 수신 이메일이 없습니다. (invitation_id={invitation_id})")
                    return
                
                oauth_repo = UserOAuthAccountRepository(db)
                oauth_account = await oauth_repo.get_by_user_and_provider(
                    inv.inviter_user_id, "google"
                )
                
                has_gmail_scope = False
                if oauth_account and oauth_account.refresh_token_encrypted:
                    scope_str = oauth_account.scope or ""
                    has_gmail_scope = "gmail.send" in scope_str
                
                if not has_gmail_scope:
                    print(f"[ERROR-BG] 사용자 {inv.inviter_user_id}의 Gmail 연동 없음")
                    return
                
                refresh_token = self._decrypt_token(oauth_account.refresh_token_encrypted)
                if not refresh_token:
                    print(f"[ERROR-BG] Gmail refresh token 복호화 실패")
                    return
                
                client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
                client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
                if not client_id or not client_secret:
                    print(f"[ERROR-BG] GOOGLE_CLIENT_ID 또는 GOOGLE_CLIENT_SECRET이 설정되지 않았습니다.")
                    return
                
                user_email = oauth_account.provider_email or "me"
                user_settings = GmailSettings(
                    client_id=client_id,
                    client_secret=client_secret,
                    refresh_token=refresh_token,
                    sender_name="AIFIX",
                    sender_email=user_email,
                )
                user_mailer = GmailMailer(user_settings)
                
                pdf_start = time.time()
                attachments: list[tuple[str, bytes]] | None = None
                if inv.data_contract_revision_id:
                    rev = await db.get(DcContractRevision, inv.data_contract_revision_id)
                    if rev and rev.document_content:
                        fn = (rev.document_storage_key or "").strip()
                        if not fn.lower().endswith(".pdf"):
                            fn = f"{rev.version_code}.pdf"
                        attachments = [(fn, bytes(rev.document_content))]
                pdf_elapsed = time.time() - pdf_start
                print(f"[TIMING-BG] PDF 첨부파일 생성: {pdf_elapsed:.3f}초")
                
                send_start = time.time()
                mid = await user_mailer.send(
                    to_email=inv.invitee_email,
                    subject=subject,
                    text_body=text,
                    attachments=attachments,
                )
                send_elapsed = time.time() - send_start
                print(f"[TIMING-BG] Gmail 발송: {send_elapsed:.3f}초")
                
                inv.email_subject = subject
                inv.email_body_snapshot = text[:20000]
                
                # 이메일 발송 이벤트 기록
                repo = InvitationAppRepository(db)
                await repo.add_event(
                    InvInvitationEvent(
                        invitation_id=invitation_id,
                        event_type=InvitationEventType.EMAIL_SENT,
                        actor_user_id=actor_user_id,
                    )
                )
                await db.commit()
                
                total_elapsed = time.time() - start_time
                print(f"[TIMING-BG] 백그라운드 이메일 발송 완료: 총 {total_elapsed:.3f}초")
        
        except Exception as e:
            print(f"[ERROR-BG] 백그라운드 이메일 발송 실패: {e}")
            try:
                from aifixr.core.database.session import AsyncSessionLocal
                async with AsyncSessionLocal() as db:
                    repo = InvitationAppRepository(db)
                    await repo.add_event(
                        InvInvitationEvent(
                            invitation_id=invitation_id,
                            event_type=InvitationEventType.EMAIL_FAILED,
                            message=str(e)[:2000],
                        )
                    )
                    await db.commit()
            except Exception as db_err:
                print(f"[ERROR-BG] 이벤트 기록 실패: {db_err}")

    async def preview_public_invite(
        self,
        public_token: str,
        *,
        claim_cookie: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> tuple[PublicInvitePreviewResponse, dict[str, Any] | None]:
        """
        Returns (response, set_cookie_kwargs or None).
        set_cookie_kwargs: {key, value, max_age, httponly, secure, samesite, path}
        """
        inv = await self._repo.get_by_public_token_unscoped(public_token)
        if inv is None:
            raise HTTPException(status_code=404, detail="초대를 찾을 수 없습니다.")
        if inv.status not in (InvitationStatus.SENT.value, InvitationStatus.IN_PROGRESS.value):
            raise HTTPException(status_code=410, detail="유효하지 않은 초대입니다.")

        if inv.expires_at and inv.expires_at < _utcnow():
            inv.status = InvitationStatus.EXPIRED.value
            await self._append_event(inv.id, InvitationEventType.EXPIRED)
            raise HTTPException(status_code=410, detail="만료된 초대입니다.")

        meta = json.dumps({"ip": client_ip, "ua": user_agent}, ensure_ascii=False)
        set_cookie: dict[str, Any] | None = None

        # 이미 동의한 경우 쿠키 검증 건너뛰기
        if inv.link_claim_secret and not inv.contract_agreed_at:
            # 배포 환경에서 브라우저/도메인 정책으로 claim 쿠키가 누락되는 경우가 있어
            # "쿠키가 존재하는데 검증 실패"할 때만 차단하고, 쿠키 누락 시에는 동일 토큰 재진입을 허용한다.
            if claim_cookie and not self._verify_claim(inv, claim_cookie):
                await self._append_event(
                    inv.id,
                    InvitationEventType.LINK_CLAIM_DENIED,
                    message=meta,
                )
                raise HTTPException(
                    status_code=403,
                    detail="이 초대 링크는 최초로 연 브라우저에서만 계속 열 수 있습니다.",
                )
            if not claim_cookie:
                cookie_val = f"{inv.id}.{inv.link_claim_secret}"
                set_cookie = {
                    "key": CLAIM_COOKIE_NAME,
                    "value": cookie_val,
                    "max_age": 7 * 24 * 3600,
                    "httponly": True,
                    "secure": os.getenv("ENV", "dev") != "dev",
                    "samesite": "lax",
                    "path": "/",
                }
        elif not inv.link_claim_secret:
            secret = secrets.token_urlsafe(24)[:48]
            inv.link_claim_secret = secret
            inv.claimed_at = _utcnow()
            await self._append_event(
                inv.id,
                InvitationEventType.CLAIM_ESTABLISHED,
                message=meta,
            )
            cookie_val = f"{inv.id}.{secret}"
            set_cookie = {
                "key": CLAIM_COOKIE_NAME,
                "value": cookie_val,
                "max_age": 7 * 24 * 3600,
                "httponly": True,
                "secure": os.getenv("ENV", "dev") != "dev",
                "samesite": "lax",
                "path": "/",
            }

        await self._append_event(inv.id, InvitationEventType.LINK_OPENED, message=meta)
        await self._append_event(inv.id, InvitationEventType.AGREEMENT_VIEWED, message=meta)
        # 링크 클릭만으로는 상태를 변경하지 않음 (데이터 컨트랙트 동의 시에만 in_progress로 변경)

        existing = False
        if inv.invitee_company_hint and inv.invitee_email:
            existing = await self._existing_supplier_match(
                inv.invitee_company_hint,
                inv.invitee_email,
            )

        rev = None
        if inv.data_contract_revision_id:
            rev = await self._db.get(DcContractRevision, inv.data_contract_revision_id)

        brn_hint = await self._invitee_business_registration_hint(inv)

        sup_signup_base = os.getenv("SUP_SIGNUP_BASE_URL", "").rstrip("/")
        fe = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
        base = sup_signup_base or fe
        next_hint = f"{base}/signup/{inv.public_token}" if base else None

        resp = PublicInvitePreviewResponse(
            invitation_id=inv.id,
            invitee_company_hint=inv.invitee_company_hint,
            invitee_name=inv.invitee_name,
            invitee_email=inv.invitee_email,
            invitee_business_registration_hint=brn_hint,
            expires_at=inv.expires_at,
            status=inv.status,
            data_contract_revision_id=inv.data_contract_revision_id,
            contract_title=rev.title if rev else None,
            contract_summary=rev.summary if rev else None,
            document_storage_key=rev.document_storage_key if rev else None,
            contract_agreed_at=inv.contract_agreed_at,
            existing_user_skip_signup=existing,
            next_signup_url_hint=next_hint,
        )
        return resp, set_cookie

    async def accept_agreement(
        self,
        public_token: str,
        *,
        claim_cookie: str | None,
        client_ip: str | None,
        user_agent: str | None,
    ) -> tuple[int, datetime, bool]:
        inv = await self._repo.get_by_public_token_unscoped(public_token)
        if inv is None:
            raise HTTPException(status_code=404, detail="초대를 찾을 수 없습니다.")
        if inv.status not in (InvitationStatus.SENT.value, InvitationStatus.IN_PROGRESS.value):
            raise HTTPException(status_code=410, detail="유효하지 않은 초대입니다.")
        if inv.expires_at and inv.expires_at < _utcnow():
            raise HTTPException(status_code=410, detail="만료된 초대입니다.")
        
        # 이미 동의한 경우 쿠키 검증 건너뛰기 (멱등성)
        if not inv.contract_agreed_at:
            # 공개 토큰 링크 기반 플로우에서 브라우저/도메인 정책으로 claim 쿠키가 누락될 수 있어
            # claim 쿠키가 "존재하는데 검증 실패"한 경우에만 차단한다.
            if inv.link_claim_secret and claim_cookie:
                if not self._verify_claim(inv, claim_cookie):
                    raise HTTPException(
                        status_code=403,
                        detail="초대 세션이 유효하지 않습니다. 동일 브라우저에서 진행하세요.",
                    )

        if inv.contract_agreed_at:
            existing = False
            if inv.invitee_company_hint and inv.invitee_email:
                existing = await self._existing_supplier_match(
                    inv.invitee_company_hint,
                    inv.invitee_email,
                )
            return inv.id, inv.contract_agreed_at, existing

        now = _utcnow()
        inv.contract_agreed_at = now
        inv.status = InvitationStatus.IN_PROGRESS.value
        meta = json.dumps({"ip": client_ip, "ua": user_agent}, ensure_ascii=False)
        await self._append_event(inv.id, InvitationEventType.AGREEMENT_ACCEPTED, message=meta)

        existing = False
        if inv.invitee_company_hint and inv.invitee_email:
            existing = await self._existing_supplier_match(
                inv.invitee_company_hint,
                inv.invitee_email,
            )
            
            # 기존 회원인 경우 signup_request 생성 (승인 대기 상태)
            if existing:
                print(f"[INVITATION-SKIP] 기존 회원 감지 - 자동으로 signup_request 생성 (invitation_id={inv.id})")
                # 기존 프로필 조회
                q = (
                    select(IamSupplierProfile)
                    .join(IamUser, IamUser.id == IamSupplierProfile.user_id)
                    .where(
                        func.lower(func.trim(IamSupplierProfile.company_name)) == func.lower(func.trim(inv.invitee_company_hint)),
                        func.lower(func.trim(IamSupplierProfile.email)) == func.lower(func.trim(inv.invitee_email)),
                        IamUser.is_active.is_(True),
                    )
                    .limit(1)
                )
                result = await self._db.execute(q)
                existing_profile = result.scalar_one_or_none()
                
                if existing_profile:
                    # 사용자 조회
                    existing_user = await self._db.get(IamUser, existing_profile.user_id)
                    if existing_user:
                        print(f"[INVITATION-SKIP] 기존 사용자 조회 완료 (user_id={existing_user.id}, login_id={existing_user.login_id})")
                        # signup_request 생성
                        signup_repo = SignupRequestRepository(self._db)
                        signup_req = await signup_repo.create_minimal_for_existing_company(
                            invitation_id=inv.id,
                            login_id=existing_user.login_id,
                            company_name=existing_profile.company_name,
                            name=existing_profile.name,
                            email=existing_profile.email or inv.invitee_email,
                            data_contract_revision_id=inv.data_contract_revision_id,
                            data_contract_consented_at=now,
                        )
                        inv.last_signup_request_id = signup_req.id
                        await self._db.flush()
                        print(f"[INVITATION-SKIP] signup_request 생성 완료 (id={signup_req.id}, status={signup_req.status})")
        
        return inv.id, now, existing

    async def revoke_invitation_as_inviter(
        self,
        invitation_id: int,
        actor: InvitationActorContext,
    ) -> InvInvitation:
        """발송자가 링크를 무효화. SENT·IN_PROGRESS 만 허용."""
        inv = await self._repo.get_by_id(invitation_id)
        if inv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="초대를 찾을 수 없습니다.")
        if inv.inviter_user_id != actor.user_id:
            raise HTTPException(status_code=status.HTTP_403, detail="본인이 발송한 초대만 취소할 수 있습니다.")
        if inv.status not in (InvitationStatus.SENT.value, InvitationStatus.IN_PROGRESS.value):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 처리되었거나 취소할 수 없는 초대입니다.",
            )
        inv.status = InvitationStatus.REVOKED.value
        meta = json.dumps({"by_user_id": actor.user_id}, ensure_ascii=False)
        await self._append_event(
            inv.id,
            InvitationEventType.REVOKED,
            actor_user_id=actor.user_id,
            message=meta,
        )
        return inv
