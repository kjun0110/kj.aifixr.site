# 데이터 관리 테이블 (bases) — 컬럼 및 설명

모든 테이블에 공통: `created_at`, `updated_at` (TimestampMixin).  
월 단위 컬럼(`reporting_year`, `reporting_month`)은 제출/상태 테이블, `*_monthly_data_state` 계열, 자재·광물·에너지·생산 등 **월별 입력** 테이블에서 사용한다. **`opr_contacts`** 는 원천 법인 마스터와 **프로젝트·세부제품별 입력 담당(`opr_profiles`)** 을 한 테이블에 둔다.

**투입 에너지·수자원**: 컬럼 `input_energy_type` 에 **`InputEnergyType`** 값 저장. 유형별 표준 단위는 **`standard_unit_for_input_energy()`** → 수자원·연료류 **kg**, 스팀(열병합) **MJ**, 전기 **kWh**. UI에서 유형 선택 시 `energy_unit` 자동 채움 권장.

**수송**: **`TransportType`**(육상/항공/해상) + **`TransportMeans`**(BCT·기차·항공·내항선 등). 수단은 타입별 하위만 허용(`transport_means_for_type`). 활동량 표준 단위 **`ton.km`** (`TRANSPORT_STANDARD_UNIT`). 자세한 매핑은 `v1/models/enums/README.md`.

### 열거형 컬럼 일람 (같은 패턴으로 통일)

DB 타입은 그대로 두고, **저장 값은 아래 enum 과 일치**시키는 것을 원칙으로 한다.

| 컬럼 | Enum / 참조 | 패키지 |
|------|----------------|--------|
| `owner_type` | **DataOwnerType** (`opr` \| `sup`) | data_mgmt.enums |
| `tier` | **PartnerTier** (0=원청, 1=1차…) | supply_chain.enums |
| `input_energy_type` | **InputEnergyType** | data_mgmt.enums |
| `energy_unit` (공정·제품활동) | — | `standard_unit_for_input_energy()` 로 결정 |
| `transport_type` / `transport_means` | **TransportType** / **TransportMeans** | data_mgmt.enums |
| `sup_data_submissions.status`, 로그 `from_status`·`to_status` | **SupSubmissionStatus** | data_mgmt.enums |
| `sup_submission_status_logs.actor_type` | **SupSubmissionActorType** | data_mgmt.enums |

**enum 미적용(자유 텍스트·원천 코드·추후 마스터 가능)**  
`input_material_category`, `equipment_type`, `process_name`, 납품 `process_type`, 주소·사업자번호·수량 등 — 표준 코드가 정해지면 동일 방식으로 enum 추가.

## 원천·입력 가정

- **OPR(원청) 구매팀**: 기업/조직, 사업장, 자재, 담당자 → 원청 원천시스템에서 인터페이스로 적재.
- **OPR(원청) ESG 팀**: 주요 설비, 담당자 → 원천시스템 인터페이스. 자재/광물/에너지/생산은 분리 입력 테이블 사용.
- **SUP(협력사)**: 초대받은 프로젝트 내 제품 선택 후 입력. 회원가입 시 입력한 회사 정보는 해당 테이블에 자동 반영 가능.
- **입력 주체 구분**: **`DataOwnerType`** + **`PartnerTier`** 로 원청/차수 구분.
- **협력사 스코프 상태**: **sup_data_submissions** + **sup_submission_status_logs** 로 직상위 열람·승인·수정요청 등 관리. 제품 UX는 **저장 → PCF → 전송**이며 **「제출」을 전송과 별도로 두지 않음**; 직상위 열람 개시는 PCF **전송**과 맞춘다. DB 컬럼명 `submitted` 등은 레거시·구현 정렬 과제.

---

## 1. opr_company_orgs (원청 기업/조직)

원천시스템에서 인터페이스하는 **회사 전체 최신 마스터** (프로젝트·팀·부서 스코프 없음). 갱신 시점은 `updated_at`으로 관리.

