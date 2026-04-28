# Invitation API

게이트웨이 뒤에서 `main.py`에 **`/api/invitation`** 프리픽스로 마운트됩니다.  
실제 호출 경로는 **`/api/invitation/...`** 입니다.

---

## 1. 흐름 요약

1. **원청(구매)** 또는 **협력사**가 로그인 세션(현재는 헤더로 사용자 식별)으로 초대 발송 API 호출 → DB에 초대 저장 → 메일로 `FRONTEND_BASE_URL/invites/accept?token=...` 링크 발송.
2. **수신자**는 로그인 없이 **공개 API**로 링크를 연다 → 첫 방문 시 **`inv_link_claim` 쿠키**로 브라우저 고정(클레임) → 계약 미리보기 후 동의 API 호출.
3. **원청 구매 / ESG / 협력사**는 정책에 맞게 **이력·이벤트** 조회.

---

## 2. 인증 (임시)

| 구분 | 헤더 | 비고 |
|------|------|------|
| 보호 API | `X-Actor-User-Id: <iam_users.id>` | JWT 연동 후 제거·대체 예정 |
| 공개 API (`/public/...`) | 없음 | `public_token` + 쿠키로 제어 |

---

## 3. 권한 매트릭스

| 역할 | 초대 발송 | 이력 `/invitations/history` | 이벤트 `/invitations/{id}/events` |
|------|-----------|------------------------------|-------------------------------------|
| 원청 **구매** | `POST /opr/invitations` | 본인이 보낸 초대만 | 본인이 보낸 초대만 |
| 원청 **ESG** | 불가 (403) | **`project_id` 쿼리 필수**, 해당 프로젝트 초대 | **`project_id` 쿼리 필수**, 해당 프로젝트 초대만 |
| 원청 그 외 부서 | 발송·위 조회 불가 | — | — |
| **협력사** | `POST /sup/invitations` (본인 노드 하위만) | 본인이 보낸 초대만 | 본인이 보낸 초대만 |

협력사는 `supplier_profile.supplier_id`가 있어야 합니다.

---

## 4. 엔드포인트

### 4.1 원청 — 초대 발송

**`POST /opr/invitations`** · 인증 필요 · **구매(purchase)만**

- **Body** (`OprInviteCreateRequest`):
  - `project_id` (≥1) — `opr_supply_chain_nodes.project_id`와 일치 (프로젝트마다 동일 세부제품·협력사 노드가 따로 있음)
  - `product_variant_id` (≥1)
  - `supplier_id` (≥1) — 해당 세부제품의 **tier=1, 부모 없는** 공급망 노드와 일치해야 함
  - `invitee`: `company_name`, `contact_name`, `email`
  - `expire_days` (기본 7, 1~90)
- **데이터컨트랙트**: 요청으로 버전을 바꿀 수 **없음**. 서버가 **`is_current=true` 이고 `status=active`** 인 개정만 첨부 (`/api/data-contract/revisions/current` 와 동일 정책).
- **Response** `201` — `InvitationCreatedItem` (`id`, `status`, `sent_at`, `expires_at`, `public_token`, …)
- **실패 예**: 400(노드 불일치·**현재 적용 중 계약 없음**), 404(세부제품/제품), 500(`FRONTEND_BASE_URL` 없음), 502(메일 실패)

---

### 4.2 협력사 — 하위 초대 발송

**`POST /sup/invitations`** · 인증 필요 · **협력사(SUP)만**

- **Body** (`SupInviteCreateRequest`):
  - `parent_supply_chain_node_id` (≥1) — 해당 노드의 `supplier_id`가 **현재 사용자의 supplier_id**와 같아야 함
  - `invitee`, `expire_days` (기본 7, 1~90)
- **데이터컨트랙트**: 원청 초대와 동일 — 서버가 **`is_current=true` 이고 `status=active`** 인 현재 적용 개정만 첨부 (`require_current_revision_id_for_opr_invite`).
- **Response** `201` — `InvitationCreatedItem`
- **실패 예**: 400(노드 불일치·**현재 적용 중 계약 없음** 등), 403(노드 불일치)

---

### 4.3 발송 이력

**`GET /invitations/history`** · 인증 필요 · 구매/ESG/협력사

| Query | 설명 |
|-------|------|
| `project_id` | **ESG일 때 필수.** 해당 프로젝트 초대 목록 |
| `limit` | 기본 50, 최대 200 |
| `offset` | 기본 0 |

- **Response** `200` — `InvitationHistoryItem[]`

---

### 4.4 초대별 이벤트 타임라인

**`GET /invitations/{invitation_id}/events`** · 인증 필요

| Query | 설명 |
|-------|------|
| `project_id` | **ESG일 때 필수** (초대의 `project_id`와 일치해야 조회 가능) |

- **Response** `200` — `InvitationEventItem[]`
- **403** — 다른 사람이 보낸 초대이거나 ESG에서 프로젝트 불일치

---

### 4.5 공개 — 링크 열기 (계약 화면용)

**`GET /public/accept?token=<public_token>`** · 인증 없음

