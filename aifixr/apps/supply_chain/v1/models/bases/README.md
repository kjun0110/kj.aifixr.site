# 공급망 관리 테이블 (bases) — 컬럼 및 설명

모든 테이블에 공통: `created_at`, `updated_at` (TimestampMixin).

**네이밍**: 원청(OPR) 마스터는 접두사 **`opr_`**.  
협력사가 직하위 등록 시 입력하는 계약만 **`sup_supply_contracts`** (`sup_`)로 구분한다.  
**파이썬 모듈**: `opr_customer.py` → `Customer` / `opr_customers`, `opr_project_product.py` → `ProjectProduct` / `opr_project_products`, `opr_supply_chain_node.py` → `SupplyChainNode` / `opr_supply_chain_nodes` 등 (클래스명은 도메인 용어 유지).

## 원천 가정

- **opr_organizations, opr_customers, opr_cust_branches, opr_projects, opr_boms**  
  → 다른 원천 시스템에서 인터페이스로 적재된다고 가정(법인 마스터는 고객·협력사 행과 함께 동기화).
- **opr_products**  
  → **전역 제품 카탈로그** (`code` 전역 유일). **`project_id` 없음.** 프로젝트에 제품을 붙이는 것은 **opr_project_products** (N:N).
- **opr_product_variants**  
  → 카탈로그 제품(`opr_products`) 하위 변형(세부제품). 프로젝트에서 **어떤 변형을 쓸지**는 **opr_project_product_variant_scope**로 제한할 수 있음. 해당 프로젝트·제품 조합에 스코프 행이 **하나도 없으면** 레거시 동작으로 그 제품의 변형 **전부** 노출.
- **opr_suppliers**  
  → **원천**에서 제품별 1차 협력사로 인터페이스된다고 가정. 추가로 **협력사 직하위 등록·가입 승인** 시에도 동일 테이블에 `opr_organizations` + `product_id` 기준으로 행이 생기거나 재사용될 수 있음.
- **opr_supply_chain_nodes**  
  → 우리 시스템에서 관리. **`project_id`** 로 동일 세부제품이라도 **프로젝트별 트리**가 분리됨. 원청이 1차를 추가하거나 협력사가 직하위를 등록하면 **status=added** 등으로 노드 생성; **tier**는 승인 전(added 등) **NULL**일 수 있고, 승인 후 1·2·… 차 확정. 다이어그램·PCF “전체 협력사” 규칙은 기존과 동일(**approved**만 포함 등) — 라우터/서비스 주석 참고.

---

## 1. opr_organizations (법인/조직 마스터)

고객사·협력사 행이 참조하는 **조직의 단일 진실 원천**. 동일 법인이 고객이면서 협력사인 경우 등에 같은 `opr_organizations.id`를 공유할 수 있다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| code | varchar(64) | N | 시스템 전역 고유 조직 코드 (UNIQUE) |
| name | varchar(255) | N | 조직명(정식 표기) |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 2. opr_customers (고객사)

프로젝트/공급망 선택 시 최상위 단위 (예: Audi). 고객사 1개당 지사 여러 개(1:N).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| organization_id | int, FK → opr_organizations.id | N | 법인 마스터 |
| name | varchar(255) | N | 고객사명 |
| code | varchar(64) | Y | 고객사 코드 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 3. opr_cust_branches (고객사 세부 지사)

고객사 소속 지사 (예: Audi Germany). 지사 1개당 프로젝트 1개(1:1).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| customer_id | int, FK → opr_customers.id | N | 소속 고객사 ID |
| name | varchar(255) | N | 지사명 |
| code | varchar(64) | Y | 지사 코드 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 4. opr_projects (프로젝트)

지사별 프로젝트 1개, 기간·코드 포함 (예: 2026 Battery Program). 포함 제품은 **opr_project_products**로 연결.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| cust_branch_id | int, FK → opr_cust_branches.id (UNIQUE) | N | 소속 고객사 세부 지사 ID (지사당 프로젝트 1개) |
| name | varchar(255) | N | 프로젝트명 |
| code | varchar(64) | N | 프로젝트 코드 (예: PRJ_2026_BATT), 인덱스 |
| start_date | date | N | 프로젝트 시작일 |
| end_date | date | N | 프로젝트 종료일 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 5. opr_products (제품 마스터 / 전역 카탈로그)