**IAM 연동**: `public.opr_profiles.opr_company_org_id` 가 동일 테이블을 FK로 참조한다. 원청 사용자별로 회사명·사업자번호를 다시 넣지 않고, 법인 정본은 항상 `opr_company_orgs` 를 본다.

**사업장 연동**: `opr_workplaces` 역시 **`opr_company_org_id`** 로 이 법인(원청)에 연결된다. 법인 마스터의 `business_reg_no`는 보통 본점·대표 번호이고, 공장·지점이 별도 등록번호를 쓰면 사업장 행의 **`opr_workplaces.business_reg_no`** 에 둔다.

**`id` 자동 채번과 FK**: 자동 증가 PK라도 **같은 행을 `UPDATE`하면 `id`는 변하지 않으므로** 하위 테이블 FK는 유지된다. 깨지는 경우는 **수정을 `DELETE` + 새 `INSERT`로 처리**해 새 `id`가 생길 때다. 인터페이스는 **사업자번호 등 자연키(또는 원천 고유 코드)로 행을 찾아 `UPDATE`**, 신규만 `INSERT`하는 **UPSERT**로 구현한다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| company_name | varchar(255) | N | 회사명 |
| business_reg_no | varchar(64) | Y | 사업자 등록번호 |
| country | varchar(128) | Y | 국가 소재지 |
| address | varchar(512) | Y | 상세주소 |
| duns_number | varchar(64) | Y | DUNS Number |
| tax_id | varchar(64) | Y | 텍스 ID |
| website_url | varchar(512) | Y | 공식 홈페이지 주소 |
| rep_name | varchar(128) | Y | 대표자 명 |
| rep_email | varchar(256) | Y | 대표 이메일 |
| rep_contact | varchar(64) | Y | 대표 연락처 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 2. opr_workplaces (원청 사업장)

**원청(Opr) 데이터**다. 모든 행은 **`opr_company_org_id`**로 원청 법인 마스터(`opr_company_orgs`)에 연결되며, **`product_id`**로 같은 원청 내 제품(`opr_products`) 스코프도 가진다. 즉 법인·제품 모두 원청 도메인 FK로 묶인다.

원청 기업/조직 소속 사업장. **같은 법인·같은 종사업장번호라도 제품마다 행을 나눈다**(제품 단위 관리). 원천에서 인터페이스. 갱신 시점은 `updated_at`으로 관리.

**`business_reg_no`**: 사업장(종사업장) 단위 사업자등록번호. 지점·공장이 별도 등록번호를 쓰면 법인 마스터(`opr_company_orgs.business_reg_no`)와 값이 다를 수 있고, 본사와 동일하면 법인과 같은 번호를 둘 수 있다. 원천 UPSERT 시 **사업자번호 숫자 정규화**로 매칭하는 경우가 많다.

원천 UPSERT 시 자연키는 보통 **`(opr_company_org_id, product_id, workplace_no)`** 또는 **`(opr_company_org_id, product_id, business_reg_no 정규화)`** 등 원천 규칙에 맞춘다. DB에서 **기본키 `id`는 행을 수정해도 바뀌지 않는다**(UPDATE만 하고 PK는 유지). 매번 `DELETE` 후 새 `id`로 넣으면 하위 FK가 끊어지므로 그렇게 쓰지 않는다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| opr_company_org_id | int, FK → opr_company_orgs.id | N | 소속 **원청** 법인 마스터 행 |
| product_id | int, FK → opr_products.id | N | 소속 **원청** 제품(카탈로그). 사업장 스코프의 1차 구분 |
| business_reg_no | varchar(64) | Y | 사업장(종사업장) 단위 사업자등록번호 |
| workplace_no | varchar(64) | Y | 종사업장번호 |
| workplace_name | varchar(255) | N | 사업장 명 |
| country | varchar(128) | Y | 국가 소재지 |
| address | varchar(512) | Y | 상세주소 |
| rep_name | varchar(128) | Y | 대표자 명 |
| rep_email | varchar(256) | Y | 대표 이메일 |
| rep_contact | varchar(64) | Y | 대표자 연락처 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 3. opr_contacts (원청 담당자)

**행 종류**

