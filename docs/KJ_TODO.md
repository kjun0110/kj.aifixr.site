# KJ 구현 백로그 · TODO (상세)

**최초 작성:** 2026-03-21  
**최종 갱신:** 2026-03-17 (KST) — 미구현·프론트·문서 갭 점검 반영

이 파일은 **직접 구현할 때 체크**할 수 있도록 풀어 쓴 목록입니다. 우선순위는 팀에서 조정하세요.

---

## 0. 제품 플로우 (한 줄)

**저장** (검증·이상치) → **PCF 산정** (하위 전부 전송 완료 + 자사 입력 준비) → **전송** (`transfer/share`) → 직상위 열람 + `submitted` + 알림.

- 별도 **「제출」API** 없음. `submitted` 는 **전송 완료 시** 갱신.

---

## A. Data Mgmt (`aifixr/apps/data_mgmt`)

### A.1 이미 반영된 것 (회귀·문서 동기화용)

- [x] 협력사 `PUT .../save` 성공 시 **`sup_data_submissions`** upsert (`draft`; `submitted`/`approved` 는 저장만으로 덮어쓰지 않음).
- [x] **`sup_monthly_data_states`** + 원청과 동일 패턴의 **`confirm_outlier_ack` / `outlier_review_phase`** (`SupSaveResponse` 확장).
- [x] 이상치 엔진은 **스텁**(경고 없음) — 구조만 맞춤; 실 알고리즘은 다른 담당.
- [x] **`SupDataMgmtRepository`**: `ensure_submission_after_save`, `upsert_sup_monthly_state`, `mark_submission_submitted`, `get_supply_chain_node_by_id` 등.
- [x] 상위 열람 API:  
  - 협력사: `GET .../sup/.../upstream-visible/suppliers/{child_supplier_id}/months/...`  
  - 원청 ESG: `GET .../opr/.../upstream-visible/...` (`team=esg`)
- [x] 응답 필드명 정리: `SupUpstreamVisibleResponse.sup_submission_status` 등.

### A.2 남은 일 (우선순위 높음)

- [ ] **인증**: `viewer_supplier_id`·`supplier_id` 쿼리 → **`X-Actor-User-Id` / JWT** 와 일치 검증 (위조 방지).
- [ ] **`sup_submission_status_logs`**: ORM/테이블만 존재 — 전송 시(또는 `draft`↔`revision` 등) **append insert + 조회 API(선택)** 미구현.
- [ ] **이상치 실구현**: `SupDataMgmtOutlierStubService` → 실제 룰/통계 모듈로 교체 (담당자와 인터페이스만 맞추면 됨).
- [ ] **알림 실패 시**: 전송 트랜잭션과 알림 **분리** 여부(권장: 전송 커밋 유지, 알림 실패는 로그만) 명문화.

### A.3 남은 일 (중간)

- [ ] 원청 `opr_*` 와 협력사 `sup_*` **월별 상태**를 PCF/리포트에서 **동일 용어**로 문서·UI 정리.
- [ ] `revision_requested` → 협력사 재저장 시 상태 전이 규칙(자동 `draft` 등) 코드화.
- [ ] **`DATA_MGMT_API.md` 동기화**: §「알림 연동」이 **구버전**(전송 시 `on_pcf_transfer_completed` 등 **현재 코드**로 수정). §6 SUP에 **`GET .../upstream-visible/...`**, `PUT .../save` 응답의 **`outlier_review_phase` / `confirm_outlier_ack`**(협력사 월상태) 명시.
- [ ] **테스트**: 연·월 경계, 노드 없음, 이중 전송·알림 멱등.

### A.4 더 이상 “필수 백로그”가 아닌 항목 (결정됨)

- ~~별도 제출 API~~ → **제품상 불필요** (전송 시 `submitted`).
- ~~`on_sup_submission_submitted` 단독 연결~~ → **`on_pcf_transfer_completed`** 가 대체 (레거시 함수는 유지 가능).

---

## B. PCF (`aifixr/apps/pcf`)