- **첫 방문**: `link_claim_secret` 발급 후 응답에 **`Set-Cookie: inv_link_claim`** 포함.
- **재방문**: 동일 브라우저에서 보낸 쿠키와 DB 시크릿이 맞아야 함. 다른 브라우저/쿠키 없음 → **403** (`LINK_CLAIM_DENIED` 이벤트 기록).
- **Response** `200` — JSON 본문 `PublicInvitePreviewResponse` (계약 메타, `existing_user_skip_signup`, `next_signup_url_hint` 등)
- **404 / 410** — 토큰 없음, 상태 불가, 만료

---

### 4.6 공개 — 데이터컨트랙트 동의

**`POST /public/accept-agreement`** · 인증 없음

- **Body** (`PublicAgreementAcceptRequest`): `public_token`
- **쿠키**: `inv_link_claim` 필수 (미리보기와 동일 브라우저)
- **멱등**: 이미 `contract_agreed_at` 있으면 같은 시각·플래그 반환
- **Response** `200` — `PublicAgreementAcceptResponse` (`status`, `invitation_id`, `contract_agreed_at`, `existing_user_skip_signup`)

---

### 4.7 헬스

**`GET /public/health`** — 모듈 로드·프록시 확인용 `{ "module": "invitation", "status": "ok" }`

---

## 5. 요청/응답 스키마 (필드 요약)

스키마 전체는 `v1/models/transfers/invitation_dto.py` 와 동일합니다.

| 모델 | 용도 |
|------|------|
| `InviteeInput` | 수신 회사/담당/이메일 |
| `OprInviteCreateRequest` / `SupInviteCreateRequest` | 발송 생성 |
| `InvitationCreatedItem` | 발송 API 응답 |
| `InvitationHistoryItem` | 이력 행 |
| `InvitationEventItem` | 이벤트 행 (`event_type`, `message`, `created_at`) |
| `PublicInvitePreviewResponse` | 공개 미리보기 |
| `PublicAgreementAcceptRequest` / `PublicAgreementAcceptResponse` | 공개 동의 |

---

## 6. 공개 링크 · 쿠키 동작

| 항목 | 값 |
|------|-----|
| 쿠키 이름 | `inv_link_claim` |
| 값 형식 | `{invitation_id}.{secret}` |
| 속성 | `HttpOnly`, `SameSite=Lax`, `Path=/`, `max_age` 7일 |
| `Secure` | `ENV=dev` 이면 `false`, 그 외 `true` |

메일에 넣는 링크는 서비스에서 `{FRONTEND_BASE_URL}/invites/accept?token={public_token}` 형태로 생성합니다 (프론트 호스트는 환경에 맞게).

---

## 7. 환경 변수

| 변수 | 용도 |
|------|------|
| `FRONTEND_BASE_URL` | 메일 내 초대 링크·가입 힌트 (**발송 시 필수**) |
| `INVITATION_MAIL_PROVIDER` | `logging`(기본)·비움 → 로그만; **`gmail`** → `GOOGLE_*` + Gmail API 발송; **`smtp`** → `SMTP_*` + `aifixr.shared.email` SMTP |
| `GOOGLE_CLIENT_ID` / `SECRET` / `REFRESH_TOKEN` | `gmail` 선택 시 필수 |
| `GOOGLE_SENDER_EMAIL` | 선택 — 없으면 연동 계정 프로필 주소를 From 으로 사용 |
| `GOOGLE_SENDER_NAME` | 선택(표시 이름) |
| `SMTP_*` | `smtp` 선택 시 (`SMTP_HOST`, `SMTP_FROM` 등) |
| `ENV` | `dev` 여부로 공개 쿠키 `Secure` 결정 |
| `DATABASE_URL` | (앱 공통) 영속화 |
| `DATA_CONTRACT_PUBLIC_BASE_URL` | (원청 대시보드) 문서 미리보기/다운로드 URL 생성 — `data_contract` 앱 참고 |

---

## 8. DB · 마이그레이션

- 테이블: `inv_invitations`, `inv_invitation_events`, `inv_invitation_attachments`
- 클레임·동의 컬럼: `claimed_at`, `link_claim_secret`, `contract_agreed_at`  
  → Alembic: `alembic/versions/e7a1b2c3d4e5_200320_invitation_claim_columns.py`

---

## 9. 코드 위치 (유지보수)

| 역할 | 경로 |
|------|------|
| 라우터 | `v1/routers/invitation_router.py` |
| 오케스트레이터 | `v1/hub/orchestrators/invitation_orchestrator.py` |
| 도메인 로직 | `v1/spokes/services/invitation_domain_service.py` |
| 리포지토리 | `v1/hub/repositories/invitation_app_repository.py` |
| 액터(VO) | `v1/models/transfers/invitation_actor_context.py` |
| Depends | `v1/routers/invitation_deps.py` |
| HTTP 가드 | `v1/routers/invitation_guards.py` |
| 접근 규칙 | `v1/spokes/services/invitation_access_rules.py` |
| 메일 포트 | `v1/spokes/services/email/` |
| 데이터컨트랙트 API | `aifixr/apps/data_contract/` — `DATA_CONTRACT_IMPLEMENTATION.md` |

---

## 10. OpenAPI

앱 기동 후 **`/docs`** 에서 `invitation` 태그로 동일 스펙 확인 가능합니다.