1. **법인 마스터**(원천 인터페이스): `project_id`, `opr_profile_id` 가 모두 NULL. 법인(`opr_company_orgs`) 단위 담당자.
2. **프로젝트·세부제품 입력 담당**: 두 컬럼이 모두 NOT NULL. 화면에는 로그인한 ESG 등 **입력 계정**이 보이고, 저장 시 **`opr_profiles`** 를 연결. `product_variant_id` 가 NULL 이면 프로젝트 전체 지정. 동일 `(project_id, COALESCE(product_variant_id,-1), opr_profile_id)` 는 최대 1행.

연·월 컬럼 없음.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| opr_company_org_id | int, FK → opr_company_orgs.id | N | 원청 기업/조직 ID (지정 행에서도 스코프용으로 채움) |
| project_id | int, FK → opr_projects.id | Y | 프로젝트; NULL 이면 마스터 행 |
| product_variant_id | int, FK → opr_product_variants.id | Y | 세부제품; NULL 이면 프로젝트 단위 지정 |
| opr_profile_id | int, FK → opr_profiles.id | Y | 입력 담당 IAM 프로필; 마스터 행에서는 NULL |
| employee_id | varchar(64) | Y | 사번 |
| department_name | varchar(128) | Y | 부서명 |
| position | varchar(64) | Y | 직급(필요 시 직책까지 같은 필드에 표기 가능) |
| name | varchar(128) | N | 이름 |
| email | varchar(256) | Y | 이메일 |
| contact | varchar(64) | Y | 연락처 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 4. opr_equipments (원청 주요 설비)

원천시스템 인터페이스 설비 마스터. 사업장은 문자열이 아니라 **`opr_workplaces` FK**로 연결한다. 제품·법인·프로젝트 등 스코프는 **사업장 행**을 조인해 얻는다. **입력 연·월**로 월별 제출을 구분한다(동일 설비번호라도 월이 다르면 별도 행 가능).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| opr_workplace_id | int, FK → opr_workplaces.id | N | 사업장 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| equipment_type | varchar(128) | Y | 설비유형 (enum 미정·자유/원천코드) |
| process_name | varchar(255) | Y | 공정명 |
| equipment_no | varchar(128) | N | 주요 설비 번호 |
| equipment_name | varchar(255) | N | 설비명 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 5. opr_workplace_contacts (원청 사업장 담당자)

원천 인터페이스가 아닌 **엑셀 업로드/직접 입력**으로 관리. **프로젝트·제품·(선택) 세부제품·입력 연·월**과 **사업장**을 함께 두어, 동일 사업장이라도 보고 월·세부제품별 담당자를 구분할 수 있다. `product_id`는 사업장 행의 제품과 맞추는 것을 권장한다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int, FK → opr_projects.id | N | 프로젝트 ID |
| product_id | int, FK → opr_products.id | N | 제품 ID |
| product_variant_id | int, FK → opr_product_variants.id | Y | 세부제품 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| opr_workplace_id | int, FK → opr_workplaces.id | N | 소속 사업장 ID |
| department_name | varchar(128) | Y | 부서명 |
| position | varchar(64) | Y | 직급 |
| job_title | varchar(128) | Y | 직책 |
| name | varchar(128) | N | 이름 |
| email | varchar(256) | Y | 이메일 |
| contact | varchar(64) | Y | 연락처 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 6-1. opr_material_infos (원청 자재 정보)

분리된 입력 구조의 **자재정보 탭** 전용. 엑셀 업로드/직접 입력. **입력 연·월**로 동일 공정·자재의 월별 행을 구분한다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| process_name | varchar(255) | Y | 공정명 |
| input_material_name | varchar(255) | Y | 투입 자재명 |
| input_amount | varchar(64) | Y | 투입량 |
| input_amount_unit | varchar(32) | Y | 투입량 단위 |
| material_emission_factor | varchar(64) | Y | 자재 배출계수 |
| material_emission_factor_unit | varchar(32) | Y | 자재 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 6-2. opr_input_minerals (원청 투입 광물 정보)