### B.1 이미 반영된 것

- [x] 원청 준비도: **1차 노드 전부 원청 전송** (`pcf_upstream_shares` SHARED·parent NULL).
- [x] 협력사 준비도: 자사 **`after_outlier`** + 직접 하위 **SHARED**.
- [x] 전송 후 `SupDataSubmission.submitted` + **`on_pcf_transfer_completed`** (조상 협력사 + 활성 OPR 사용자 알림).
- [x] API 필드명: `tier1_transfer_complete_count`, `all_tier1_transferred_to_opr`, `own_pcf_input_ready`, `all_children_transferred` 등.
- [x] 마이그레이션: `sup_monthly_data_states` (`f1e2d3c4b5a6`).

### B.2 남은 일

- [ ] **산정 엔진**: 플레이스홀더 CO₂ → 실제 LCA/BOM·배출계수 연동.
- [ ] **`PcfReadinessOprOut` 등 DTO**와 프론트 **버튼 활성화** 조건 문서·계약 고정 (`can_run_calculation`, `all_children_transferred` 등 — **OpenAPI·`pcf_api.py`와 동일 스펙**).
- [ ] **산정 결과 UI**: 현재 플레이스홀더 수치 → 실엔진 연동 시 표시 필드·단위 확정.
- [ ] (선택) 원청 배치 산정 시 **자사 공정활동 `after_outlier`** 도 함께 요구할지 제품 결정 후 코드 반영.
- [ ] **테스트**: 1차 0개일 때 `can_run_calculation` false 동작, 전송→열람 API E2E.

---

## C. 알림 (`aifixr/apps/notification`)

### C.1 이미 반영된 것

- [x] `PCF_TRANSFER_UPSTREAM`, `notify_pcf_transfer_all_upstream`, `list_all_upstream_user_ids_for_pcf_transfer`.
- [x] `data_mgmt_notification_trigger.on_pcf_transfer_completed` (순환 import 지연 로딩).
- [x] (기존) 마이그레이션, 인앱 CRUD, 가입·승인·수정요청·리마인드 스케줄러.

### C.2 남은 일

- [ ] **전송 알림**: OPR **전 사용자** 팬아웃이 과한지 → 프로젝트·역할(ESG만) 필터 검토.
- [ ] **수정요청** 상태 전이 API (`done` / `received`) 및 `MODIFICATION_*` 알림 마무리.
- [ ] (선택) WebSocket, 큐+워커, 멀티 인스턴스 스케줄러 락.
- [ ] 운영 env: `NOTIFY_BROADCAST_INCLUDE_OPR` 가 PCF 전송 알림과 **겹치는지** 문서 정리 (현재 전송 알림은 OPR 전원 포함 로직 별도).

---

## D. IAM (`aifixr/apps/iam`)

- [x] 승인/반려 API (`signup_review.py`).
- [ ] 컨트랙트 전용 가입 경로·`users` 연결 스펙 확정 후 구현.
- [ ] `sup_profiles.data_contract_revision_id` 고정 정책.
- [ ] `SIGNUP_FLOW.md` 와 코드 동기화.
- [ ] 반려 시 신청자 인앱(없으면 메일만) 정책.

---

## E. 초대 · 이메일(Gmail 등) · Data Contract · Supply Chain

### E.1 초대 (`invitation`)

- [ ] 링크 보안 (IP·만료·토큰) 점검·보강.
- [ ] **`FRONTEND_BASE_URL`**: 프론트 **회원가입·초대 수락 화면이 올라갈 사이트의 기본 URL**이 확정되면 KJ `.env` 및 스테이징/운영 시크릿에 넣기 — 메일 본문 `{FRONTEND_BASE_URL}/invites/accept?token=...` 생성에 필수 (`INVITATION_API.md`).
- [ ] **실메일 발송 검증** (스테이징에서 초대 API → 수신함 확인).

### E.2 KJ 이메일 — Gmail 구현 여부 (결정 + 작업)

