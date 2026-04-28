# PCF bases — 스키마 설명

**역할**: 제품 단위 **PCF(Product Carbon Footprint) 산정 결과**, **하위→상위 데이터·PCF 공유(전송) 상태**, **집계 기여 분해**, **산정 배치 실행 로그**를 담는다. 활동·원단위 입력 본문은 **data_mgmt** 앱, 공급망 트리는 **supply_chain**(`opr_supply_chain_nodes` 등)을 참조한다.

---

## 네이밍

| 구분 | 테이블 접두사 | 예시 |
|------|----------------|------|
| PCF 도메인 | `pcf_` | `pcf_product_results`, `pcf_upstream_shares` |

**파이썬 모듈 ↔ 테이블**: `pcf_upstream_share.py`→`pcf_upstream_shares`, `pcf_calculation_run.py`→`pcf_calculation_runs`, `pcf_product_result.py`→`pcf_product_results`, `pcf_result_contribution.py`→`pcf_result_contributions`. 클래스명은 `PcfUpstreamShare`, `PcfCalculationRun` 등 유지.

**공통 컬럼**: 모든 테이블에 `created_at`, `updated_at` (TimestampMixin, timestamptz).

**열거형**: 앱에서는 `StrEnum`으로 다루고, DB에는 보통 `varchar(n)`에 허용 문자열만 넣는다. (PostgreSQL 네이티브 `ENUM` 미사용 전제.)

**타 도메인 열거형**: `pcf_product_results.owner_type`은 **DataOwnerType**(`data_mgmt`), `tier`는 정수로 **PartnerTier**(`supply_chain`) 값과 맞춘다.

---

## 전체 흐름 (체인 롤업)

1. **활동 데이터 입력** 본문은 **data_mgmt** (`sup_*` 등). **제출·승인**은 **`sup_data_submissions`** — 승인 전에는 상위가 하위 데이터를 쓰지 않는다는 정책과 맞출 수 있다.
2. **하위 → 상위 공개**: 하위 노드가 해당 연·월에 대해 PCF·데이터를 넘기면 **`pcf_upstream_shares`** 가 `shared`가 된다. `sup_data_submission_id`로 제출 건과 연계 가능. **`not_shared`** 이면 상위 노드는 그 하위 분을 **집계·열람하지 않음** ( `PcfRunStatus.blocked` 등).
3. **말단(리프) 노드**: **자사(data_mgmt) 입력만**으로 PCF 산정 → **`pcf_product_results`** 1행 + **`pcf_result_contributions`** 는 `own` 위주.
4. **중간·상위 노드**: **자사 입력 + 직접 하위 노드 중 `shared` 인 것들의 PCF**를 합산 → 새 **`pcf_product_results`** + contributions(`own` + `upstream_share`, `ref_pcf_product_result_id`로 하위 스냅샷 참조).
5. **원청**: 동일 제품·연월에 대해 `owner_type=opr`, `tier=0`, `supply_chain_node_id=NULL` 인 결과 행으로 **전체 관점 집계**를 둘 수 있음(앱 설계에 따름).
6. 산정 엔진이 돌 때마다 **`pcf_calculation_runs`** 1행(`run_kind`, `subject_supply_chain_node_id` 등) + 생성된 **`pcf_product_results`** 를 `pcf_calculation_run_id`로 묶는다.

---

## `pcf_product_results` 주체 구분 (한 테이블)

원청·협력사를 **테이블로 나누지 않고** 한 테이블에서 컬럼으로 구분한다.

| 구분 | owner_type | supplier_id | tier |
|------|------------|-------------|------|
| 원청 | `opr` (DataOwnerType) | NULL | `0` (PartnerTier.OPR) |
| 협력사 | `sup` | `opr_suppliers.id` | 1, 2, … |

동일 제품·협력사라도 공급망 트리상 노드가 다르면 **`supply_chain_node_id`**(`opr_supply_chain_nodes.id`)로 PCF 행을 구분한다.  
**원청 행**은 `owner_type=opr`, `supplier_id=NULL`, **`tier=0`**, `supply_chain_node_id=NULL` 로 둔다(모델 기본값은 협력사 가정이므로 **원청 행 생성 시 반드시 명시**).

---

## 1. `pcf_upstream_shares` (하위→상위 PCF·데이터 공유)