자재 탭 내 **투입 광물** 입력 전용. 엑셀 업로드/직접 입력. **입력 연·월** 스코프.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| process_name | varchar(255) | Y | 공정명 |
| input_mineral_type | varchar(128) | Y | 투입 광물 종류 |
| input_mineral_amount | varchar(64) | Y | 투입 광물량 |
| mineral_origin_country | varchar(128) | Y | 광물 원산지 |
| mineral_emission_factor | varchar(64) | Y | 광물 배출계수 |
| mineral_emission_factor_unit | varchar(32) | Y | 광물 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 6-3. opr_energy_infos (원청 에너지 정보)

에너지 탭 입력 전용. 엑셀 업로드/직접 입력. **입력 연·월** 스코프.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| process_name | varchar(255) | Y | 공정명 |
| energy_type | varchar(64) | Y | 에너지 유형 |
| energy_usage | varchar(64) | Y | 에너지 사용량 |
| energy_unit | varchar(32) | Y | 에너지 단위 |
| energy_emission_factor | varchar(64) | Y | 에너지 배출계수 |
| energy_emission_factor_unit | varchar(32) | Y | 에너지 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 6-4. opr_production_infos (원청 생산 정보)

생산 탭 입력 전용. 엑셀 업로드/직접 입력. 사업장은 `opr_workplaces`와 연결. **입력 연·월** 스코프.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| reporting_year | int | N | 입력(데이터) 해당 연도 |
| reporting_month | int | N | 입력(데이터) 해당 월 1~12 |
| opr_workplace_id | int, FK → opr_workplaces.id | Y | 사업장 ID (사업장명 표시는 조인) |
| production_qty | varchar(64) | Y | 생산량 |
| production_qty_unit | varchar(32) | Y | 생산량 단위 |
| waste_qty | varchar(64) | Y | 폐기물량 |
| waste_emission_factor | varchar(64) | Y | 폐기물 배출계수 |
| waste_emission_factor_unit | varchar(32) | Y | 폐기물 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 7. sup_company_orgs (협력사 기업/조직)

초대받은 프로젝트·제품·supplier·tier 스코프. 회원가입 시 입력 시 자동 반영 가능. DataScopeMixin 적용. **공급망 노드 FK 없음** — 회사 프로필은 전역(동일 스코프 내 단일 스냅)으로 둔다.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** (0=원청, 1=1차, …) |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | Y | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | Y | 협력사 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| company_name | varchar(255) | N | 회사명 |
| business_reg_no | varchar(64) | Y | 사업자 등록번호 |
| country | varchar(128) | Y | 국가 소재지 |
| address | varchar(512) | Y | 상세주소 |
| duns_number | varchar(64) | Y | DUNS Number |
| tax_id | varchar(64) | Y | 텍스 ID |
| website_url | varchar(512) | Y | 공식 홈페이지 주소 |
| rep_name | varchar(128) | Y | 대표자명 |
| rep_email | varchar(256) | Y | 대표 이메일 |
| rep_contact | varchar(64) | Y | 대표자 연락처 |
| rmi_smelter | varchar(64) | Y | RMI smelter 여부/정보 |
| feoc_status | varchar(64) | Y | FEOC 여부 |
| supplier_type_europe | varchar(64) | Y | 공급자 유형(유럽 등) |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 8. sup_contacts (협력사 담당자)

협력사 담당자. DataScopeMixin · MonthlyPeriodMixin 적용. 회원가입 시 입력 반영 가능. **`supply_chain_node_id`가 NULL이면 전역 담당자**, 값이 있으면 해당 공급망 노드 전용(한 테이블로 전역·노드 분기; 조회 시 `NULL OR 노드 id`로 병합).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** (0=원청, 1=1차, …) |
| supplier_id | int (→ opr_suppliers.id) | Y | 협력사 ID |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | Y | 제품 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | Y | NULL=전역, 값=노드 전용 |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| department_name | varchar(128) | Y | 부서명 |
| position | varchar(64) | Y | 직급 |
| name | varchar(128) | N | 이름 |
| email | varchar(256) | Y | 이메일 |
| contact | varchar(64) | Y | 연락처 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 9. sup_workplaces (협력사 사업장)