`invitation/v1/spokes/services/email/` · 상세는 **`aifixr/apps/invitation/EMAIL_API_WHERE.md`** 참고.

- [x] **전략 B 반영**: `kj/aifixr/shared/email/` 에 Gmail·SMTP·`get_mailer()` 이전, `INVITATION_MAIL_PROVIDER=gmail` 시 실 발송 (`gmail_invitation_sender` → `GmailMailer`).
- [ ] **전략 A**: og `shared/email` **import 통일**은 하지 않음 (KJ 단일 트리 유지).
- [x] **`INVITATION_MAIL_PROVIDER`**: `logging` / `gmail` / `smtp` — `gmail`·`smtp` 시 `shared.email` 연결.
- [ ] **환경 변수** 정리: `GMAIL_*` / `SMTP_*` / `FRONTEND_BASE_URL`(위 E.1 항목과 연동) — `INVITATION_API.md`·`EMAIL_API_WHERE.md` 와 운영 문서 동기화.
- [ ] **notification** 쪽 반려·기타 메일도 동일 팩토리를 쓸지( `shared/email` 재사용 여부) 정리.

### E.3 Data Contract · Supply Chain

- [ ] **Data Contract**: 법무 워크플로, presigned URL, 문서·코드 갭.
- [ ] **Supply_chain**: SRM 1차와 노드 중복 정책, 트리 API 계약.

---

## F. 인증 · 게이트웨이

- [ ] JWT(또는 세션) 시 `invitation_deps`, data_mgmt·PCF·notification **일괄 전환**.
- [ ] `X-Actor-User-Id` 제거/폴백 기간 정책.

---

## G. 운영 · 품질

- [ ] `alembic upgrade head` 스테이징/프로덕 절차 (특히 **`sup_monthly_data_states`**, **`pcf_calculation_runs.product_variant_id`** 등 누적 마이그레이션).
- [ ] `requirements.txt` 설치 확인.
- [ ] **E2E (갱신된 플로우)**:  
  초대 → 가입·승인 → 협력사 **저장**(`draft`+`after_outlier`) → 하위 **전송** → 상위 **PCF 산정** → **transfer/share** → `submitted` + **PCF_TRANSFER_UPSTREAM** 알림 → 상위 **upstream-visible** 조회.
- [x] **게이트웨이 `application.yaml`**: KJ로 `/api/data-mgmt/**`, `/api/pcf/**`, `/api/notification/**`, `/api/invitation/**`, `/api/data-contract/**` 및 선택 `/api/test`, `/health` 프록시 추가됨 (`api.aifixr.site/gateway`).
- [ ] **운영 반영**: EC2(또는 스테이징)에서 게이트웨이 JAR 재배포·**`KJ_SERVICE_URI`** 확인 후 `curl`로 위 경로 스모크 테스트.

---

## I. 프론트엔드 연동 (화면 ↔ API 계약)

KJ 저장소에 웹 앱이 없을 수 있으므로, **프론트 팀과 공유할 체크리스트**로 둔다.

### I.1 공통

- [ ] **Base URL**: 게이트웨이 단일 도메인 (로컬/운영) — `api.aifixr.site/gateway/FRONTEND_API.md` 패턴.
- [ ] **인증 전제**: JWT 전까지 모든 변이 요청에 **`X-Actor-User-Id`** (초대·IAM과 동일 규약) — `invitation_deps` / `notification_deps` 주석 참고.
- [ ] **CORS·쿠키**: 운영 origin·인증 방식(헤더 vs Bearer) 합의.

### I.2 데이터 관리 (`/api/data-mgmt`)

- [ ] 협력사 **저장** `PUT .../save` 응답: **`outlier_review_phase`**, **`confirm_outlier_ack`** 로 노랑/확인 UX (레드는 4xx).
- [ ] 원청/협력사 **상위 열람** `GET .../upstream-visible/...` — 하위 월 **`sup_submission_status`** 등 표시 (경로는 `sup`·`opr` 라우터 주석·OpenAPI 확인).
- [ ] OPR **`team=purchase|esg|pcf`** 쿼리: 구매 읽기 전용·ESG 저장 권한 UI 반영.