하위 **공급망 노드** 단위로, 해당 연·월 데이터를 직상위(또는 원청)에 공개했는지 관리한다. **`(child_supply_chain_node_id, reporting_year, reporting_month)`** 당 1행(Unique).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자. |
| child_supply_chain_node_id | int, FK→opr_supply_chain_nodes.id | N | **전송 주체(하위)** 공급망 노드. |
| parent_supply_chain_node_id | int, FK→opr_supply_chain_nodes.id | Y | 수신 **직상위** 노드. **NULL이면 수신자는 원청(OPR)** 으로 간주. |
| project_id | int, FK→opr_projects.id | N | 조회·스코프용. |
| product_id | int, FK→opr_products.id | N | 조회·스코프용. |
| product_variant_id | int, FK→opr_product_variants.id | N | 노드가 속한 세부제품(조회 편의). |
| reporting_year | int | N | 데이터 해당 연도. |
| reporting_month | int | N | 데이터 해당 월(1~12). |
| status | varchar(32) | N | **PcfShareStatus**. 기본 `not_shared`. |
| shared_at | timestamptz | Y | 공유(전송) 확정 시각. |
| sup_data_submission_id | int, FK→sup_data_submissions.id | Y | data_mgmt 제출 건과 연계 시(선택). |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**PcfShareStatus (의미)**

| 값 | 설명 |
|----|------|
| `not_shared` | 아직 상위에 공개하지 않음. |
| `shared` | 공개·전송 완료. 상위 집계·열람 가능(앱 정책). |
| `revoked` | 공유 철회. |

---

## 2. `pcf_calculation_runs` (산정 배치 실행)

**프로젝트·제품·연·월** 단위로 산정 엔진이 **한 번 돌았을 때**의 로그. `run_kind`·`subject_supply_chain_node_id`로 **말단/중간 노드 롤업**과 **일괄 재계산**을 구분한다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 실행 단위 식별자. |
| project_id | int, FK→opr_projects.id | N | |
| product_id | int, FK→opr_products.id | N | |
| reporting_year | int | N | |
| reporting_month | int | N | |
| run_kind | varchar(32) | N | **PcfCalcRunKind**: `node_rollup`(기본) / `batch`. |
| subject_supply_chain_node_id | int, FK→opr_supply_chain_nodes.id | Y | **`node_rollup`**: 이번 실행이 산출하는 **주체 협력사 노드**. 원청-only·`batch` 는 NULL 가능. |
| status | varchar(32) | N | **PcfCalcRunStatus**. |
| triggered_by_user_id | int | Y | 실행 요청자 IAM `users.id` 등. |
| started_at | timestamptz | Y | 실행 시작 시각. |
| finished_at | timestamptz | Y | 실행 종료 시각. |
| error_message | text | Y | 실패 시 메시지. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**PcfCalcRunKind (의미)**

| 값 | 설명 |
|----|------|
| `node_rollup` | 특정 노드 1개: 자사 데이터 + **공유된** 직접 하위의 PCF 반영. |
| `batch` | 동일 스코프에서 여러 노드 또는 원청까지 한 번에 재산정. |

**PcfCalcRunStatus (의미)**

| 값 | 설명 |
|----|------|
| `pending` | 실행 중 또는 대기. |
| `success` | 정상 완료. |
| `failed` | 오류 종료. |

---

## 3. `pcf_product_results` (제품·주체·연월 PCF 결과)

제품(`product_id`)·보고 연월·**주체(원청/협력사+티어)** 당 산정 스냅샷. 재산정 시 **`result_version`** 을 올리거나, **`superseded_by_id`** 로 대체 행을 가리킨다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 결과 행 식별자. |
| project_id | int, FK→opr_projects.id | N | |
| product_id | int, FK→opr_products.id | N | |
| reporting_year | int | N | |
| reporting_month | int | N | |
| owner_type | varchar(8) | N | **DataOwnerType**: `opr` / `sup`. |
| supplier_id | int, FK→opr_suppliers.id | Y | 협력사 주체일 때. 원청이면 NULL. |
| tier | int | N | **PartnerTier** 정수(0=원청, 1=1차…). |
| supply_chain_node_id | int, FK→opr_supply_chain_nodes.id | Y | 노드별 PCF 구분 시. |
| total_co2e_kg | numeric(24,8) | Y | 기능단위당 총 CO2e(kg). |
| functional_unit | varchar(128) | Y | 기능단위 설명(예: 1kg, 1개). |
| methodology_code | varchar(64) | Y | 산정 규칙·버전 식별자. |
| run_status | varchar(32) | N | **PcfRunStatus**. |
| result_version | int | N | 동일 스코프 재산정 시 증가. 기본 1. |
| superseded_by_id | int, FK→pcf_product_results.id | Y | 이 결과를 대체한 행 ID. |
| pcf_calculation_run_id | int, FK→pcf_calculation_runs.id | Y | 배치 실행에 묶을 때. |
| note | text | Y | 비고. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**PcfRunStatus (의미)**

