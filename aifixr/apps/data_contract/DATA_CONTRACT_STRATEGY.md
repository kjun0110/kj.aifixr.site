# Data Contract (동의서) — kj 구현 전략

원청 전용 **데이터컨트랙트** 대시보드(버전 목록·현재 적용·미리보기/다운로드)와 **초대 메일 첨부 정책**을 `kj/aifixr/apps/data_contract`에 맞추기 위한 전략이다.  
비교 대상: `og/aifixr/apps/contract`.

**구현 상세·API·마이그레이션·환경변수**는 루트 **`DATA_CONTRACT_IMPLEMENTATION.md`** 를 본다.

---

## 1. og contract vs kj data_contract — 모델·범위

| 항목 | og `contract` | kj `data_contract` (현재·목표) |
|------|----------------|----------------------------------|
| 테넌시 | `organization_id` 단위로 버전 분리 | **원청 단일 스트림**(글로벌 `dc_contract_revisions`) — UI가 “원청사만”이면 조직 FK 없이도 가능. (나중에 멀티 테넌트 원청이면 `project_id`/`org_id` 확장 검토) |
| 식별자 | UUID | 정수 `id` + 사람이 읽는 `version_code`(예: DC-2026-03) |
| 문서 | DB `content` + `summary_pdf_url`(URL 직접 저장) | **`document_storage_key`**(객체 스토리지 키) — presigned URL로 미리보기/다운로드 |
| 활성 | `is_active` | `is_current` (**동시에 하나만 true** 권장) |
| 워크플로 | 라우터는 “활성만” 중심 | UI에 Draft/Review/Approved/Active/Retired — **1차는 DB 시드 + 간단 상태 필드**, 법무 워크플로 API는 후속 |
| API | `GET /contracts/active`, `GET /contracts/active/pdf` 리다이렉트 | **목록·상세·현재·PDF 스트림/리다이렉트**까지 확장 필요 |

---

## 2. kj 폴더 구조 전략 (invitation 과 정렬)

`kj/.../invitation` 과 동일한 층을 권장한다.

```
data_contract/v1/
  routers/           # /api/data-contract/... + data_contract_guards (HTTP 가드, JWT 전환 시 교체)
  hub/
    repositories/    # revision CRUD, is_current 단일화 쿼리
    orchestrators/   # 얇게 유지 가능
  spokes/
    services/        # 도메인 + access_rules(순수) + storage/(URL 어댑터)
  models/
    bases/           # DcContractRevision (+ 추후 status enum)
    transfers/       # API DTO
    enums/           # revision lifecycle (선택)
```

- **스토리지**: `spokes/services/storage/` 또는 공통 `aifixr/core` — `document_storage_key` → presigned GET URL.

---

## 3. API 설계 방향 (대시보드 + 초대 탭)

| 용도 | 제안 엔드포인트 | 비고 |
|------|-----------------|------|
| 현재 적용 중 | `GET /revisions/current` | `is_current=true` 1건, 메타 + 미리보기용 URL 획득 경로 |
| 버전 목록 | `GET /revisions` | 페이징, 상태 필터(후속) |
| 버전 상세 | `GET /revisions/{id}` | |
| 미리보기/다운로드 | `GET /revisions/{id}/document` 또는 presigned URL JSON | 브라우저는 새 탭/iframe; og처럼 Redirect도 가능 |
| (후속) 법무 등록 | `POST/PATCH` — 관리자·법무만 | 시드로만 가도 되면 Phase 2 |

**권한:** 원청(Opr)만. 협력사는 이 목록 API 호출 불가.  
**초대 탭의 “현재 동의서 미리보기”:** 프론트가 위 `current` 또는 동일 메타를 invitation 화면에서 호출.

---

## 4. 스키마 확장 (UI·정책 반영)

`DcContractRevision` 에 아직 없을 수 있는 것(마이그레이션으로 추가):

- **`status`** (draft / review / approved / active / retired) — 대시보드 카운터·배지.  
  - **신규 OPR 초대에 붙는 개정**은 `status=active` 이고 `is_current=true` 인 것만 허용(또는 `is_current`만 믿고 status는 표시용).
- **`effective_until`** (optional) — 퇴역 기간 표시.
- **`retired_at`** (optional)
- 담당자·승인자는 **표시용 문자열** 또는 FK(users) — 시드 단계에선 문자열로도 가능.

** invariant:** `is_current=true` 인 행은 최대 1개. 서비스에서 승격 시 트랜잭션으로 기존 current 해제.

---

## 5. 초대(invitation)와의 정책 정렬 — **반드시 손댈 부분**

### 5.1 원청(구매) 초대

