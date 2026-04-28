# Supply chain 데이터 시드 (`data/`)

프로젝트/공급망 UI·API 검증용 **더미 데이터**를 팀이 값만 채워 넣을 수 있도록,  
**테이블·컬럼 정의**를 이 폴더에 둡니다.

- Alembic 마이그레이션과 **별도**입니다. (`alembic upgrade head` 후 수동 적용)  
  - 세부제품 `code`: **`s5t6u7v8w9x0`** — 비NULL `code` **전역 유일** (`uq_opr_product_variants_code`). 동일 제품코드(`opr_products.code`)는 `var` 번호가 프로젝트를 넘어 이어짐 (시드: 임시표 `_seed_variant_varseq`).
- 실제 INSERT SQL은 값이 정해지면 `seed_project_supply_chain.sql` 등으로 추가하면 됩니다.

---

## 포함 파일

| 파일 | 설명 |
|------|------|
| `tables_columns.md` | 테이블별 컬럼 정의·FK·`status` 허용값·채우기 순서 |
| `seed_project_supply_chain.sql` | 고객사~제품·세부제품·BOM·SRM 협력사 후보 더미 (`cust_branch_id` 반영) |
| `run_seed_project_supply_chain.py` | `kj`에서 `python aifixr/apps/supply_chain/data/run_seed_project_supply_chain.py` — `psql`로 위 SQL 실행 (`kj/.env`의 `DATABASE_URL`) |

---

## FK 의존 순서 (값 채울 때)

1. `opr_organizations` (법인 마스터, `code` UNIQUE)
2. `opr_customers` → `organization_id`
3. `opr_cust_branches` → `customer_id`
4. `opr_projects` → `cust_branch_id`
5. `opr_products` → `project_id`
6. `opr_product_variants` → `product_id`
7. `opr_boms` → `product_variant_id` (변형당 1행)
8. `opr_suppliers` → `organization_id`, `product_id`
9. `opr_supply_chain_nodes` → `product_variant_id`, `supplier_id`, 선택 `supply_chain_node_id`(상위), `invitation_id`

---

## 실행 전제

- PostgreSQL에 supply_chain 관련 테이블이 존재 (`opr_cust_branches` 명 등 최신 마이그레이션 반영).
- `psql` 또는 GUI에서 SQL 실행. Windows에서 `psql` PATH가 없으면 동일 폴더의 `run_seed_project_supply_chain.py` 사용(여전히 로컬에 `psql.exe` 필요).

---

## `seed_project_supply_chain.sql` 값 구성 요약

실제 SQL은 아래 패턴으로 더미를 넣습니다.

| 구분 | 입력 패턴 |
|------|-----------|
| 고객사/법인 | 고객사 3개. `opr_organizations`(cust1~3) + `opr_customers`(organization_id 연결) |
| 세부지사 | 고객사당 2개, 총 6개 |
| 프로젝트 | 지사당 1개, 총 6개 (`opr_projects.cust_branch_id` UNIQUE) |
| 제품 | 프로젝트당 2개. **의도적 코드 중복**: `prodA`는 프로젝트 **1·2**, `prodB`는 프로젝트 **1·3** — 나머지는 `prodC`~`prodJ`로 프로젝트별 유일. 구분은 항상 `opr_products.id` / `project_id` |
| 세부제품 | 제품당 2개 (`opr_product_variants`) |
| 세부제품 코드·이름 | `{product_code}_var{N}` — **N은 제품코드(`opr_products.code`)별로 전역 연속** (P1 `prodA`가 var1,2면 P2 `prodA`는 var3부터). DB: `uq_opr_product_variants_code`. 앱: `next_var_suffix_for_product_code` / `next_var_suffix_for_product` |
| BOM | 세부제품당 1개 (`opr_boms` 1:1), 코드: `{variant_code}_bom{n}` (n은 해당 제품 내 세부제품 슬롯 1·2) |
| 협력사 후보 | 제품당 **2건**; **제품 코드 `prodA`만 3건** (`opr_suppliers`) |
| 협력사 코드/이름 | 전역 연번 **`sup1`~`sup21`**, **`협력사1`~`협력사21`** (제품코드는 code/name에 넣지 않음) |
| 협력사 법인 | 제품·슬롯마다 **별도** `opr_organizations`(id 4~24) — 법인 공유 없음. 제품 연결은 **`opr_suppliers.product_id`** 만 사용 |

### 참고

- 스크립트 시작 시 **TRUNCATE … CASCADE** 로 위 FK 순서에 해당하는 공급망 마스터 테이블을 비운 뒤 전부 다시 넣습니다. (다른 테이블이 참조 중이면 CASCADE 로 같이 비워질 수 있음)
- `opr_supply_chain_nodes`는 **시드에서 생성하지 않습니다.** TRUNCATE 후 비어 있으며, 「1차 협력사 추가」·초대·가입 승인·협력사 직하위 등록 등 런타임 플로우로만 채워집니다.

---

## 관련 문서

- 모델 상세: `v1/models/bases/README.md`
- API 흐름: `PROJECT_SUPPLY_CHAIN_API.md`
