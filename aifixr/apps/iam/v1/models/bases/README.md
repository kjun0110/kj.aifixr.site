# IAM bases — 스키마 설명

**역할**: 로그인 주체(`users`), 원청·협력사 **확장 프로필**, 협력사 **가입 신청**까지 IAM 도메인의 물리 테이블을 정의한다. 초대는 **`inv_invitations`**, 계약 버전은 **`dc_contract_revisions`**(data_contract). 가입 시 **동의한 revision·동의 시각**은 `sup_signup_requests`에 기록.

---

## 네이밍

| 구분 | 테이블 접두사 | 예시 |
|------|----------------|------|
| 원청(OPR) | `opr_` | `opr_profiles` |
| 협력사(SUP) | `sup_` | `sup_profiles`, `sup_signup_requests` |
| 공통 | 없음 | `users` |

**파이썬 모듈 ↔ 테이블**: `user.py`→`users`, `opr_profile.py`→`opr_profiles`, `sup_profile.py`→`sup_profiles`, `sup_signup_request.py`→`sup_signup_requests`. 클래스명은 `IamUser`, `IamOprProfile` 등 유지.

**공통 컬럼**: 모든 테이블에 `created_at`, `updated_at` (TimestampMixin, timestamptz).

**열거형**: 앱에서는 `StrEnum`으로 다루고, DB에는 보통 `varchar(n)`에 허용 문자열만 넣는다. (PostgreSQL 네이티브 `ENUM` 미사용 전제.)

---

## 전체 흐름

1. **원청 사용자**  
   타 시스템 등에서 이미 조직에 등록된 계정을 가정하고, 본 시스템에는 **`users`(user_type=`opr`)** 와 **`opr_profiles`** 1:1로 반영한다. (가입 신청 테이블 없음.)

2. **협력사 사용자**  
   초대(invitation) → 데이터컨트랙트 동의 → (신규) 회원가입 폼 제출 → **`sup_signup_requests`** `pending_approval` → **제출과 동시에 `users`(user_type=`sup`) 생성·로그인 가능**(비밀번호 가입 기준). **`sup_profiles`** 및 공급망 스코프는 직상위 **승인** 시에만 연결된다. 승인 전에는 프로젝트 목록 등 스코프 API가 비어 있을 수 있다. 반려 시 정책에 따라 `users` 유지 여부는 별도 처리.

---

## 단일 `users` 테이블을 쓰는 이유

원청·협력사 모두 **같은 `users` 테이블**에 `login_id`·`password_hash`를 둔다. **`user_type`**(`opr`|`sup`)으로 구분하고, 회사·부서·스코프는 각각 **`opr_profiles` / `sup_profiles`** 에만 둔다.

| 방식 | 장점 | 단점 |
|------|------|------|
| `users` 단일 | 인증·세션·`login_id` 전역 unique 규칙을 한곳에서 유지 | 원청/협력사 DB를 **물리 분리**해야 하는 규제가 있으면 맞지 않을 수 있음 |
| 로그인 테이블 분리 | 저장소·권한을 완전히 나누기 쉬움 | 스키마·운영이 두 갈래, ID 정책 중복 관리 |

**부서**: **ESG / 구매** 같은 고정 구분은 **원청만** (`opr_profiles.department`). 협력사는 조직 형태가 다양하므로 **`sup_profiles.department_name`** 은 자유 텍스트(미입력 가능).

---

## 1. `users` (공통 로그인)

로그인에 필요한 최소 정보만 보관한다. 실명·회사명 등은 프로필 테이블에 둔다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 내부 식별자. 다른 테이블 FK의 기준. |
| login_id | varchar(128) | N | 로그인 시 입력하는 **아이디**. 실명(`name`)과 무관. 원청·협력사 공통으로 **전역 unique**. |
| password_hash | varchar(255) | N | 평문 비밀번호가 아니라 **해시만** 저장한다. |
| user_type | varchar(16) | N | **IamUserType**: `opr`(원청) / `sup`(협력사). 인가·화면 분기의 1차 기준. |
| is_active | boolean | N | 로그인 허용 여부. 협력사는 승인 전 `false` 권장. 원청은 온보딩 정책에 맞게 설정. |
| created_at | timestamptz | N | 행 최초 생성 시각. |
| updated_at | timestamptz | N | 행 마지막 수정 시각. |

---

## 2. `opr_profiles` (원청 확장 프로필)

`user_type=opr` 인 `users` 행과 **정확히 1:1**. 원청 **법인**은 `opr_company_orgs` FK로만 참조하고, 회사명·사업자번호는 프로필에 중복 저장하지 않는다. 부서(ESG/구매)·부서 표시명·직급·담당자 연락처는 프로필에 둔다.