- **요구:** 대시보드의 **현재 적용 중 동의서만** 메일 첨부, **초대 API에서 바꿀 수 없음**.
- **현재 kj:** `OprInviteCreateRequest.data_contract_revision_id` optional 로 **클라이언트가 지정 가능** → **제거하거나 서버가 무시**하고 항상 `is_current` 개정만 사용.
- **구현:** `_resolve_contract_revision_id` 에서 OPR 경로는 **`explicit` 무시**, `get_current_revision_id()` 만 호출. 첨부·`inv_invitations.data_contract_revision_id` 는 그 id 고정.

### 5.2 협력사 하위 초대

- **요구:** “현재”가 아니라 **자신이 초대받았을 때 묶인 계약 버전**과 **동일한 revision**을 첨부.
- **현재 kj:** `SupInviteCreateRequest` 도 optional `data_contract_revision_id` → **제거**하고 서버만 결정.
- **필요 데이터:** 협력사(또는 사용자)마다 **“내가 동의한/초대에 묶인 revision_id”** 가 있어야 함.  
  - 후보: **`IamSupplierProfile` (또는 동등 테이블)에 `data_contract_revision_id`** — 가입 완료 시 `sup_signup_requests` / 초대에서 복사.  
  - 없으면: 가입 완료 플로우에서 반드시 설정.
- **구현:** SUP 초대 시 `rev_id = actor_bound_revision(actor.user_id 또는 supplier_id)`; 없으면 400/403 과 명확한 메시지.

### 5.3 공개 미리보기·동의

- 이미 `inv_invitations.data_contract_revision_id` 로 **그 초대에 붙은 버전**을 노출 중 — **변경 없이 유지**하면 “하위 초대도 같은 버전 첨부”와 일관됨.

### 5.4 문서

- `INVITATION_API.md` — OPR/SUP 요청에서 `data_contract_revision_id` 제거(또는 deprecated) 반영.
- `EMAIL_API_WHERE.md` / 초대 첨부 설명 한 줄 보강(선택).

---

## 6. og에서 가져올 만한 것 · 가져오지 않을 것

**가져올 패턴**

- “활성 1건 조회” 개념 → kj는 `is_current`.
- 라우터에서 PDF는 **리다이렉트 vs 스트리밍** 중 스토리지에 맞게 선택.

**그대로 이식하지 않을 것**

- `organization_id` 필수 모델(원청 단일 스트림이면 불필요).
- UUID 중심 스키마.
- DB에 긴 `content` 본문 저장 — kj는 **파일은 스토리지**, DB는 메타+키.

---

## 7. 구현 단계 제안

1. **마이그레이션:** `dc_contract_revisions` 테이블 존재 확인·누락 시 생성; status 등 컬럼 추가.
2. **시드:** 법무가 나중에 넣더라도 개발용으로 `DC-2026-03` 등 1~2개 + `is_current` 하나.
3. **repo + service + router + main 마운트** (`/api/data-contract`).
4. **스토리지:** presigned URL 헬퍼 (S3/MinIO 등 환경변수).
5. **IAM:** 협력사 프로필(또는 동등)에 `data_contract_revision_id` 저장 경로 연결.
6. **invitation:** OPR/SUP DTO·도메인 서비스 수정(위 5절).
7. **프론트:** 대시보드·초대 탭이 같은 API 사용.

---

## 8. 요약

| 영역 | 전략 한 줄 |
|------|------------|
| data_contract | invitation 과 같은 v1 레이어; revision 목록·현재·문서 URL; 스토리지 키 기반 |
| og 대비 | 조직별 UUID 버전 대신 **글로벌 정수 revision + version_code** |
| 초대 OPR | **항상 `is_current`**, 요청 필드로 revision 변경 **불가** |
| 초대 SUP | **협력사에 묶인 revision** (프로필 등에 저장)으로 첨부 |
| DB | 협력사 revision 소스 없으면 **프로필(또는 동등) 컬럼 추가** 필수 |

이 문서는 구현 착수 시 체크리스트로 쓰고, 결정이 바뀌면 여기를 먼저 갱신한다.

---

## 9. 부록: `og/aifixr/apps/contract` 참고 사항 (연동 아님)

og와 **패키지 연동**할 필요는 없고, 아래는 구현 시 **검토할 만한 패턴·공백**이다.

### 9.1 가져오면 좋은 패턴

| og | kj에 적용 |
|----|------------|
| `ContractService.get_active_version_for_org` 주석에 **“초대 도메인에서 첨부용으로 사용”** 이라고 책임을 명시 | `DataContractService`(가칭)에 **`get_current_revision_for_invitation()`** 등 **초대가 import하기 쉬운 단일 진입점** 두기 |
| `ActiveContractResponse`에 `preview_url` / `download_url` / `used_for_invitation_attachment` 등 **탭·초대용 편의 필드** | DTO에서 `document_storage_key` 대신 **presigned URL**을 내려주거나, 프론트가 별도 문서 API만 호출하도록 **계약 명확화** |
| 활성이 없을 때 라우터에서 **404** | 현재 개정 없으면 **초대 발송도 실패**시켜야 하면 동일 정책 |
| `GET .../active/pdf` → **RedirectResponse** | 스토리지가 presigned면 **302 리다이렉트** 또는 JSON으로 URL 반환 중 하나로 통일 (프론트와 합의) |
| `ContractOrchestrator`에 **“이후 워크플로 확장”** 주석 | kj도 orchestrator를 얇게 두고 **상태 전이(법무)** 는 후속으로 확장 가능하게 |
| 초대(`inviting`)에서 발송 전 **활성 계약을 먼저 조회**한 뒤 없으면 400 | kj는 도메인 서비스 안에서 처리 중이지만, **“현재 개정 필수”** 정책은 동일하게 유지 |

