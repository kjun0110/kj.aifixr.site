# IAM — 협력사 회원가입 플로우 (맥락·구현 정리)

**문서 용도**  
이 문서만 읽어도 **회원가입 관련 구현 내용 전반**(비즈니스 맥락, API, 3개 일치 규칙, 단계별 동작, 사용 테이블·파일, DTO, 미구현 항목)을 파악할 수 있도록 정리했다.  
**다른 기능**(초대·알림·승인/반려 처리·공급망 노드 생성·로그인 연동 등)과 연결할 때는 **이 문서를 우선 참고**해 일관되게 연동한다.

---

협력사만 회원가입 로직이 있으며, **초대 링크**로 진입한 사람이 데이터 컨트랙트 동의 후, 필요 시 회원가입 폼을 제출하고 **직상위 차사 승인 후** 로그인 가능해진다.  
프론트는 게이트웨이를 거쳐 IAM 라우터로 요청한다. 로그인·인증은 Java 쪽에서 나중에 게이트웨이와 연동 예정.

---

## 1. 비즈니스 맥락

### 1.1 참여자
- **초대하는 쪽**: 원청 또는 상위 협력사(직상위). 프로젝트·제품·세부제품에서 하위 차사를 초대할 때 **회사명, 담당자 이름, 담당자 이메일**을 입력하고 메일로 링크를 보낸다.
- **초대받는 쪽**: 협력사. 링크는 “메일 받은 사람만 들어갈 수 있게” 하며, 첫 클릭 IP 고정·암호화 등은 **향후 초대(invitation) 앱**에서 구현 예정이다.

### 1.2 두 가지 경로
- **경로 A — 컨트랙트만 → 직상위 승인/반려 알림**  
  **기존 회사이고, 담당자명·담당자 이메일까지 초대와 3개(회사명·담당자명·이메일) 모두 일치**하는 `sup_profiles` 가 이미 있으면, 데이터 컨트랙트 동의만 하고 회원가입 폼 없이 **직상위 차사에게 승인/반려 알림**만 간다.
- **경로 B — 컨트랙트 후 회원가입 폼 제출**  
  위 3개가 하나라도 없거나 다르면(신규 또는 불일치) **데이터 컨트랙트 화면 → 동의하고 계속하기 → 회원가입 정보 입력 화면**으로 이동한 뒤, 회사명·대표자명·사업자등록번호·소재지·담당자 이름·연락처·이메일·비밀번호·약관 동의를 입력하고 **회원가입 완료하기**를 누르면 **회원가입 요청**이 접수되고, 역시 **직상위 차사에게 승인/반려 알림**이 간다.

### 1.3 제출 후
- 회원가입을 “완료”해도 **즉시 로그인되지 않는다**. **로그인 화면**으로 이동시키고, **직상위 차사가 승인한 후에만** 로그인이 가능해진다.
- 이메일이 곧 **로그인 아이디(login_id)** 가 된다.

---

## 2. 아키텍처 (요청 흐름)

```
프론트 → 게이트웨이 → IAM 라우터 → 오케스트레이터 → 서비스(spokes) → 리포지토리(CRUD)
                              ↓
                        규칙 기반 데이터: v1/models/transfers
```

| 계층 | 경로 | 역할 |
|------|------|------|
| **라우터** | `v1/routers/signup.py` | HTTP 수신, DB 세션 주입, 오케스트레이터 호출 |
| **오케스트레이터** | `v1/hub/orchestrators/signup_orchestrator.py` | 라우터와 서비스 사이, 세션 전달 |
| **서비스** | `v1/spokes/services/signup_service.py` | 컨텍스트 조회, 컨트랙트 동의, 회원가입 제출, 직상위 알림 생성 |
| **리포지토리** | `v1/hub/repositories/` | 초대·가입 신청·프로필·유저 CRUD |
| **transfers** | `v1/models/transfers/signup.py` | 요청/응답 DTO (Pydantic) |

---

## 3. API 엔드포인트

마운트 prefix: **`/api/iam`** (예: `main.py` 에서 `include_router(signup_router, prefix="/api/iam")`).

| 메서드 | 경로 | 설명 |
|--------|------|------|
| **GET** | `/api/iam/signup/{invite_token}` | 초대 링크 진입 시 **컨텍스트** 조회. `need_full_signup`, 표시용 초대 정보(회사명·담당자명·이메일), 계약 개정 ID 등 |
| **POST** | `/api/iam/signup/{invite_token}/contract-consent` | **데이터 컨트랙트 동의**. Body: `agreed`, `signature_name`. 3개 일치 시 직상위 알림만, 아니면 `signup_form` 다음 단계 |
| **POST** | `/api/iam/signup/{invite_token}/submit` | **회원가입 폼 제출**. Body: 회사 정보 + 담당자 정보 + 비밀번호·약관 동의. 직상위 알림 생성, `redirect_to_login: true` |