**사번(`employee_id`)**  
- 형식: `OPR-{SCOPE}-{일련}` — `department` 가 `esg` → `ESG`, `purchase` → `PUR`, 일련은 해당 스코프에서만 증가.  
- **자동 부여**: `allocate_next_opr_employee_id`(async) / `allocate_next_opr_employee_id_sync`(동기) — `opr_employee_id_counters` 를 `UPDATE … RETURNING` 으로 올려 **동시 요청에도 중복 없음**.  
- **유니크**: DB에 `employee_id` 가 NULL/빈 문자열이 아닌 행에 대해 **전역 유일**(부분 유니크 인덱스).  
- **수동 입력** 시에도 위 형식·스코프 규칙을 지키고, 카운터와 어긋나지 않게 `opr_employee_id_counters` 를 함께 갱신해야 한다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 프로필 행 식별자. |
| user_id | int, FK→users.id, UNIQUE | N | 대응하는 로그인 사용자. 한 사용자당 원청 프로필은 하나. |
| opr_company_org_id | int, FK→opr_company_orgs.id | N | 소속 원청 법인 마스터. `ON DELETE RESTRICT`(법인 삭제 시 참조 중이면 차단). |
| employee_id | varchar(64) | Y | 사번. 비어 있지 않으면 전역 유일. 자동 채번 권장. |
| department | varchar(32) | N | **IamOprDepartment**. DB 값은 `esg` 또는 `purchase` 만 허용(업무 구역: ESG 담당 vs 구매 담당). |
| department_name | varchar(128) | Y | 부서 **표시명**(예: ESG팀, 구매팀). 원천/화면용. |
| position | varchar(64) | Y | 직급·직책 등 자유 텍스트(예: 상무 / 팀장). `sup_profiles.position` 과 유사. |
| name | varchar(128) | N | 담당자 **실명**. |
| email | varchar(256) | Y | 이메일. |
| contact | varchar(64) | Y | 전화 등 기타 연락처. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

### `opr_employee_id_counters` (원청 사번 일련)

`employee_id` 자동 채번 전용. `scope_key`(`ESG`, `PUR` 등)당 1행, `last_serial` 을 증가시키며 `OPR-{SCOPE}-{일련}` 생성. 마이그레이션으로 생성·기존 `opr_profiles` 최댓값으로 시드된다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| scope_key | varchar(16), PK | N | `ESG`, `PUR` (department → scope 매핑은 코드 참고) |
| last_serial | int | N | 해당 스코프에서 마지막으로 부여한 일련 |
| created_at / updated_at | timestamptz | N | TimestampMixin |

---

## 신청(`sup_signup_requests`) vs 프로필(`sup_profiles`)

| | `sup_signup_requests` | `sup_profiles` |
|--|------------------------|----------------|
| 목적 | 가입 **절차** 및 **이력**(초안·제출·승인/반려) | 승인된 협력사 계정의 **현재 정본** |
| `users` 연결 | 승인 전까지 없음. 반려 시 계정 미생성 | 반드시 `users`(sup) 와 1:1 |
| 비고 | 반려 사유·검토자·검토 시각 보관 | `project_id`·`supplier_id`로 공급망 **스코프** 고정 |

승인 처리 시 `users` + `sup_profiles` 를 만들고, `sup_profiles.sup_signup_request_id` 로 당시 신청 행을 남겨 감사·추적에 쓸 수 있다.

---

## 3. `sup_signup_requests` (협력사 가입 신청)