협력사 사업장 정보. DataScopeMixin · MonthlyPeriodMixin 적용. sup_company_org_id로 기업/조직과 연결(선택). **`supply_chain_node_id`가 NULL이면 전역 사업장**, 값이 있으면 해당 노드 전용(담당자와 동일 패턴).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** (0=원청, 1=1차, …) |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | Y | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | Y | 협력사 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | Y | NULL=전역, 값=노드 전용 |
| sup_company_org_id | int, FK → sup_company_orgs.id | Y | 협력사 기업/조직 ID (선택) |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| workplace_no | varchar(64) | Y | 주사업장번호/증사업장번호 |
| workplace_name | varchar(255) | N | 사업장 명 |
| country | varchar(128) | Y | 국가 소재지 |
| address | varchar(512) | Y | 상세주소 |
| rep_name | varchar(128) | Y | 대표자 |
| rep_email | varchar(256) | Y | 대표 이메일 |
| rep_contact | varchar(64) | Y | 대표자 연락처 |
| rmi_smelter | varchar(64) | Y | RMI smelter (사업장) |
| feoc_status | varchar(64) | Y | FEOC 여부 (사업장) |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 10. sup_delivered_products (협력사 납품·생산 제품)

협력사 **생산(납품) 제품 정보** 탭과 동일 컬럼. DataScopeMixin · MonthlyPeriodMixin 적용. 전송 여부는 pcf 앱에서 관리.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** (0=원청, 1=1차, …) |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | Y | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | Y | 협력사 ID |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | PCF·전송과 동일 공급망 노드 |
| sup_workplace_id | int (→ sup_workplaces.id) | Y | 전역/노드 사업장 마스터 참조(노드 작성 시 선택) |
| sup_contact_id | int (→ sup_contacts.id) | Y | 전역/노드 담당자 마스터 참조(노드 작성 시 선택) |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| product_name | varchar(255) | N | 제품명 |
| mineral_origin | varchar(128) | Y | 광물 원산지 |
| delivery_date | date | Y | 납품일 |
| delivery_qty | varchar(64) | Y | 납품 수량(생산량) |
| base_unit | varchar(32) | Y | 납품 단위 |
| product_unit_capacity_kg | varchar(64) | Y | 단위 실측 중량 (kg per unit) |
| defective_qty | varchar(64) | Y | 불량품 수량 |
| waste_qty | varchar(64) | Y | 폐기물량 |
| waste_emission_factor | varchar(64) | Y | 폐기물 배출계수 |
| waste_emission_factor_unit | varchar(32) | Y | 폐기물 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 11. sup_material_infos (협력사 자재 정보)

**자재 정보** 탭과 동일 컬럼. **직접 키인 또는 엑셀 벌크**. DataScopeMixin · MonthlyPeriodMixin 적용. 제품명은 납품 탭과 동일 라벨. 전송 여부는 pcf 앱에서 관리.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** (0=원청, 1=1차, …) |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | Y | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | Y | 협력사 ID |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| product_variant_id | int (→ opr_product_variants.id) | Y | 세부제품 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | PCF 노드와 동일 |
| sup_workplace_id | int (→ sup_workplaces.id) | Y | 사업장 마스터 참조 |
| sup_contact_id | int (→ sup_contacts.id) | Y | 담당자 마스터 참조 |
| product_name | varchar(255) | N | 제품명 |
| input_material_name | varchar(255) | Y | 투입 자재명 |
| input_material_qty | varchar(64) | Y | 투입량 |
| input_qty_unit | varchar(32) | Y | 투입량 단위 |
| material_emission_factor | varchar(64) | Y | 자재 배출계수 |
| material_emission_factor_unit | varchar(32) | Y | 자재 배출계수 단위 |
| input_mineral_type | varchar(128) | Y | 투입 광물 종류 |
| input_mineral_qty | varchar(64) | Y | 투입 광물량 |
| mineral_origin | varchar(128) | Y | 광물 원산지 |
| mineral_emission_factor | varchar(64) | Y | 광물 배출계수 |
| mineral_emission_factor_unit | varchar(32) | Y | 광물 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 12. sup_energy_infos (협력사 에너지 정보)

