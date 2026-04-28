# 프로젝트/공급망 더미 데이터 — 테이블·컬럼 정의

아래 표의 **「채울 값」** 열에 팀이 순서대로 기입하면 됩니다.  
`id`는 시드에서 고정 숫자를 쓰거나, `SERIAL`에 맡기고 FK만 맞추면 됩니다.

공통: `created_at`, `updated_at` 은 ORM `TimestampMixin` — 수동 INSERT 시 `NOW()` 또는 컬럼 생략(DB 기본) 정책에 맞게 처리.

---

## 1. `opr_organizations` (법인/조직 마스터)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | 자동 증가 또는 시드 고정 | |
| `code` | varchar(64), **UNIQUE** | N | 전역 고유 조직 코드 | |
| `name` | varchar(255) | N | 조직명 | |
| `created_at` | timestamptz | N | 생성 | |
| `updated_at` | timestamptz | N | 수정 | |

---

## 2. `opr_customers` (고객사)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | 자동 증가 또는 시드 고정 | |
| `organization_id` | int, FK → `opr_organizations.id` | N | 법인 마스터 | |
| `name` | varchar(255) | N | 고객사명 (예: Audi) | |
| `code` | varchar(64) | Y | 고객사 코드 | |
| `created_at` | timestamptz | N | 생성 | |
| `updated_at` | timestamptz | N | 수정 | |

---

## 3. `opr_cust_branches` (고객사 세부 지사)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `customer_id` | int, FK → `opr_customers.id` | N | 소속 고객사 | |
| `name` | varchar(255) | N | 지사명 (예: Audi Germany) | |
| `code` | varchar(64) | Y | 지사 코드 | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 4. `opr_projects` (프로젝트)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `cust_branch_id` | int, FK → `opr_cust_branches.id`, **UNIQUE** | N | 지사당 프로젝트 1개 | |
| `name` | varchar(255) | N | 프로젝트명 | |
| `code` | varchar(64) | N | 프로젝트 코드 | |
| `start_date` | date | N | 시작일 | |
| `end_date` | date | N | 종료일 | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 5. `opr_products` (제품)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `project_id` | int, FK → `opr_projects.id` | N | 소속 프로젝트 | |
| `name` | varchar(255) | N | 제품명 | |
| `code` | varchar(64) | N | 제품 코드 (예: AUDI_PROD_A) | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 6. `opr_product_variants` (세부제품 / BOM 단위)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `product_id` | int, FK → `opr_products.id` | N | 소속 제품 | |
| `name` | varchar(255) | N | 세부제품명 | |
| `code` | varchar(64) | Y | 품목/세부 코드. 비NULL이면 **전역 유일**; 동일 제품코드는 `var` 접미를 프로젝트 넘어 연속 (`uq_opr_product_variants_code`) | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 7. `opr_boms` (BOM — 세부제품 1:1)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `product_variant_id` | int, FK → `opr_product_variants.id`, **UNIQUE** | N | 세부제품당 BOM 1개 | |
| `code` | varchar(64) | Y | BOM 코드 (UI 태그용) | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 8. `opr_suppliers` (제품별 1차 협력사 후보, SRM)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `organization_id` | int, FK → `opr_organizations.id` | N | 법인 마스터 | |
| `product_id` | int, FK → `opr_products.id` | N | **어떤 제품의** 협력사인지 | |
| `name` | varchar(255) | N | 협력사명 | |
| `code` | varchar(64) | Y | 협력사 코드 | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

---

## 9. `opr_supply_chain_nodes` (공급망 노드 트리)

| 컬럼 | 타입 | NULL | 설명 | 채울 값 |
|------|------|------|------|---------|
| `id` | int, PK | N | | |
| `product_variant_id` | int, FK → `opr_product_variants.id` | N | 트리가 붙는 세부제품 | |
| `supplier_id` | int, FK → `opr_suppliers.id` | N | 이 노드의 협력사 | |
| `supply_chain_node_id` | int, FK → `opr_supply_chain_nodes.id` | Y | **1차는 NULL**; 하위는 직상위 노드 id | |
| `tier` | int | N | 1=1차, 2=2차, … | |
| `status` | varchar(32) | N | 아래 허용값 참고 | |
| `approved_at` | timestamptz | Y | `approved` 일 때 등 | |
| `invitation_id` | int, FK → `inv_invitations.id` | Y | 초대·승인으로 생긴 경우 | |
| `node_code` | varchar(128) | Y | 트리 표시용 (앱에서 부여 규칙 있음) | |
| `created_at` | timestamptz | N | | |
| `updated_at` | timestamptz | N | | |

### `status` 허용값 (`SupplyChainNodeStatus`)

| 값 | 의미 (요약) |
|----|-------------|
| `added` | 공급망에만 등록 (미가입/레드 플래그 계열) |
| `invited` | 초대 발송됨 |
| `signed_up` | 회원가입 완료, 승인 대기 |
| `approved` | 승인 완료 |

---

## 참고 (이 폴더 밖, 필요 시)

- 초대·가입·승인 플로우: `inv_invitations`, `sup_signup_requests`, `users`, `sup_profiles` — IAM/invitation 앱 `data/` 또는 별도 시드.
- `node_code` 를 앱 규칙과 맞추려면 `SupplyChainNodeCodeService` 및 승인/1차추가 API 경로 참고.