| 값 | 설명 |
|----|------|
| `draft` | 작성 중. |
| `blocked` | 필수 하위 미전송 등으로 집계 불가. |
| `ready` | 산정 완료(미확정). |
| `finalized` | 확정. |
| `superseded` | 다른 결과 행으로 대체됨. |

---

## 4. `pcf_result_contributions` (PCF 결과 기여 분해)

한 **`pcf_product_results`** 행을 **자사 직접분**과 **하위 공유분**으로 나눈 내역. 감사·화면 분해용.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | |
| pcf_product_result_id | int, FK→pcf_product_results.id | N | 상위(집계) 결과 행. |
| source_type | varchar(32) | N | **PcfContributionSource**. |
| co2e_kg | numeric(24,8) | Y | 해당 기여분 CO2e(kg). 합계는 `total_co2e_kg`와 일치하도록 앱에서 관리. |
| sort_order | int | N | 표시 순서. 기본 0. |
| label | varchar(256) | Y | 화면용(예: 자사 공정, 하위 A사). |
| pcf_upstream_share_id | int, FK→pcf_upstream_shares.id | Y | `upstream_share` 일 때 연계 공유 행. |
| ref_pcf_product_result_id | int, FK→pcf_product_results.id | Y | 반영한 **하위 측** PCF 결과 스냅샷. |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**PcfContributionSource (의미)**

| 값 | 설명 |
|----|------|
| `own` | 해당 주체의 자사 활동·직접 산정분. |
| `upstream_share` | 하위가 공유한 PCF·데이터 반영분. |

---

## 테이블 간 관계 (요약)

```
pcf_calculation_runs
  └─ 1..* pcf_product_results (pcf_calculation_run_id, 선택)

pcf_upstream_shares (하위 노드·연월당 1행)
  └─ 0..* pcf_result_contributions (upstream_share 연계)

pcf_product_results
  ├─ 1..* pcf_result_contributions (집계 분해)
  ├─ ref_pcf_product_result_id → pcf_product_results (하위 스냅샷 참조)
  └─ superseded_by_id → pcf_product_results (대체 체인)
```

- 마이그레이션 시 **supply_chain**(`opr_projects`, `opr_products`, `opr_suppliers`, `opr_product_variants`, `opr_supply_chain_nodes`)·**data_mgmt**(`sup_data_submissions`) 테이블이 먼저 있어야 FK가 성립한다.

---

## 열거형 정의 위치

| 열거형 | 모듈 | 쓰는 컬럼 |
|--------|------|-----------|
| PcfShareStatus | `v1/models/enums/pcf_share_status.py` | `pcf_upstream_shares.status` |
| PcfCalcRunKind | `v1/models/enums/pcf_calc_run_kind.py` | `pcf_calculation_runs.run_kind` |
| PcfCalcRunStatus | `v1/models/enums/pcf_calc_run_status.py` | `pcf_calculation_runs.status` |
| PcfRunStatus | `v1/models/enums/pcf_run_status.py` | `pcf_product_results.run_status` |
| PcfContributionSource | `v1/models/enums/pcf_contribution_source.py` | `pcf_result_contributions.source_type` |
| DataOwnerType | `data_mgmt/v1/models/enums/data_owner_type.py` | `pcf_product_results.owner_type` |
| PartnerTier | `supply_chain/v1/models/enums/partner_tier.py` | `pcf_product_results.tier` (정수) |

진입 예: `from aifixr.apps.pcf.v1.models.enums import PcfShareStatus, …`