**에너지 정보** 탭과 동일 컬럼. DataScopeMixin · MonthlyPeriodMixin 적용. 전송 여부는 pcf 앱에서 관리.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** |
| project_id | int | N | 프로젝트 ID |
| product_id | int | Y | 제품 ID |
| supplier_id | int | Y | 협력사 ID |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| product_variant_id | int | Y | 세부제품 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | PCF 노드와 동일 |
| sup_workplace_id | int (→ sup_workplaces.id) | Y | 사업장 마스터 참조 |
| sup_contact_id | int (→ sup_contacts.id) | Y | 담당자 마스터 참조 |
| product_name | varchar(255) | N | 제품명 |
| energy_type | varchar(64) | Y | **InputEnergyType** (에너지 유형) |
| energy_usage | varchar(64) | Y | 에너지 사용량 |
| energy_unit | varchar(32) | Y | 에너지 단위 (kg / MJ / kWh 등) |
| energy_emission_factor | varchar(64) | Y | 에너지 배출계수 |
| energy_emission_factor_unit | varchar(32) | Y | 에너지 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 13. sup_transport_infos (협력사 운송 정보)

**운송 정보** 탭과 동일 컬럼. DataScopeMixin · MonthlyPeriodMixin 적용. **운송 수단은 `transport_mode` 한 컬럼**만 사용 — **SupTransportMode** `land` \| `sea` \| `air` \| `rail` (육운·해운·항공·철도). 원청 `opr_process_activities` 의 TransportType/TransportMeans 쌍과 별도. 전송 여부는 pcf 앱에서 관리.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| owner_type | varchar(16) | N | **DataOwnerType** opr \| sup |
| tier | int | N | **PartnerTier** |
| project_id | int | N | 프로젝트 ID |
| product_id | int | Y | 제품 ID |
| supplier_id | int | Y | 협력사 ID |
| reporting_year | int | N | 데이터 해당 연도 |
| reporting_month | int | N | 데이터 해당 월 (1~12) |
| product_variant_id | int | Y | 세부제품 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | PCF 노드와 동일 |
| sup_workplace_id | int (→ sup_workplaces.id) | Y | 사업장 마스터 참조 |
| sup_contact_id | int (→ sup_contacts.id) | Y | 담당자 마스터 참조 |
| product_name | varchar(255) | N | 제품명 |
| origin_country | varchar(128) | Y | 출발지 국가 |
| origin_address_detail | varchar(512) | Y | 출발지 상세 주소 |
| destination_country | varchar(128) | Y | 도착지 국가 |
| destination_address_detail | varchar(512) | Y | 도착지 상세 주소 |
| transport_mode | varchar(16) | Y | **SupTransportMode** land(육운) \| sea(해운) \| air(항공) \| rail(철도) |
| transport_qty | varchar(64) | Y | 운송 물량 |
| transport_qty_unit | varchar(32) | Y | 물량 단위 |
| transport_emission_factor | varchar(64) | Y | 운송 배출계수 |
| transport_emission_factor_unit | varchar(32) | Y | 운송 배출계수 단위 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 14. sup_data_submissions (협력사 월별 스코프 상태)

**(공급망 노드 + 연·월)** 당 **1행** — PCF `pcf_upstream_shares.child_supply_chain_node_id` 및 `sup_*` 명세와 동일 노드 축. `project_id`·`product_id`·`supplier_id`는 조회·알림용 비정규화.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | N | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | N | 협력사 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | 제출·전송 단위 노드 |
| reporting_year | int | N | 해당 연도 |
| reporting_month | int | N | 1~12 (**ReportingMonth**) |
| status | varchar(32) | N | **SupSubmissionStatus** (아래 표, 기본 draft) |
| submitted_at | timestamptz | Y | 마지막 **제출(확정)** 시각(PCF `transfer/share` 와 무관) |
| approved_at | timestamptz | Y | 직상위 승인 시각 |
| revision_note | varchar(2000) | Y | 수정요청 시 최신 요약 사유 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