`invite_token` 은 초대 링크의 토큰(예: `aifixr.site/signup/<invite>` 의 `<invite>`). 링크 검증(IP·암호화)은 향후 초대 앱에서 처리.

---

## 4. “3개 일치” 규칙 (컨트랙트만 플로우)

- **조건**: 초대 시 입력한 **회사명**(`invitee_company_hint`) · **담당자 이름**(`invitee_name`) · **담당자 이메일**(`invitee_email`)이, **같은 프로젝트**의 `sup_profiles` 에 있는 한 행과 **세 값 모두 일치**할 때만 **컨트랙트만** 플로우로 간주한다.
- **판단 위치**: `SupProfileRepository.find_existing_for_invitation(project_id, invitee_email, invitee_company_hint, invitee_name)`. 세 값 중 하나라도 비어 있거나, 일치하는 프로필이 없으면 `None` → `need_full_signup=True`.
- **초대 쪽**: `inv_invitations` 에 **`invitee_name`** 컬럼이 있어야 3개 일치 판단이 가능하다. (invitation 앱 모델·README 반영됨.)

---

## 5. 플로우 단계별 동작

### 5.1 GET 컨텍스트 (`get_signup_context`)
1. `invite_token` → `InvitationRepository.get_by_public_token` 으로 초대 조회. 없거나 status 비허용 → `need_full_signup=True`, 메시지로 “유효하지 않거나 만료된 초대 링크”.
2. 해당 초대로 **이미 제출된 신청**(`pending_approval`)이 있으면 → `need_full_signup=False`, “이미 제출된 신청이 있습니다…” 메시지.
3. **3개 일치**하는 `sup_profiles` 가 있으면 → `need_full_signup=False`. 없으면 → `need_full_signup=True`.
4. 응답에 `invitation_id`, `data_contract_revision_id`, `invitee_company_hint`, `invitee_name`, `invitee_email` 등 표시용 정보 포함.

### 5.2 POST 컨트랙트 동의 (`contract_consent`)
1. `agreed` 가 아니면 `next_step=error`.
2. 초대 재조회. 없으면 `next_step=error`.
3. **3개 일치** 프로필이 있으면:  
   `SignupRequestRepository.create_minimal_for_existing_company` 로 **미니멀** `sup_signup_requests` 행 생성(status=`pending_approval`), **직상위 알림** insert → `next_step=notification_sent`.
4. 없으면:  
   `create_draft_with_contract` 로 **DRAFT** 행 생성(서명명·계약 개정·동의 시각만) → `next_step=signup_form`.

### 5.3 POST 회원가입 제출 (`submit_signup`)
1. 약관 미동의 시 실패 응답.
2. 초대 재조회. 없으면 실패.
3. **이메일(login_id)** 이 이미 `users` 에 있으면 실패 (“이미 사용 중인 이메일”).
4. 비밀번호 해시(passlib bcrypt 권장).
5. 해당 초대에 **DRAFT** 가 있으면 → `update_to_submitted` 로 같은 행을 회원가입 폼 값으로 채우고 status=`pending_approval`. 없으면 → `create_full_submitted` 로 새 행 생성.
6. **직상위 알림** insert.
7. 성공 응답, `redirect_to_login: true` → 클라이언트에서 로그인 화면으로 이동.

---

## 6. 알림

- **직상위(초대한 사람)** 에게만 알림: `nt_user_notifications` 에 insert.  
  `recipient_user_id` = `inv_invitations.inviter_user_id`,  
  `notification_type` = `SIGNUP_SUBMITTED_FOR_REVIEW`,  
  `signup_request_id` = 생성·갱신된 `sup_signup_requests.id`.  
- 이메일 발송은 별도(구현 시 알림 테이블과 연동 가능).

---

## 7. 사용 테이블·앱

| 테이블/앱 | 용도 |
|-----------|------|
| **inv_invitations** | 초대 1건. `public_token`, `invitee_company_hint`, `invitee_name`, `invitee_email`, `inviter_user_id`, `data_contract_revision_id` 등. (invitation 앱) |
| **sup_signup_requests** | 가입 신청. invitation_id, status(draft / pending_approval / approved / rejected), 회사·담당자·계약 동의 정보, 비밀번호 해시 등. (IAM) |
| **sup_profiles** | 승인된 협력사 프로필. 3개 일치 판단 시 `project_id`, `company_name`, `name`, `email` 비교. (IAM) |
| **users** | login_id 중복 검사. 승인 시 여기에 행 생성(별도 승인 처리 로직). (IAM) |
| **nt_user_notifications** | 직상위 알림. (notification 앱) |
| **dc_contract_revisions** | 계약 개정. invitation 이 참조, 동의 시각·revision 은 signup_request 에 기록. (data_contract 앱) |

