# kj System Architecture Overview

## 시스템 개요

이 시스템은 **공급망 기반 탄소발자국(PCF) 산정 및 데이터 관리 플랫폼**입니다.
원청(OPR, Operator)과 협력사(SUP, Supplier)가 협업하여 제품별 탄소배출량을 추적·공유합니다.

---

## 핵심 도메인 (7개)

### 1. **Supply Chain** (공급망 구조)
- **핵심 엔티티**: `opr_projects`, `opr_products`, `opr_suppliers`, `opr_supply_chain_nodes`
- **역할**: 프로젝트·제품·협력사·공급망 노드 관리
- **테이블 수**: 15개

**주요 흐름:**
```
Customer → Branch → Project → Product → ProductVariant
                              ↓
                      SupplyChainNode (tier 0, 1, 2, ...)
                              ↓
                          Supplier → Organization
```

**핵심 관계:**
- `opr_projects` ← 모든 데이터의 최상위 스코프
- `opr_supply_chain_nodes` ← 공급망 트리 구조 (self-referencing FK)
- `opr_suppliers` ← 협력사 마스터 (Organization 참조)

---

### 2. **Data Management** (데이터 입력·관리)
- **핵심 엔티티**: `opr_company_orgs`, `sup_company_orgs`, `sup_data_submissions`
- **역할**: 원청·협력사의 사업장·담당자·자재·에너지·운송 데이터 입력
- **테이블 수**: 27개

**데이터 흐름:**
```
원청(OPR):
  opr_company_orgs → opr_workplaces → opr_workplace_contacts
                   ↓
  opr_material_infos, opr_energy_infos, opr_production_infos, opr_transport_infos
  
협력사(SUP):
  sup_company_orgs → sup_workplaces → sup_contacts
                   ↓
  sup_material_infos, sup_energy_infos, sup_delivered_products, sup_transport_infos
                   ↓
  sup_data_submissions (제출 단위·상태 관리)
```

**핵심 패턴:**
- **DataScopeMixin**: `project_id`, `product_id`, `supplier_id`, `owner_type`, `tier`
- **MonthlyPeriodMixin**: `reporting_year`, `reporting_month`
- 모든 입력 데이터는 **프로젝트·제품·차수·연월** 스코프로 구분

---

### 3. **PCF** (탄소발자국 산정)
- **핵심 엔티티**: `pcf_calculation_runs`, `pcf_product_results`, `pcf_upstream_shares`
- **역할**: 공급망 노드별 CO2e 계산·집계·상위 공유
- **테이블 수**: 6개

**산정 흐름:**
```
1. pcf_calculation_runs (산정 실행)
   ↓
2. pcf_product_results (노드별 PCF 결과)
   ├─ pcf_scope_emissions (material/mineral/energy/waste/transport 분야별)
   ├─ pcf_logistics_segment_results (운송 구간별 상세)
   └─ pcf_result_contributions (기여도 분해)
   ↓
3. pcf_upstream_shares (상위 노드에 공유)
```

**핵심 관계:**
- `pcf_calculation_runs` → `opr_supply_chain_nodes` (산정 대상 노드)
- `pcf_product_results` → `sup_data_submissions` (협력사 입력 데이터 기반)
- `pcf_upstream_shares` → parent/child `opr_supply_chain_nodes` (상하위 공유)

---

### 4. **IAM** (사용자·인증)
- **핵심 엔티티**: `users`, `opr_profiles`, `sup_profiles`
- **역할**: 로그인·권한·프로필 관리
- **테이블 수**: 6개

**사용자 구조:**
```
users (공통)
  ├─ opr_profiles (원청 직원 프로필)
  │    └─ opr_company_org_id
  └─ sup_profiles (협력사 프로필)
       ├─ project_id, supplier_id (스코프)
       └─ sup_signup_request_id (가입 신청 이력)
```

**특징:**
- `user_type`: 'opr' | 'sup'
- 협력사는 **프로젝트·협력사 단위로 격리**된 프로필
- OAuth 연동: `iam_user_oauth_accounts`

---

### 5. **Invitation** (초대)
- **핵심 엔티티**: `inv_invitations`
- **역할**: 협력사 초대·링크 관리·가입 연결
- **테이블 수**: 3개

**초대 흐름:**
```
inv_invitations (초대 생성)
  ├─ project_id, product_variant_id, parent_supply_chain_node_id
  ├─ data_contract_revision_id (계약 첨부)
  └─ public_token (초대 링크)
  ↓
inv_invitation_events (초대 이벤트 로그)
  ↓
sup_signup_requests → sup_profiles (가입 완료)
  ↓
opr_supply_chain_nodes (공급망 노드 생성)
```

---

### 6. **Data Contract** (계약)
- **핵심 엔티티**: `dc_contract_revisions`
- **역할**: 데이터 제공 계약서 버전 관리
- **테이블 수**: 1개

**특징:**
- 초대 시 특정 revision 첨부
- 협력사 가입 시 동의 필수
- `is_current` 플래그로 현행 버전 관리

---