**프로젝트에 직접 FK하지 않음.** `code`는 **전역 유일** (`uq_opr_products_code`). 프로젝트에 포함시키는 것은 **§6 opr_project_products**.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| name | varchar(255) | N | 제품명 |
| code | varchar(64) | N | 제품 코드 (전역 유일) |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 6. opr_project_products (프로젝트–제품 매핑)

카탈로그 제품(`opr_products`)을 프로젝트에 포함시키는 **N:N** 연결. `(project_id, product_id)` 유일.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int, FK → opr_projects.id | N | 프로젝트 ID |
| product_id | int, FK → opr_products.id | N | 카탈로그 제품 ID |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 7. opr_product_variants (세부제품 / 제품 변형)

카탈로그 제품 하위 단위, BOM/공급망 관리 단위. 변형 1개당 BOM 1개(1:1).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| product_id | int, FK → opr_products.id | N | 소속 제품 ID |
| name | varchar(255) | N | 세부제품명(변형명) |
| code | varchar(64) | Y | 세부제품 코드. 비NULL이면 **전역 유일** (`uq_opr_product_variants_code`). 동일 `opr_products.code`는 `var` 번호를 프로젝트 넘어 연속 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 8. opr_project_product_variant_scope (프로젝트별 노출 세부제품)

프로젝트가 사용하는 **특정 제품 변형**을 명시. `(project_id, product_variant_id)` 유일.  
**같은 프로젝트·같은 product_id(제품)에 스코프 행이 하나도 없으면** 레거시 동작: 그 제품의 변형 **전부** 노출.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int, FK → opr_projects.id | N | 프로젝트 ID |
| product_variant_id | int, FK → opr_product_variants.id | N | 제품 변형 ID |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 9. opr_boms (BOM)

세부제품 1개당 BOM 1개(1:1). 제품 1개당 세부제품이 여러 개이므로 제품 기준으로는 BOM 여러 개(1:N).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| product_variant_id | int, FK → opr_product_variants.id (UNIQUE) | N | 세부제품 ID (세부제품당 BOM 1개) |
| code | varchar(64) | Y | BOM 코드 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 10. opr_suppliers (협력사/공급사)

**원천**에서 제품별 1차 협력사로 인터페이스된다고 가정. **어떤 제품의 협력사인지** `product_id`(카탈로그 제품)로 구분.  
직하위 등록·가입 승인 등으로 생성되는 행도 동일 테이블에 쌓이거나 기존 `organization_id`+`product_id` 조합과 맞물릴 수 있음.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| organization_id | int, FK → opr_organizations.id | N | 법인 마스터 |
| product_id | int, FK → opr_products.id | N | 소속 제품 ID (카탈로그) |
| name | varchar(255) | N | 협력사명 |
| code | varchar(64) | Y | 협력사 코드 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 11. opr_supply_chain_nodes (공급망 노드)

세부제품별·**프로젝트별** 공급망 구조(트리): 1차 협력사 → 2차 협력사 → …  
동일 `product_variant_id`라도 **`project_id`가 다르면 별도 트리.**

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int, FK → opr_projects.id | N | 공급망 트리가 속한 프로젝트 |
| product_variant_id | int, FK → opr_product_variants.id | N | 대상 세부제품 ID |
| supplier_id | int, FK → opr_suppliers.id | N | 협력사 ID |
| supply_chain_node_id | int, FK → opr_supply_chain_nodes.id | Y | 상위 공급망 노드 ID (1차는 null) |
| tier | int | Y | 차수. **승인 후** 1=1차, 2=2차, … / **added 등 승인 전**에는 NULL 가능 |
| status | varchar(32) | N | `SupplyChainNodeStatus` (기본 added) |
| approved_at | timestamptz | Y | 직상위 차사 승인 시각 |
| invitation_id | int, FK → inv_invitations.id | Y | 가입 승인으로 노드가 만들어질 때 사용한 초대 |
| node_code | varchar(128) | Y | 세부제품 트리 내 표시용 코드. `(product_variant_id, node_code)` 유일(값이 있는 행만) |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