초대 링크로 들어온 뒤 **데이터컨트랙트 동의 → (신규면) 회원가입 폼 제출 → 직상위 승인 대기 → 승인/반려** 까지의 상태를 이 테이블이 진행한다. **기존 회사이고 담당자명·담당자 이메일까지 초대와 3개(회사명·담당자명·이메일) 모두 일치하는 `sup_profiles` 가 있으면** 컨트랙트만 맺고 `pending_approval` 로 올려 직상위 승인/반려 알림만 보내는 **미니멀 행** 가능. 하나라도 없거나 다르면 회원가입 폼 필요. 초대 URL·계약 첨부 등은 invitation 모듈에서 관리. HTTP 플로우는 **`v1/routers/signup.py`** 참고.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 신청 건 식별자. |
| invitation_id | int, FK→inv_invitations.id | N | 어떤 초대에 대한 신청인지 (index). |
| status | varchar(32) | N | **IamSignupRequestStatus** (아래 표 참고). 기본값 `draft`. |
| login_id | varchar(128) | Y | 가입 후 `users.login_id` 와 동일하게 쓸 값. 협력사는 보통 **이메일(아이디)**. 제출 시 전역 중복 검사. |
| password_hash | varchar(255) | Y | 제출 시점에만 채움. 승인 시 해당 값으로 `users` 행 생성. |
| business_reg_no | varchar(64) | Y | 신청 시 입력한 사업자등록번호. |
| company_name | varchar(255) | Y | 신청 시 회사명. |
| rep_name | varchar(128) | Y | **대표자명** (회원가입 폼). 기존 회사·컨트랙트만 경로에서는 null 가능. |
| address | varchar(512) | Y | **소재지**. 기존 회사·컨트랙트만 경로에서는 null 가능. |
| department_name | varchar(128) | Y | 협력사 조직 내 부서명(자유 입력). 원청 ESG/구매 구분과 무관. |
| position | varchar(64) | Y | 직급. |
| name | varchar(128) | Y | **담당자 실명**. `draft` 단계에서 데이터컨트랙트 **서명(성명)** 으로만 채운 경우도 있음. |
| email | varchar(256) | Y | 이메일. |
| contact | varchar(64) | Y | 연락처. |
| reviewed_at | timestamptz | Y | 승인 또는 반려를 처리한 시각. |
| reviewed_by_user_id | int, FK→users.id | Y | 처리한 **원청 등 직상위** 사용자(`users.id`). |
| rejection_reason | text | Y | 반려 시 사유. 승인이면 보통 null. |
| data_contract_revision_id | int, FK→dc_contract_revisions.id | Y | 동의한 계약 개정. **제출 시** invitation에 붙은 revision과 일치하도록 필수 권장. |
| data_contract_consented_at | timestamptz | Y | 화면에서 동의 체크한 시각. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**IamSignupRequestStatus (의미)**

| 값 | 설명 |
|----|------|
| `draft` | 제출 전. 계약 동의 직후·회원가입 폼 입력 전(서명만 `name` 등) 상태 포함. |
| `pending_approval` | 제출 완료. 직상위 승인 대기. |
| `approved` | 승인됨. 이후 `users`(sup) + `sup_profiles` 생성 처리 대상. |
| `rejected` | 반려. 계정 미생성. 사유는 `rejection_reason` 참고. |

---

## 4. `sup_profiles` (협력사 확장 프로필, 승인 후)

`user_type=sup` 인 사용자와 1:1. **어느 프로젝트·어느 협력사(1차) 소속으로 활동하는지**를 `project_id`·`supplier_id` 로 묶는다. (`opr_projects` / `opr_suppliers` 참조.)

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 프로필 행 식별자. |
| user_id | int, FK→users.id, UNIQUE | N | 협력사 로그인 계정. 한 계정당 프로필 하나. |
| sup_signup_request_id | int, FK→sup_signup_requests.id | Y | 승인된 가입 신청 행. 없을 수 있음(예: 관리자 수동 생성 시). |
| project_id | int | N | 활동 스코프가 묶이는 **프로젝트** (`opr_projects.id`). |
| supplier_id | int | N | 해당 프로젝트에서의 **1차 협력사** (`opr_suppliers.id`). |
| business_reg_no | varchar(64) | N | 사업자등록번호(승인 시점 정본). |
| company_name | varchar(255) | N | 회사명. |
| department_name | varchar(128) | Y | 부서명. 조직마다 다르므로 자유 입력. |
| position | varchar(64) | Y | 직급. |
| name | varchar(128) | N | 사용자 실명. |
| email | varchar(256) | Y | 이메일. |
| contact | varchar(64) | Y | 연락처. |
| data_contract_revision_id | int, FK→dc_contract_revisions.id | Y | 가입·초대에 묶인 데이터컨트랙트 개정. **하위 초대** 시 첨부 버전의 1순위. 승인 시 신청/초대에서 복사 권장. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

---

## 테이블 간 관계 (요약)

```
users (공통)
  ├─ 0..1 opr_profiles   (user_type = opr 일 때)
  └─ 0..1 sup_profiles    (user_type = sup 일 때)

sup_signup_requests
  ├─ invitation_id → (invitation 앱)
  └─ reviewed_by_user_id → users (검토자)

sup_profiles
  └─ sup_signup_request_id → sup_signup_requests (선택)
```

- 한 `users` 행은 **`opr_profiles` 와 `sup_profiles` 를 동시에 가질 수 없다**는 비즈니스 규칙을 앱에서 강제하는 것이 일반적이다 (`user_type` 과 일치).

---

## 열거형 정의 위치

| 열거형 | 모듈 | 쓰는 컬럼 |
|--------|------|-----------|
| IamUserType | `v1/models/enums/iam_user_type.py` | `users.user_type` |
| IamOprDepartment | `v1/models/enums/iam_opr_department.py` | `opr_profiles.department` |
| IamSignupRequestStatus | `v1/models/enums/iam_signup_request_status.py` | `sup_signup_requests.status` |

진입 예: `from aifixr.apps.iam.v1.models.enums import IamUserType, …`
