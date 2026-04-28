"""
협력사 회원가입 플로우: 초대 링크 컨텍스트, 컨트랙트 동의, 회원가입 폼 제출.
직상위 알림은 nt_user_notifications 에 insert (이메일 발송은 별도).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.hub.repositories import (
    InvitationRepository,
    SignupRequestRepository,
    SupProfileRepository,
    UserRepository,
)
from aifixr.apps.iam.v1.models.transfers.signup import (
    DataContractConsentRequest,
    DataContractConsentResponse,
    GoogleSignupSubmitRequest,
    SignupContextResponse,
    SignupSubmitRequest,
    SignupSubmitResponse,
)
from aifixr.apps.iam.v1.models.enums import IamSignupRequestStatus
from aifixr.apps.invitation.v1.models.enums import InvitationStatus
from aifixr.apps.notification.v1.models.bases import NtUserNotification
from aifixr.apps.notification.v1.models.enums import NotificationType


def _hash_password(plain: str) -> str:
    """비밀번호 해시 (bcrypt — 게이트웨이 `BCryptPasswordEncoder`와 동일 알고리즘, 72바이트 제한)."""
    try:
        import bcrypt as bcrypt_lib
    except ImportError as e:
        raise RuntimeError(
            "bcrypt 패키지가 필요합니다. 게이트웨이 로그인 검증과 동일한 해시를 쓰려면 "
            "`pip install bcrypt` 또는 `pip install 'passlib[bcrypt]'` 후 다시 시도하세요."
        ) from e
    plain_bytes = plain.encode("utf-8")[:72]
    hashed_bytes = bcrypt_lib.hashpw(plain_bytes, bcrypt_lib.gensalt())
    return hashed_bytes.decode("utf-8")


class SignupService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._invitation_repo = InvitationRepository(db)
        self._signup_repo = SignupRequestRepository(db)
        self._profile_repo = SupProfileRepository(db)
        self._user_repo = UserRepository(db)

    async def get_signup_context(self, invite_token: str) -> SignupContextResponse:
        """
        초대 링크 진입 시: 유효한 초대인지, 기존 회사명·이메일 2개 일치(컨트랙트만) vs 그 외(회원가입 폼 필요) 반환.
        """
        inv = await self._invitation_repo.get_by_public_token(invite_token)
        if inv is None:
            return SignupContextResponse(
                need_full_signup=True,
                invitation_id=0,
                data_contract_revision_id=None,
                invitee_company_hint=None,
                invitee_name=None,
                invitee_email=None,
                message="유효하지 않거나 만료된 초대 링크입니다.",
            )

        # 이미 이 초대로 제출된 신청이 있으면 (중복 제출 방지) 기존 회사 플로우로 간주
        existing_request = await self._signup_repo.get_by_invitation_id(
            inv.id,
            status=IamSignupRequestStatus.PENDING_APPROVAL.value,
        )
        if existing_request is not None:
            return SignupContextResponse(
                need_full_signup=False,
                invitation_id=inv.id,
                data_contract_revision_id=inv.data_contract_revision_id,
                invitee_company_hint=inv.invitee_company_hint,
                invitee_name=inv.invitee_name,
                invitee_email=inv.invitee_email,
                message="이미 제출된 프로젝트 진입 요청이 있습니다. 로그인 가능하며, 직상위 차사 승인 후 해당 프로젝트·제품 메뉴가 열립니다.",
            )

        # 회사명·담당자 이메일 2개가 일치하는 프로필이 있을 때만 컨트랙트만 플로우
        existing_profile = await self._profile_repo.find_existing_for_invitation(
            project_id=inv.project_id,
            invitee_email=inv.invitee_email,
            invitee_company_hint=inv.invitee_company_hint,
            invitee_name=inv.invitee_name,
        )
        need_full_signup = existing_profile is None

        return SignupContextResponse(
            need_full_signup=need_full_signup,
            invitation_id=inv.id,
            data_contract_revision_id=inv.data_contract_revision_id,
            invitee_company_hint=inv.invitee_company_hint,
            invitee_name=inv.invitee_name,
            invitee_email=inv.invitee_email,
            message=None,
        )

    async def contract_consent(
        self,
        invite_token: str,
        body: DataContractConsentRequest,
    ) -> DataContractConsentResponse:
        """
        데이터 컨트랙트 동의 후:
        - 기존 회사명·이메일 2개 일치: 미니멀 신청 생성 → 직상위 승인/반려 알림 → next_step=notification_sent
        - 그 외(신규 또는 불일치): 초안(DRAFT) 생성(컨트랙트만) → next_step=signup_form
        """
        if not body.agreed:
            return DataContractConsentResponse(
                next_step="error",
                signup_request_id=None,
                message="동의가 필요합니다.",
            )

        inv = await self._invitation_repo.get_by_public_token(invite_token)
        if inv is None:
            return DataContractConsentResponse(
                next_step="error",
                signup_request_id=None,
                message="유효하지 않거나 만료된 초대 링크입니다.",
            )

        now = datetime.now(timezone.utc)
        revision_id = inv.data_contract_revision_id  # null 가능(계약 앱에서 현재 개정 조회는 프론트/초대 쪽)

        print(f"[SIGNUP-CHECK] 기존 프로필 조회 시작 - project_id={inv.project_id}, email={inv.invitee_email}, company={inv.invitee_company_hint}")
        existing_profile = await self._profile_repo.find_existing_for_invitation(
            project_id=inv.project_id,
            invitee_email=inv.invitee_email,
            invitee_company_hint=inv.invitee_company_hint,
            invitee_name=inv.invitee_name,
        )
        print(f"[SIGNUP-CHECK] 기존 프로필 조회 결과: {existing_profile is not None}")

        if existing_profile is not None:
            # 회사명·이메일 2개 일치: 컨트랙트만 맺고 직상위 승인/반려 알림
            # 기존 사용자 login_id 조회 (승인 시 필요)
            print(f"[SIGNUP-SKIP] 기존 프로필 발견 (profile_id={existing_profile.id}, user_id={existing_profile.user_id})")
            existing_user = await self._user_repo.get_by_id(existing_profile.user_id)
            if existing_user is None:
                raise HTTPException(
                    status_code=500,
                    detail="기존 프로필의 사용자 계정을 찾을 수 없습니다.",
                )
            print(f"[SIGNUP-SKIP] 기존 사용자 조회 완료 (login_id={existing_user.login_id})")
            row = await self._signup_repo.create_minimal_for_existing_company(
                invitation_id=inv.id,
                login_id=existing_user.login_id,
                company_name=existing_profile.company_name,
                name=existing_profile.name,
                email=existing_profile.email or inv.invitee_email or "",
                data_contract_revision_id=revision_id,
                data_contract_consented_at=now,
            )
            print(f"[SIGNUP-SKIP] 미니멀 신청 생성 완료 (signup_request_id={row.id}, status={row.status})")
            # 발송 이력·승인/반려 UI는 last_signup_request_id + pending_approval 로 판별
            inv.last_signup_request_id = row.id
            inv.status = InvitationStatus.IN_PROGRESS.value
            await self._db.flush()
            print(f"[SIGNUP-SKIP] 초대 상태 업데이트 완료 (invitation_id={inv.id}, status={inv.status}, last_signup_request_id={inv.last_signup_request_id})")
            await self._notify_inviter(
                inviter_user_id=inv.inviter_user_id,
                signup_request_id=row.id,
                invitation_id=inv.id,
                applicant_company_hint=row.company_name or inv.invitee_company_hint,
            )
            return DataContractConsentResponse(
                next_step="notification_sent",
                signup_request_id=row.id,
                message="동의가 완료되었습니다. 초대한 직상위 차사에게 승인/반려 알림이 전달됩니다.",
            )

        # 신규: DRAFT 생성 후 회원가입 폼으로
        row = await self._signup_repo.create_draft_with_contract(
            invitation_id=inv.id,
            signature_name=body.signature_name,
            data_contract_revision_id=revision_id,
            data_contract_consented_at=now,
        )
        return DataContractConsentResponse(
            next_step="signup_form",
            signup_request_id=row.id,
            message="다음 단계: 회원가입 정보를 입력해 주세요.",
        )

    async def submit_signup(
        self,
        invite_token: str,
        body: SignupSubmitRequest,
    ) -> SignupSubmitResponse:
        """
        회원가입 폼 제출. login_id(이메일) 중복 검사, DRAFT 있으면 갱신 없으면 풀 생성, 직상위 알림.
        """
        if not body.terms_agreed:
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="약관에 동의해 주세요.",
                redirect_to_login=True,
            )

        inv = await self._invitation_repo.get_by_public_token(invite_token)
        if inv is None:
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="유효하지 않거나 만료된 초대 링크입니다.",
                redirect_to_login=True,
            )

        login_id = body.email.strip().lower()
        if await self._user_repo.exists_login_id(login_id):
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="이미 사용 중인 이메일(아이디)입니다.",
                redirect_to_login=True,
            )

        password_hash = _hash_password(body.password)
        now = datetime.now(timezone.utc)
        revision_id = inv.data_contract_revision_id

        # 컨트랙트 단계에서 만든 DRAFT가 있으면 갱신
        draft = await self._signup_repo.get_by_invitation_id(
            inv.id,
            status=IamSignupRequestStatus.DRAFT.value,
        )
        if draft is not None:
            row = await self._signup_repo.update_to_submitted(
                draft.id,
                login_id=login_id,
                password_hash=password_hash,
                company_name=body.company_name,
                rep_name=body.rep_name,
                business_reg_no=body.business_reg_no,
                address=body.address,
                country_location=body.country_location,
                name=body.name,
                contact=body.contact,
                email=body.email,
                department_name=body.department_name,
                position=body.position,
            )
        else:
            row = await self._signup_repo.create_full_submitted(
                invitation_id=inv.id,
                login_id=login_id,
                password_hash=password_hash,
                company_name=body.company_name,
                rep_name=body.rep_name,
                business_reg_no=body.business_reg_no,
                address=body.address,
                country_location=body.country_location,
                name=body.name,
                contact=body.contact,
                email=body.email,
                department_name=body.department_name,
                position=body.position,
                data_contract_revision_id=revision_id,
                data_contract_consented_at=now,
            )

        # 계정은 즉시 생성. 프로젝트/제품 스코프(sup_profiles·공급망 노드)는 직상위 승인 시에만 부여.
        await self._user_repo.create_supplier_user(
            login_id=row.login_id,
            password_hash=row.password_hash,
            is_active=True,
        )
        await self._db.flush()

        # 초대: 가입 제출 직후에는 in_progress + last_signup_request_id (직상위 승인/반려 UI).
        # completed 는 signup_review 승인 시에만 설정.
        inv.last_signup_request_id = row.id
        inv.status = InvitationStatus.IN_PROGRESS.value
        await self._db.flush()

        await self._notify_inviter(
            inviter_user_id=inv.inviter_user_id,
            signup_request_id=row.id,
            invitation_id=inv.id,
            applicant_company_hint=row.company_name or inv.invitee_company_hint,
        )

        return SignupSubmitResponse(
            success=True,
            signup_request_id=row.id,
            message="회원가입이 완료되었습니다. 초대사의 확인 후 프로젝트 내역이 생성됩니다.",
            redirect_to_login=True,
        )

    async def submit_google_signup(
        self,
        invite_token: str,
        body: GoogleSignupSubmitRequest,
    ) -> SignupSubmitResponse:
        """
        Google OAuth 회원가입 폼 제출. Google 이메일을 login_id로 사용, password_hash는 null.
        """
        if not body.terms_agreed:
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="약관에 동의해 주세요.",
                redirect_to_login=True,
            )

        inv = await self._invitation_repo.get_by_public_token(invite_token)
        if inv is None:
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="유효하지 않거나 만료된 초대 링크입니다.",
                redirect_to_login=True,
            )

        login_id = body.google_email.strip().lower()
        if await self._user_repo.exists_login_id(login_id):
            return SignupSubmitResponse(
                success=False,
                signup_request_id=None,
                message="이미 사용 중인 이메일(아이디)입니다.",
                redirect_to_login=True,
            )

        now = datetime.now(timezone.utc)
        revision_id = inv.data_contract_revision_id

        # Google refresh token 암호화
        from aifixr.shared.security.token_encryption import encrypt_token
        encrypted_refresh_token = encrypt_token(body.google_refresh_token)

        # 컨트랙트 단계에서 만든 DRAFT가 있으면 갱신
        draft = await self._signup_repo.get_by_invitation_id(
            inv.id,
            status=IamSignupRequestStatus.DRAFT.value,
        )
        if draft is not None:
            row = await self._signup_repo.update_to_submitted_with_oauth(
                draft.id,
                login_id=login_id,
                company_name=body.company_name,
                rep_name=body.rep_name,
                business_reg_no=body.business_reg_no,
                address=body.address,
                name=body.name,
                contact=body.contact,
                email=body.google_email,
                department_name=body.department_name,
                position=body.position,
                country_location=body.country_location,
                oauth_provider="google",
                oauth_provider_user_id=body.google_user_id,
                oauth_provider_email=body.google_email,
                oauth_scope=body.google_scope,
                oauth_refresh_token_encrypted=encrypted_refresh_token,
            )
        else:
            row = await self._signup_repo.create_full_submitted_with_oauth(
                invitation_id=inv.id,
                login_id=login_id,
                company_name=body.company_name,
                rep_name=body.rep_name,
                business_reg_no=body.business_reg_no,
                address=body.address,
                name=body.name,
                contact=body.contact,
                email=body.google_email,
                department_name=body.department_name,
                position=body.position,
                country_location=body.country_location,
                data_contract_revision_id=revision_id,
                data_contract_consented_at=now,
                oauth_provider="google",
                oauth_provider_user_id=body.google_user_id,
                oauth_provider_email=body.google_email,
                oauth_scope=body.google_scope,
                oauth_refresh_token_encrypted=encrypted_refresh_token,
            )

        # 계정은 즉시 생성 (password_hash는 null)
        await self._user_repo.create_supplier_user(
            login_id=row.login_id,
            password_hash=None,
            is_active=True,
        )
        await self._db.flush()

        # 초대: 가입 제출 직후에는 in_progress + last_signup_request_id (직상위 승인/반려 UI).
        inv.last_signup_request_id = row.id
        inv.status = InvitationStatus.IN_PROGRESS.value
        await self._db.flush()

        await self._notify_inviter(
            inviter_user_id=inv.inviter_user_id,
            signup_request_id=row.id,
            invitation_id=inv.id,
            applicant_company_hint=row.company_name or inv.invitee_company_hint,
        )

        return SignupSubmitResponse(
            success=True,
            signup_request_id=row.id,
            message="회원가입이 완료되었습니다. 초대사의 확인 후 프로젝트 내역이 생성됩니다.",
            redirect_to_login=True,
        )

    async def _notify_inviter(
        self,
        inviter_user_id: int | None,
        signup_request_id: int,
        invitation_id: int,
        applicant_company_hint: str | None = None,
    ) -> None:
        """직상위(초대한 사람)에게 승인/반려 알림 insert."""
        if not inviter_user_id:
            return
        hint = (applicant_company_hint or "").strip() or "신규 협력사"
        notification = NtUserNotification(
            recipient_user_id=inviter_user_id,
            notification_type=NotificationType.SIGNUP_SUBMITTED_FOR_REVIEW.value,
            title="프로젝트 진입 요청",
            body=f"「{hint}」님(회사)의 가입 제출이 접수되었습니다. 프로젝트 진입 요청이 발생했습니다. 승인 또는 반려해 주세요.",
            invitation_id=invitation_id,
            signup_request_id=signup_request_id,
        )
        self._db.add(notification)
        await self._db.flush()
        await self._db.refresh(notification)
        from aifixr.apps.notification.v1.spokes.services.delivery_service import (
            deliver_nt_notification_safe,
        )

        await deliver_nt_notification_safe(self._db, notification)