**UNIQUE**(supply_chain_node_id, reporting_year, reporting_month)

### status 값 (직상위 조회 예시)

코드 상수: `models.enums` — `SupSubmissionStatus`, `SupSubmissionActorType` (전체 목록은 `models/enums/README.md`).

| 값 | 직상위 조회 | 설명 |
|----|-------------|------|
| draft | 불가 | 저장·검증 단계(제품: 전송 전), 직상위 열람 전 |
| submitted | 가능 | 직상위 열람 가능(제품: **전송**으로 개시한 뒤에 해당; 승인 전) |
| revision_requested | 선택(정책) | 수정요청 — 보통 협력사 재작업 후 다시 submitted |
| approved | 가능 | 직상위 승인 확정 |

---

## 15. sup_monthly_data_states (협력사 월별 이상치 검정 단계)

**sup_data_submissions**와 별도 메타. **(공급망 노드 + 연·월)** 당 **1행** — 제출 테이블과 동일 축. `project_id`·`product_id`·`supplier_id`는 조회·표시용 비정규화. 원청 **opr_monthly_data_states**와 동일 정책(레드 통과 후 저장 → 노랑 분기).

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| project_id | int (→ opr_projects.id) | N | 프로젝트 ID |
| product_id | int (→ opr_products.id) | N | 제품 ID |
| supplier_id | int (→ opr_suppliers.id) | N | 협력사 ID |
| supply_chain_node_id | int (→ opr_supply_chain_nodes.id) | N | 노드 단위 |
| reporting_year | int | N | 해당 연도 |
| reporting_month | int | N | 1~12 (**ReportingMonth**) |
| outlier_review_phase | varchar(32) | N | **OprOutlierReviewPhase** 와 동일 값 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

**UNIQUE**(supply_chain_node_id, reporting_year, reporting_month)

---

## 16. sup_submission_status_logs (제출 상태 변경 로그)

상태가 바뀔 때마다 **append-only** 로 1행 추가.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 고유 식별자 |
| sup_data_submission_id | int, FK → sup_data_submissions.id | N | 제출 단위 ID |
| from_status | varchar(32) | Y | 이전 **SupSubmissionStatus** (최초 null) |
| to_status | varchar(32) | N | 변경 후 **SupSubmissionStatus** |
| actor_type | varchar(32) | N | **SupSubmissionActorType** sup \| upper_tier |
| actor_user_id | int | Y | 행위자 사용자 ID |
| comment | text | Y | 수정요청 사유 등 |
| created_at | timestamptz | N | 생성일시 |
| updated_at | timestamptz | N | 수정일시 |

---

## 관계 요약

- **opr_company_orgs** 1 → N **opr_workplaces** (opr_company_org_id)
- **opr_products** 1 → N **opr_workplaces** (product_id) — 사업장은 제품 단위로 소속이 갈림
- **sup_company_orgs** 1 → N **sup_workplaces** (sup_company_org_id, nullable)
- **sup_data_submissions** 1 → N **sup_submission_status_logs** (sup_data_submission_id)
- **sup_data_submissions**·**sup_monthly_data_states** 는 **supply_chain_node_id + 연·월** 로 1행(서로 독립 테이블).
- **project_id** / **product_id** / **supplier_id** 는 supply_chain 의 projects, products, suppliers 와 동일 DB 기준으로 참조. 마이그레이션 단계에서 FK 추가 가능.

---

## 믹스인 (_mixin.py)

| 믹스인 | 컬럼 | 용도 |
|--------|------|------|
| **MonthlyPeriodMixin** | reporting_year, reporting_month | 월은 **ReportingMonth**(1~12)와 동일 int |
| **DataScopeMixin** | owner_type, tier, project_id, product_id, supplier_id | **DataOwnerType**, **PartnerTier**, 스코프 FK |

협력사 **열람·승인·수정요청**은 **sup_data_submissions** 상태 + **sup_submission_status_logs** 로 관리. **PCF 산정·전송(직상위 열람 개시)** 는 **pcf 앱**.