---

## 8. 파일 위치 요약

```
kj/aifixr/apps/iam/
├── SIGNUP_FLOW.md                    # 본 문서
├── v1/
│   ├── routers/
│   │   ├── __init__.py
│   │   └── signup.py                 # GET/POST signup, contract-consent, submit
│   ├── hub/
│   │   ├── orchestrators/
│   │   │   ├── __init__.py
│   │   │   └── signup_orchestrator.py
│   │   └── repositories/
│   │       ├── __init__.py
│   │       ├── invitation_repository.py   # get_by_public_token
│   │       ├── signup_request_repository.py  # create_minimal, create_draft, update_to_submitted, create_full_submitted
│   │       ├── sup_profile_repository.py    # find_existing_for_invitation (3개 일치)
│   │       └── user_repository.py          # exists_login_id
│   ├── spokes/
│   │   └── services/
│   │       ├── __init__.py
│   │       └── signup_service.py     # get_signup_context, contract_consent, submit_signup, _notify_inviter
│   └── models/
│       ├── bases/                    # users, sup_signup_requests, sup_profiles 등 (README.md 참고)
│       ├── transfers/
│       │   ├── __init__.py
│       │   └── signup.py             # SignupContextResponse, DataContractConsentRequest/Response, SignupSubmitRequest/Response
│       └── enums/                    # IamSignupRequestStatus 등
```

---

## 9. DTO 요약 (transfers)

- **SignupContextResponse**: `need_full_signup`, `invitation_id`, `data_contract_revision_id`, `invitee_company_hint`, `invitee_name`, `invitee_email`, `message`.
- **DataContractConsentRequest**: `agreed`, `signature_name`.
- **DataContractConsentResponse**: `next_step` (signup_form | notification_sent | error), `signup_request_id`, `message`.
- **SignupSubmitRequest**: 회사명·대표자명·사업자등록번호·소재지·담당자 이름·연락처·이메일·비밀번호·비밀번호 확인·약관 동의. 비밀번호 일치 검증 포함.
- **SignupSubmitResponse**: `success`, `signup_request_id`, `message`, `redirect_to_login`.

---

## 10. 미구현·향후

- **로그인**: Java 쪽에서 게이트웨이 연동 후 처리. IAM은 회원가입 요청·승인 전 로그인 불가만 보장.
- **승인/반려 처리**: `sup_signup_requests.status` 를 `approved` / `rejected` 로 바꾸고, 승인 시 `users` + `sup_profiles` 생성하는 API·서비스는 **초대 또는 알림 쪽에서 나중에 구현** 예정. (직상위가 알림에서 “가입 신청 접수”를 보고 들어가서 승인/반려하는 흐름.)
- **회원가입 승인 시 상위 차사 전원 알림**: 승인 완료 시 “OO 회사가 공급망에 참여했습니다” 등으로 **공급망 트리 상위(직상위 → … → 원청)** 전원에게 알림을 보내는 것은 **알림 앱에서 나중에 구현**. notification 앱에 `SIGNUP_APPROVED_BROADCAST` 타입이 있으며, 승인 이벤트 수신 후 체인 상위 사용자 목록을 구해 `nt_user_notifications` 에 넣거나 이메일/푸시 연동하면 됨.
- **초대 링크 보안**: IP 고정·암호화 등은 invitation 앱에서 구현 예정.
- **비밀번호 (passlib bcrypt)**  
  - **bcrypt**: 비밀번호를 단방향 해시로 저장할 때 쓰는 방식. 소금(salt)·반복 횟수로 같은 비밀번호도 저장값이 달라지고, 추측·사전 공격에 상대적으로 강함.  
  - **passlib**: Python에서 bcrypt·argon2 등 여러 해시를 같은 인터페이스로 쓰게 해 주는 라이브러리. `passlib.hash.bcrypt.hash(plain)` 으로 해시 후 DB에 저장.  
  - 현재 코드는 passlib 있으면 bcrypt, 없으면 개발용 단순 해시 사용. **운영 환경에서는 `passlib[bcrypt]` 설치 후 사용 필수.**

---

*문서 기준: 회원가입 플로우 맥락 및 IAM 앱 내 구현 구조. 다른 기능과 연동 시 회원가입 쪽 진입점·테이블·플로우는 본 문서를 기준으로 참고한다.*