### I.3 PCF (`/api/pcf` — `main.py`에서 `prefix=/api` + 라우터 `prefix=/pcf`)

- [ ] **준비도** `GET /readiness/opr` · `GET /readiness/supplier` → 산정 버튼 비활성 사유 문구.
- [ ] **산정** `POST /runs/execute/opr` · `.../supplier` → 로딩·에러·이력 `GET /runs`.
- [ ] **전송** `GET /transfer/readiness` → `POST /transfer/share` 순서; 성공 시 직상위 **upstream-visible** 노출 안내.
- [ ] (선택) `GET /bom-preview` — 세부제품·트리 선택 화면.

### I.4 알림 · 가입 (`/api/notification`, `/api/iam`, 초대)

- [ ] 알림함 **`GET /api/notification/items`** — 타입별 필터·읽음 처리(구현된 엔드포인트 기준).
- [ ] 가입·승인·수정요청 플로우는 `FRONTEND_API.md` IAM 섹션 + **실제 notification 라우터**와 맞춤.
- [ ] 초대 수락 URL: `FRONTEND_BASE_URL/invites/accept?token=...` (`INVITATION_API.md`).

### I.5 게이트웨이 문서 보강 (프론트 단일 진입점)

- [ ] **`api.aifixr.site/gateway/FRONTEND_API.md`** 에 아직 없거나 부실한 **`/api/data-mgmt`**, **`/api/pcf`**, **`/api/notification`**, **`/api/invitation`**, **`/api/data-contract`** 표 추가 — 상세는 각 앱의 `*_API.md` / OpenAPI 링크로 위임.

---

## H. 참고 경로 (빠르게 열기)

| 용도 | 경로 |
|------|------|
| 협력사 저장·이상치·submission | `data_mgmt/v1/spokes/services/sup_data_mgmt_service.py` |
| 협력사 repo (submission·월상태) | `data_mgmt/v1/hub/repositories/sup_data_mgmt_repository.py` |
| PCF 준비도·전송·알림 호출 | `pcf/v1/hub/orchestrators/pcf_orchestrator.py` |
| PCF repo (submission·월상태·share) | `pcf/v1/hub/repositories/pcf_repository.py` |
| PCF API DTO | `pcf/v1/models/transfers/pcf_api.py` |
| 전송 알림 트리거 | `notification/v1/spokes/services/data_mgmt_notification_trigger.py` → `on_pcf_transfer_completed` |
| 전송 알림 대상 해석 | `notification/v1/spokes/services/supply_chain_user_resolver.py` → `list_all_upstream_user_ids_for_pcf_transfer` |
| 레거시 월 최초 알림 | `notification_orchestrator.notify_month_first_submitted_upstream` (미연결 가능) |
| 협력사/원청 upstream-visible 라우터 | `data_mgmt/v1/routers/sup/sup_data_mgmt_router.py`, `opr/opr_data_mgmt_router.py` |
| PCF·데이터 플로우 문서 | `pcf/PCF_IMPLEMENTATION.md`, `data_mgmt/DATA_MGMT_API.md` |
| 초대 메일·Gmail 결정 가이드 | `invitation/EMAIL_API_WHERE.md`, `INVITATION_API.md` (`INVITATION_MAIL_PROVIDER`) |
| 프론트 Base URL·게이트웨이 prefix (일부 누락 가능) | `../api.aifixr.site/gateway/FRONTEND_API.md` |
| KJ 앱 마운트·경로 | `kj/main.py` (`/api/data-mgmt`, `/api/pcf` = `/api`+`/pcf`, `/api/notification` 동일) |

---

*이전에 “A만 하면 알림 된다”는 문구는 **전송 연동 후**로 바뀌었습니다. 남은 핵심은 **실인증·이상치 실구현·PCF 실산정·로그/멱등·E2E·프론트/게이트웨이 문서 동기화** 입니다.*
