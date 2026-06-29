# 데이터 관리(Data Management) 테이블 명세 — Gemini 분석용

KJ 시스템의 **데이터 수집·제출·상태**와 관련된 테이블 이름과 역할을 정리했다.  
원본 상세는 `aifixr/apps/data_mgmt/v1/models/bases/README.md` 를 참고한다.

---

## 공통 개념

| 개념 | 설명 |
|------|------|
| **OPR** | 원청(운영사) 측 데이터. 테이블 접두어 `opr_` |
| **SUP** | 협력사(공급업체) 측 데이터. 테이블 접두어 `sup_` |
| **월별 스코프** | `reporting_year`, `reporting_month` 로 월 단위 구분 |
| **DataOwnerType** | `owner_type`: `opr` \| `sup` (협력사 테이블) |
| **PartnerTier** | `tier`: 0=원청, 1=1차 협력사 … |
| **TimestampMixin** | 대부분 `created_at`, `updated_at` 공통 |

---

## 1. 원청(OPR) 전용 테이블

원청 구매/ESG 팀이 넣는 데이터. 원천 시스템 인터페이스 또는 엑셀/직접 입력.

| 테이블명 | 역할 |
|----------|------|
| **`opr_company_orgs`** | 원청 **법인/조직 마스터** (회사명, 사업자번호, 주소 등). IAM `opr_profiles.opr_company_org_id` 와 연동. 프로젝트 스코프 없음. |
| **`opr_workplaces`** | 원청 **사업장**. `opr_company_org_id` + `product_id` 로 법인·제품 스코프. 동일 법인·종사업장번호라도 **제품마다 행 분리** 가능. |
| **`opr_contacts`** | 원청 **담당자**. (1) 법인 마스터 단위, (2) 프로젝트·세부제품별 입력 담당(`opr_profiles` 연결) 두 가지 행 유형. |
| **`opr_equipments`** | 원청 **주요 설비** 마스터. `opr_workplaces` FK, 연·월로 월별 제출 구분. |
| **`opr_workplace_contacts`** | 원청 **사업장 담당자**. 엑셀/직접 입력. 프로젝트·제품·(선택) 세부제품·연·월·사업장 단위. |
| **`opr_material_infos`** | 원청 **자재** 탭. 투입 자재명·량·배출계수 등. 연·월 스코프. |
| **`opr_input_minerals`** | 원청 **투입 광물** (자재 탭 내 광물). 연·월 스코프. |
| **`opr_energy_infos`** | 원청 **에너지** 탭. 에너지 유형·사용량·배출계수 등. 연·월 스코프. |
| **`opr_production_infos`** | 원청 **생산** 탭. 생산량·폐기물 등. `opr_workplaces` 연결. 연·월 스코프. |
| **`opr_transport_infos`** | 원청 **운송** 탭. 수기/엑셀 입력 운송 정보. 연·월 스코프. |
| **`opr_process_activities`** | 원청 **공정 활동** 데이터 (레거시/호환 유지). 월별 mixin. |
| **`opr_monthly_data_states`** | 원청 **월별 메타**: 프로젝트·제품·연·월 당 **1행**. 이상치 검정 단계(`outlier_review_phase` 등). 공정활동 여러 행과 별도로 **월 단위 상태**만 관리. |

---

## 2. 협력사(SUP) 전용 테이블

초대된 프로젝트·공급망 노드 기준 입력. `DataScopeMixin`·`MonthlyPeriodMixin` 적용 테이블 다수.

| 테이블명 | 역할 |
|----------|------|
| **`sup_company_orgs`** | 협력사 **기업/조직** 프로필. `project_id`·`supplier_id`·`tier` 등 스코프. 회원가입 시 반영 가능. |
| **`sup_contacts`** | 협력사 **담당자**. `supply_chain_node_id` NULL=전역, 값=노드 전용. |
| **`sup_workplaces`** | 협력사 **사업장**. 노드 전역/노드 전용 패턴 동일. |
| **`sup_delivered_products`** | 협력사 **납품·생산 제품** (생산/납품 탭). 공급망 노드·연·월 스코프. |
| **`sup_material_infos`** | 협력사 **자재** (자재·광물 통합 컬럼). 노드·연·월 스코프. |
| **`sup_energy_infos`** | 협력사 **에너지**. `InputEnergyType` 등. 노드·연·월 스코프. |
| **`sup_transport_infos`** | 협력사 **운송**. `transport_mode`(육/해/항공/철도). 노드·연·월 스코프. |
| **`sup_data_submissions`** | 협력사 **월별 제출 상태** (공급망 노드 + 연·월 당 1행). `status`(draft, submitted, revision_requested, approved 등), `submitted_at`, `approved_at`. |
| **`sup_monthly_data_states`** | 협력사 **월별 이상치 검정 단계** 메타. `sup_data_submissions`와 동일 축, 별도 테이블. |
| **`sup_submission_status_logs`** | **`sup_data_submissions`** 상태 변경 **이력** (append-only). |

---

## 3. 데이터 요청(DM) 테이블

| 테이블명 | 역할 |
|----------|------|
| **`dm_data_requests`** | **데이터 요청 헤더** (프로젝트·제품·세부제품·기간 등). 원청이 협력사에 요청을 발행할 때. |
| **`dm_data_request_targets`** | 요청 **대상** (어느 노드/협력사·기간). |
| **`dm_data_request_responses`** | 요청에 대한 **응답** (제출·수락 등). |

---

## 4. 참조(Ref) 테이블

| 테이블명 | 역할 |
|----------|------|
| **`ref_rmi_smelters`** | RMI **제련소** 참조 데이터 (분쟁광물 등). |
| **`ref_epr_co2e_factors`** | **배출계수(EPR CO2e)** 참조. 에너지·물류·자재 계산 시 참조. |

---

## 5. 관계 요약 (도메인 설명용)

- **원청 마스터**: `opr_company_orgs` → `opr_workplaces` → (월별 활동) `opr_*_infos` / `opr_production_infos` 등.
- **원청 월 메타**: `opr_monthly_data_states` 는 (프로젝트, 제품, 연, 월)당 1행.
- **협력사**: `sup_company_orgs` → `sup_workplaces` / `sup_contacts` → 활동 테이블 (`sup_*_infos`, `sup_delivered_products`).
- **제출·승인**: `sup_data_submissions` + `sup_submission_status_logs` + `sup_monthly_data_states`.
- **PCF 연동**: 활동 데이터는 PCF 앱에서 산정·전송(직상위 열람)과 연계. 상세는 PCF 도메인 테이블 참고.

---

## 6. Gemini에게 물어볼 때 예시 프롬프트

```
위 DATA_MANAGEMENT_TABLES.md 를 기준으로,
(1) 원청 vs 협력사 입력 흐름을 단계별로 요약하고,
(2) 월별 상태 테이블(opr_monthly_data_states, sup_data_submissions)의 차이를 설명해줘.
```

---

**문서 위치**: `kj/docs/architecture/DATA_MANAGEMENT_TABLES.md`  
**최종 수정**: 2026-04-09