### 7. **Notification** (알림)
- **핵심 엔티티**: `nt_user_notifications`, `nt_delivery_settings`
- **역할**: 사용자 알림·리마인더·배송 설정
- **테이블 수**: 5개

**알림 종류:**
- 초대 관련
- 데이터 제출 요청
- 승인·반려
- 수정 요청 (`sup_modification_requests`)

---

## 도메인 간 핵심 의존 관계

```
Supply Chain (중심축)
    ↓
    ├─→ IAM (사용자·권한)
    ├─→ Data Management (입력 데이터)
    │       ↓
    ├─→ PCF (탄소 산정)
    ├─→ Invitation (협력사 초대)
    ├─→ Data Contract (계약 동의)
    └─→ Notification (알림)
```

### 주요 Cross-Domain FK

| From Domain | To Domain | 주요 FK |
|-------------|-----------|---------|
| **모든 도메인** | Supply Chain | `project_id`, `product_id`, `supplier_id`, `supply_chain_node_id` |
| Data Mgmt | Supply Chain | `product_variant_id`, `opr_workplaces`, `sup_workplaces` |
| PCF | Data Mgmt | `sup_data_submissions` (협력사 제출 데이터) |
| PCF | Supply Chain | `opr_supply_chain_nodes` (산정 대상 노드) |
| IAM | Supply Chain | `opr_profiles` → `opr_company_orgs`, `sup_profiles` → `supplier_id` |
| Invitation | Supply Chain | `parent_supply_chain_node_id` (초대 위치) |
| Invitation | Data Contract | `data_contract_revision_id` (계약 첨부) |

---

## 데이터 스코프 체계

모든 입력·산정 데이터는 다음 축으로 구분됩니다:

### 1. **프로젝트 스코프**
- `project_id` (필수) - 최상위 격리 단위
- `product_id` (선택) - 제품 단위
- `product_variant_id` (선택) - 세부 제품 단위

### 2. **공급망 스코프**
- `supplier_id` - 협력사 마스터
- `supply_chain_node_id` - 공급망 트리 내 위치 (tier 0, 1, 2, ...)
- `tier` - 차수 (0=원청, 1=1차, 2=2차, ...)

### 3. **시간 스코프**
- `reporting_year`, `reporting_month` - 데이터 귀속 연월 (1~12)

### 4. **입력 주체**
- `owner_type`: 'opr' (원청) | 'sup' (협력사)

---

## 핵심 비즈니스 로직

### 1. 공급망 트리 구성
```sql
opr_supply_chain_nodes (self-referencing)
  - tier 0 (원청) → tier 1 (1차) → tier 2 (2차) → ...
  - supply_chain_node_id (부모 노드 FK)
```

### 2. 협력사 초대 → 가입 → 노드 생성
```
inv_invitations (초대)
  ↓
sup_signup_requests (가입 신청)
  ↓
sup_profiles (승인 후 프로필)
  ↓
opr_supply_chain_nodes (공급망 노드 활성화)
```

### 3. 데이터 수집 → PCF 산정
```
협력사 입력:
  sup_material_infos, sup_energy_infos, sup_transport_infos
  ↓
sup_data_submissions (제출 패키지)
  ↓
pcf_calculation_runs (산정 실행)
  ↓
pcf_product_results (노드별 PCF)
  ├─ pcf_scope_emissions (분야별 배출량)
  └─ pcf_result_contributions (기여도)
  ↓
pcf_upstream_shares (상위 노드에 공유)
```

### 4. 데이터 요청 체계
```
dm_data_requests (요청 헤더)
  ↓
dm_data_request_targets (대상 노드별)
  ↓
dm_data_request_responses (응답·제출 연결)
```

---

## 주요 설계 패턴

### 1. **Mixin 기반 공통 속성**
- `TimestampMixin`: `created_at`, `updated_at`
- `DataScopeMixin`: `owner_type`, `tier`, `project_id`, `product_id`, `supplier_id`
- `MonthlyPeriodMixin`: `reporting_year`, `reporting_month`

### 2. **원청(OPR) vs 협력사(SUP) 이원화**
- 동일 도메인에서 `opr_*` / `sup_*` 테이블 쌍으로 분리
- 예: `opr_workplaces` ↔ `sup_workplaces`

### 3. **비정규화된 스코프 컬럼**
- 조회·알림 성능을 위해 `project_id`, `product_id`, `supplier_id` 중복 저장
- 예: `sup_data_submissions`, `sup_monthly_data_states`

### 4. **상태 관리 테이블**
- `sup_data_submissions`: 협력사 제출 단위 상태 (`requested` → `submitted` → `approved`)
- `*_monthly_data_states`: 월별 이상치 검정 단계
- `sup_submission_status_logs`: 상태 변경 이력

---

## 테이블 통계

| 도메인 | 테이블 수 | 주요 역할 |
|--------|----------|----------|
| **supply_chain** | 15 | 공급망 구조·프로젝트·제품 |
| **data_mgmt** | 27 | 데이터 입력·사업장·담당자 |
| **pcf** | 6 | 탄소발자국 산정·공유 |
| **iam** | 6 | 사용자·인증·프로필 |
| **invitation** | 3 | 협력사 초대·가입 |
| **notification** | 5 | 알림·리마인더 |
| **data_contract** | 1 | 계약 버전 관리 |
| **전체** | **63개** | - |

