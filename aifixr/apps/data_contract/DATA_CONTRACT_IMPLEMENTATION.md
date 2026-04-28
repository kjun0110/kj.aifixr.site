# Data Contract 구현 정리 (`kj/aifixr/apps/data_contract`)

전략 문서: `DATA_CONTRACT_STRATEGY.md`  
API 베이스 경로: **`/api/data-contract`** (`main.py` 마운트)

---

## 1. 목적·범위

- **원청(Opr) 전용** REST API: 버전 목록, 현재 적용 개정, 상태별 건수, 문서 미리보기/다운로드용 리다이렉트.
- **협력사**는 이 API를 쓰지 않음. 수신자·공개 초대 화면의 계약 메타는 **`/api/invitation/public/...`** 응답에 포함.
- **초대 메일 첨부 정책** (invitation 앱에서 구현됨):
  - **원청(구매) 초대**: 항상 **`is_current=true` + `status=active`** 인 개정만 (클라이언트가 버전 지정 불가).
  - **협력사 하위 초대**: **`sup_profiles.data_contract_revision_id`** → 없으면 **`sup_signup_requests.data_contract_revision_id`** (가입 신청에 연결된 경우).

---

## 2. 폴더 구조

```
data_contract/
  DATA_CONTRACT_STRATEGY.md      # 설계·og 비교·초대 정책
  DATA_CONTRACT_IMPLEMENTATION.md # 본 문서 (구현 상세)
  v1/
    routers/
      data_contract_router.py
      data_contract_guards.py     # require_opr_for_data_contract (HTTP)
    hub/
      repositories/
        contract_revision_repository.py
      orchestrators/
        contract_revision_orchestrator.py  # 확장용 얇은 레이어 (라우터는 서비스 직결)
    spokes/
      services/
        data_contract_access_rules.py     # 원청만 등 순수 규칙
        data_contract_domain_service.py   # 목록·current·초대용 ID 강제
        storage/
          contract_document_urls.py       # document_storage_key → URL
    models/
      bases/
        dc_contract_revision.py
      enums/
        dc_revision_status.py
      transfers/
        revision_dto.py
```

---

## 3. 데이터 모델 (`dc_contract_revisions`)

| 컬럼 | 설명 |
|------|------|
| `id` | PK |
| `version_code` | 고유, 표시용 (예: DC-2026-03) |
| `title` | 약정 명칭 |
| `document_storage_key` | 객체 스토리지 키 (PDF 등) |
| `summary` | 요약·변경점 (optional) |
| `effective_from` | 시행 시작 |
| `is_current` | **전역에서 하나만 true** 권장 (부분 유니크 인덱스) |
| `status` | `draft` / `review` / `approved` / `active` / `retired` (`DcRevisionStatus`) |
| `effective_until`, `retired_at` | 표시·퇴역 (optional) |
| `approver_label` | 담당·승인자 문자열 (시드/법무) |
| `created_at`, `updated_at` | `TimestampMixin` |

### `sup_profiles` 연동

- **`data_contract_revision_id`** (nullable, FK → `dc_contract_revisions`): 협력사 사용자가 **가입·초대에 묶인** 개정. 하위 초대 첨부의 1순위 소스.
- 승인 처리에서 `users` + `sup_profiles` 생성 시 **반드시** 초대/신청에 있던 `data_contract_revision_id`를 복사하는 것을 권장 (승인 API 구현 시).

---

## 4. Alembic

- 리비전: **`f8e9d0c1b2a3_data_contract_revision_columns_sup_profile_dc.py`**
- 내용:
  - `dc_contract_revisions` 에 `status`, `effective_until`, `retired_at`, `approver_label` 추가
  - **`uq_dc_contract_revisions_one_current`**: `is_current = true` 인 행은 최대 1건 (PostgreSQL partial unique index)
  - `sup_profiles.data_contract_revision_id` + 인덱스
  - 개발용 시드: `DC-2026-02` (retired), `DC-2026-03` (active + current)

**주의**

- 기존 DB에 `is_current=true` 인 행이 **둘 이상**이면 인덱스 생성이 실패합니다. 사전 정리 필요.
- `dc_contract_revisions` 테이블이 없으면(베이스라인 마이그레이션 미적용 등) 이 리비전은 실패합니다. `alembic upgrade head`(`f9e8d7c6b5a4`)로 스키마가 먼저 있어야 합니다.

---

## 5. API 요약

인증: **`X-Actor-User-Id`** (invitation 앱과 동일).  
권한: **`user_type=opr`** 만 허용 (`require_opr_for_data_contract`).

| Method | Path | 설명 |
|--------|------|------|
| GET | `/revisions/current` | 현재 적용 중 1건 + `document_preview_url` / `document_download_url` (환경변수 있을 때) |
| GET | `/revisions/status-counts` | 상태별 건수 (대시보드 카드) |
| GET | `/revisions` | 목록, `?status=` 필터 |
| GET | `/revisions/{id}` | 상세 |
| GET | `/revisions/{id}/document` | `DATA_CONTRACT_PUBLIC_BASE_URL` 로 조합한 URL로 **302** |
| GET | `/health` | 헬스 |

---

## 6. 환경 변수

| 변수 | 설명 |
|------|------|
| **`DATA_CONTRACT_PUBLIC_BASE_URL`** | 문서 키 앞에 붙여 절대 URL 생성. 예: `https://cdn.example.com/bucket` 또는 CloudFront 베이스. **없으면** DTO의 `document_*_url` 은 `null`, `/document` 리다이렉트는 **503**. |
| `DATABASE_URL` | 공통 |

운영에서 S3 presigned만 쓸 경우: 이 헬퍼를 **presigned 생성기**로 교체하면 됩니다 (`spokes/services/storage/contract_document_urls.py`).

---

## 7. 초대 앱과의 연결

- **`DataContractDomainService.require_current_revision_id_for_opr_invite()`**  
  → 원청 초대(`create_and_send_opr`)·협력사 하위 초대(`create_and_send_sup`) **공통**으로 호출되어 **현재 active 개정**만 메일에 첨부.
- 초대 DTO **`OprInviteCreateRequest` / `SupInviteCreateRequest`** 에서 **`data_contract_revision_id` 필드 제거**됨.

문서: `invitation/INVITATION_API.md` 동기화됨.

---

## 8. 미구현·후속 (전략 문서와 동일)

- 법무 **새 버전 등록·승인·상태 전이** API (`POST`/`PATCH`).
- **S3 presigned** 전용 구현체.
- 승인 시 **`sup_profiles.data_contract_revision_id`** 자동 복사 (IAM 승인 API 쪽).

---

## 9. 빠른 검증

```bash
cd kj
alembic upgrade head
python -c "from main import app; from aifixr.apps.data_contract.v1.routers import data_contract_router; print('ok')"
```

OpenAPI: `/docs` → `data-contract` 태그.