### 9.2 og에 없어서 kj가 새로 해야 하는 것

- **버전 목록·상세·히스토리** API — og 라우터는 사실상 **active + pdf** 만 있음. 대시보드 UI는 kj에서 범위가 더 큼.
- **`SupplierContractAgreement`에 대응** — og는 초대-동의-계약버전 FK를 별도 테이블로 둠. kj는 **`sup_signup_requests.data_contract_revision_id`** 등으로 이미 분산되어 있으니 **중복 테이블 없이** 감사 요구만 맞출지 검토.
- **조직(`organization_id`) 단위** — og 모델과 다르게 kj는 **글로벌 `dc_contract_revisions`** 전제이므로 **그대로 복사하지 말 것**.

### 9.3 og와 다르게 두는 것 (의도적)

| og | kj |
|----|-----|
| 계약 본문 `content`를 DB Text로 보관 | 본문은 **파일 스토리지**, DB는 메타+`document_storage_key` |
| `summary_pdf_url` 문자열 | **키 → presigned** (또는 CDN 규칙) |
| UUID PK | 정수 `id` + `version_code` |

### 9.4 코드 위치 (og 쪽 빠른 탐색)

- 라우터: `og/.../contract/v1/routers/contracts.py`
- 서비스: `.../spokes/services/contract_service.py`
- 활성 조회: `.../hub/repositories/contract_repository.py`, `.../hub/orchestrators/contract_orchestrator.py`
- DTO: `.../models/transfers/contract.py`
- ORM: `.../models/bases/contract.py` (`DataContractVersion`, `SupplierContractAgreement`)
- 초대에서의 사용 예: `og/.../inviting/.../invitation_service.py` — `contract_version_id` 저장 및 `get_active_version_for_org` 호출 흐름

---

## 10. kj 베이스·스키마와의 연계 (`DOMAIN_AND_SCHEMA` 반영)

`kj/aifixr/apps/DOMAIN_AND_SCHEMA.md` 및 실제 `models/bases` 와 맞춘 대응표다.

| kj 자산 | 테이블/모델 | 전략에서의 역할 |
|---------|-------------|----------------|
| **data_contract** | `dc_contract_revisions` / `DcContractRevision` | 버전 목록·`is_current`·`document_storage_key` 의 **유일 원천**. 마이그레이션으로 `status` 등 확장. |
| **invitation** | `inv_invitations` | `data_contract_revision_id` — **발송 시점에 고정**된 첨부 개정. OPR은 `is_current`만, SUP는 **묶인 개정**만. |
| **invitation** | `inv_invitation_attachments` | 계약 PDF 스냅샷(키) 첨부 행 — 기존 플로 유지. |
| **iam** | `sup_signup_requests` | 가입 시 동의한 `data_contract_revision_id` — 감사·초대와의 정합성. |
| **iam** | `sup_profiles` / `IamSupplierProfile` | **현재 코드에는 `data_contract_revision_id` 컬럼 없음.** SUP 하위 초대에 “초대받을 때 버전”을 쓰려면 **Alembic으로 FK 추가** + 승인 시 초대에서 복사(§5.2). |

**이번 요구사항과의 대조**

| 요구 | 전략 반영 |
|------|-----------|
| 원청만·버전 기록·미리보기/다운로드 | §2·§3·§4 |
| 백엔드 시드, 법무 등록은 후속 | §4·§7 ( **“새 버전 요청”** API는 §3에 아직 행으로 없음 → 1차에 넣으면 표에 `POST /revisions/requests` 등 추가 ) |
| OPR 초대 = 현재만, 변경 불가 | §5.1 |
| SUP 초대 = 본인 묶인 버전(현재 아님) | §5.2 + **`sup_profiles` 컬럼 추가** 전제 |
| 초대 탭 = 현재 동의서 미리보기 | §3 `GET /revisions/current` (원청 권한) |

**결론:** 요구사항에 맞게 전략은 잡혀 있고, **`dc_*` / `inv_*` / `sup_signup_requests` 는 기존 베이스와 정합**. 다만 문서의 **“프로필에 revision”** 은 실제로는 **`sup_profiles` 마이그레이션**이 아직 없으므로 구현 시 §7 항목 5와 함께 반드시 진행하면 된다.