---

## 도메인별 상세 ERD

각 도메인의 전체 스키마는 `domains/` 폴더 참조:

1. **`domains/supply_chain.dbml`** (178줄)
   - 공급망 트리, 프로젝트·제품·협력사 마스터

2. **`domains/data_mgmt.dbml`** (561줄)
   - 원청·협력사 입력 데이터 (자재·에너지·운송·생산)
   - 사업장·담당자·제출 상태

3. **`domains/pcf.dbml`** (130줄)
   - PCF 산정 실행·결과·분야별 배출량·상위 공유

4. **`domains/iam.dbml`** (107줄)
   - 사용자·원청/협력사 프로필·가입 신청

5. **`domains/invitation.dbml`** (61줄)
   - 초대·이벤트·첨부

6. **`domains/notification.dbml`** (65줄)
   - 알림·배송 설정·리마인더

7. **`domains/data_contract.dbml`** (21줄)
   - 계약 개정 버전

---

## 핵심 시나리오

### 시나리오 1: 협력사 온보딩
```
1. 원청이 inv_invitations 생성 (project, product_variant, parent_node)
2. 협력사가 초대 링크로 sup_signup_requests 제출
3. 원청 검토 후 승인 → sup_profiles 생성
4. opr_supply_chain_nodes 에 협력사 노드 추가 (tier 1, 2, ...)
```

### 시나리오 2: 데이터 수집
```
1. 원청이 dm_data_requests 생성 (특정 연월 데이터 요청)
2. dm_data_request_targets 에 대상 노드 지정
3. 협력사가 sup_material_infos, sup_energy_infos 등 입력
4. sup_data_submissions 로 제출 (status: submitted)
5. 원청 검토 후 승인 (status: approved)
```

### 시나리오 3: PCF 산정
```
1. pcf_calculation_runs 생성 (project, product_variant, 연월)
2. 시스템이 공급망 트리 순회하며 계산
   - Tier N → Tier 0 방향 (bottom-up)
3. 각 노드별 pcf_product_results 생성
   - pcf_scope_emissions (분야별 배출량)
   - pcf_result_contributions (상위·하위 기여도)
4. pcf_upstream_shares 로 상위 노드에 결과 공유
5. 최종적으로 Tier 0 (원청)에 전체 PCF 집계
```

---

## 주요 제약 및 규칙

### 1. Unique Constraints
- `opr_supply_chain_nodes`: `(project_id, product_variant_id, supplier_id, tier)`
- `sup_data_submissions`: `(supply_chain_node_id, reporting_year, reporting_month)`
- `pcf_scope_emissions`: `(pcf_product_result_id, scope)`

### 2. Cascade 정책
- `project_id` FK: 대부분 `CASCADE` (프로젝트 삭제 시 모든 하위 데이터 삭제)
- `supply_chain_node_id`: `RESTRICT` (노드 삭제 시 연결된 데이터 있으면 차단)
- `supplier_id`: `SET NULL` 또는 `CASCADE` (맥락에 따라)

### 3. 소프트 삭제
- 일부 테이블은 `deleted_at` 사용 (SoftDeleteMixin)
- 대부분은 하드 삭제 + CASCADE

---

## 생성 방법

### 전체 스키마
```bash
cd kj/erd
python dump_dbdiagram_dbml.py > erd_dbdiagram.dbml  # 전체 (1017줄)
python dump_erd_ddl.py > erd_schema.sql             # SQL (1287줄)
```

### 개요 (핵심 테이블만)
```bash
python dump_overview_mermaid.py > erd_overview.mmd  # Mermaid (182줄)
python dump_overview_erd_dbml.py > erd_overview.dbml # DBML (367줄)
python dump_overview_erd_ddl.py > erd_overview.sql   # SQL (379줄)
```

### 도메인별 분리
```bash
python dump_by_domain_dbml.py  # domains/*.dbml 생성
```

---

## Gemini 분석용 프롬프트 예시

각 도메인 파일(`domains/*.dbml`)을 Gemini에 업로드 후:

```
이 ERD는 [도메인명] 도메인입니다.

1. 이 도메인의 핵심 책임과 역할을 3-5줄로 요약해주세요.
2. 주요 테이블 간 관계와 데이터 흐름을 설명해주세요.
3. 다른 도메인과의 의존 관계(Cross-domain references)를 정리해주세요.
4. 개선 제안이나 발견한 패턴이 있다면 알려주세요.
```

---

## 참고

- **ORM 위치**: `kj/aifixr/apps/{domain}/v1/models/bases/`
- **마이그레이션**: `kj/alembic/versions/`
- **Base 클래스**: `kj/aifixr/core/database/base.py`
- **Mixin**: `kj/aifixr/core/database/mixin.py`, `data_mgmt/.../bases/_mixin.py`