**node_code 부여**: `SupplyChainNodeCodeService` — 제품·세부제품·BOM은 FK로 복원하고, 코드는 트리 위치·형제 순서만 담는다. **초대 테이블에는 넣지 않는다.**

**체인이 초대로 만들어지는 방식**: **inv_invitations**에 `parent_supply_chain_node_id` 저장. 가입 승인 시 **supply_chain_node_id = 해당 parent** 로 두면 트리가 고정된다. 상세는 **invitation** 앱 `bases/README.md` 참고.

### status 값

코드 상수: `SupplyChainNodeStatus`, `PartnerTier`.

| 값 | 설명 | 다이어그램 | PCF 전체 협력사 목록 |
|----|------|------------|----------------------|
| added | 공급망에만 추가(직하위 등록 등) | 레드 플래그 | 제외 |
| invited | 초대 발송됨 | 레드 플래그 | 제외 |
| signed_up | 회원가입 완료, 승인 대기 | 레드 플래그 | 제외 |
| approved | 직상위 차사 승인 | 표시 | **포함** |

**상위 체인 연결**: `supply_chain_node_id`(parent)를 따라 올라가면 상위 경로. 각 노드 → (product_variant→product→**project_id**, **supplier_id**) → **sup_profiles** → **user_id** 로 상위 차사 사용자를 구한다. 원청은 노드에 없으므로 별도 정책. 자세한 단계는 **notification** 앱 `bases/README.md` 참고.

---

## 12. opr_supply_contracts (원청–1차 협력사 공급 계약)

원청(OPR) 관점에서 **프로젝트·세부제품·1차 협력사** 단위 납품 품목·계약기간·월 계획 수량.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int, FK → opr_projects.id | N | 프로젝트 ID |
| product_variant_id | int, FK → opr_product_variants.id | N | 세부제품 ID |
| tier1_supplier_id | int, FK → opr_suppliers.id | N | 1차 협력사 ID |
| supplied_item_name | text | N | 납품 품목명 |
| supplied_item_code | varchar(128) | Y | 품목 코드 |
| contract_start | date | N | 계약 시작일 |
| contract_end | date | N | 계약 종료일 |
| monthly_planned_qty | numeric(24,6) | N | 월 동일 계획 수량 |
| unit | varchar(32) | Y | 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

인덱스: `(project_id, product_variant_id)` 등 — 모델 `__table_args__` 참고.

---

## 13. sup_supply_contracts (협력사 직하위 등록 시 공급 계약)

협력사가 **직하위 협력사 등록(added 노드)** 할 때 함께 입력하는 납품·계약 정보. **`opr_supply_chain_nodes.id` 1건당 1행** (`supply_chain_node_id` UNIQUE).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| supply_chain_node_id | int, FK → opr_supply_chain_nodes.id (UNIQUE) | N | 직하위 added 노드 ID |
| supplied_item_name | text | N | 납품 품목명 |
| supplied_item_code | varchar(128) | Y | 품목 코드 |
| contract_start | date | N | 계약 시작일 |
| contract_end | date | N | 계약 종료일 |
| monthly_planned_qty | numeric(24,6) | N | 월 동일 계획 수량 |
| unit | varchar(32) | Y | 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 관계 요약

- **opr_organizations** 1 → N **opr_customers**, **opr_organizations** 1 → N **opr_suppliers**
- **opr_customers** 1 → N **opr_cust_branches**
- **opr_cust_branches** 1 → 1 **opr_projects**
- **opr_projects** 1 → N **opr_project_products** N → 1 **opr_products**
- **opr_projects** 1 → N **opr_project_product_variant_scope** N → 1 **opr_product_variants**
- **opr_products** 1 → N **opr_product_variants**, **opr_products** 1 → N **opr_suppliers**
- **opr_product_variants** 1 → 1 **opr_boms**, 1 → N **opr_supply_chain_nodes**
- **opr_suppliers** ↔ **opr_supply_chain_nodes** (동일 협력사가 여러 노드에 참여)
- **opr_projects** 1 → N **opr_supply_contracts** (원청–1차 계약)
- **opr_supply_chain_nodes** 1 → 0..1 **sup_supply_contracts** (직하위 등록 시 계약)
