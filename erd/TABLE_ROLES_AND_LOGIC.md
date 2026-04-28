# KJ 시스템 테이블 역할 및 로직 설명

## 목차
1. [시스템 개요](#시스템-개요)
2. [도메인별 테이블 역할](#도메인별-테이블-역할)
   - [Supply Chain (공급망 관리)](#supply-chain-공급망-관리)
   - [Data Management (데이터 수집/관리)](#data-management-데이터-수집관리)
   - [PCF (탄소발자국 산정)](#pcf-탄소발자국-산정)
   - [IAM (인증/권한)](#iam-인증권한)
   - [Invitation (초대)](#invitation-초대)
   - [Data Contract (데이터 계약)](#data-contract-데이터-계약)
   - [Notification (알림)](#notification-알림)
   - [Meta (시스템 메타)](#meta-시스템-메타)
3. [핵심 비즈니스 로직](#핵심-비즈니스-로직)
4. [데이터 흐름도](#데이터-흐름도)

---

## 시스템 개요

**KJ 시스템**은 **공급망 전반의 탄소배출량(PCF, Product Carbon Footprint)을 산정하고 관리**하는 SaaS 플랫폼입니다.

### 핵심 기능
1. **공급망 구조 관리**: 다단계(multi-tier) 공급망 트리 구성 및 공급업체 온보딩
2. **데이터 수집**: OPR(운영사)와 SUP(공급업체)로부터 생산/물류/에너지 데이터 수집
3. **PCF 산정**: 수집된 데이터를 기반으로 제품별 탄소발자국 자동 계산
4. **협업 관리**: 초대, 알림, 데이터 계약을 통한 공급망 파트너 간 협업

### 주요 특징
- **OPR/SUP 이원화**: 운영사(OPR)와 공급업체(SUP)가 동일 스키마를 공유하되 별도 테이블로 분리
- **프로젝트 기반 스코프**: 모든 데이터는 `project_id`, `product_id`, `supplier_id` 등으로 범위 지정
- **월별 데이터 관리**: 생산/물류/에너지 데이터는 `year_month` 단위로 수집 및 상태 관리
- **계층적 공급망**: `supply_chain_node`를 통한 N-tier 공급망 트리 구조

---

## 도메인별 테이블 역할

### Supply Chain (공급망 관리)
**19개 테이블** | 공급망 구조, 제품, 공급업체, 계약 관리

#### 핵심 테이블

##### `opr_projects`
- **역할**: 탄소배출 산정 프로젝트의 최상위 단위
- **주요 컬럼**: `name`, `code`, `status`, `start_date`, `end_date`
- **관계**: 모든 데이터의 스코프 시작점 (`project_id` FK의 대상)
- **로직**: 프로젝트 생성 시 공급망 트리 구성 시작

##### `opr_products` / `opr_product_variants`
- **역할**: 제품 마스터 데이터 (제품 > 제품 변형)
- **주요 컬럼**: `name`, `code`
- **관계**: `opr_product_variants`는 `opr_products`의 하위 SKU
- **로직**: BOM(Bill of Materials)에서 부품 간 관계 정의

##### `opr_suppliers`
- **역할**: 공급업체 마스터 데이터
- **주요 컬럼**: `organization_id`, `product_id`, `name`, `code`
- **관계**: `opr_organizations`와 1:1, 특정 제품에 대한 공급업체
- **로직**: 공급업체는 조직(`opr_organizations`) + 제품(`opr_products`) 조합으로 생성

##### `opr_supply_chain_nodes`
- **역할**: 공급망 트리의 노드 (N-tier 구조)
- **주요 컬럼**: `project_id`, `product_variant_id`, `supplier_id`, `supply_chain_node_id` (부모 노드), `tier`, `status`
- **관계**: 자기 참조 FK (`supply_chain_node_id`)로 트리 구조 형성
- **로직**: 
  - Tier 0 = OPR 직접 관리
  - Tier 1 = 1차 공급업체
  - Tier N = N차 공급업체
  - `status`: pending → approved → active

##### `opr_organizations` / `opr_organization_profiles`
- **역할**: 조직 마스터 데이터 및 프로필 (사업자등록번호, 주소 등)
- **주요 컬럼**: `code`, `name`, `business_reg_no`, `country_location`, `duns_number`
- **관계**: `opr_suppliers`, `opr_customers`의 기반
- **로직**: 조직 생성 → 프로필 작성 → 공급업체/고객으로 등록

##### `opr_boms`
- **역할**: 제품 BOM (Bill of Materials) - 부품 구성 관계
- **주요 컬럼**: `project_id`, `product_variant_id`, `component_variant_id`, `quantity`, `unit`
- **관계**: `product_variant_id`(완제품) → `component_variant_id`(부품)
- **로직**: PCF 계산 시 부품별 배출량을 완제품에 합산

##### `opr_supply_contracts` / `sup_supply_contracts`
- **역할**: 공급 계약 정보 (OPR/SUP 양측 관점)
- **주요 컬럼**: `project_id`, `supplier_id`, `contract_type`, `start_date`, `end_date`
- **관계**: `opr_suppliers` 또는 `sup_profiles`와 연결
- **로직**: 계약 기간 내 데이터 수집 및 PCF 산정

##### `opr_project_products` / `opr_project_product_variant_scope`
- **역할**: 프로젝트에 포함된 제품 및 제품 변형 범위
- **주요 컬럼**: `project_id`, `product_id`, `product_variant_id`
- **관계**: 프로젝트 ↔ 제품 다대다 관계
- **로직**: 프로젝트 생성 시 대상 제품 선택

##### `opr_customers` / `opr_cust_branches`
- **역할**: 고객사 및 고객사 지점 정보
- **주요 컬럼**: `organization_id`, `name`, `code`
- **관계**: `opr_organizations`와 연결
- **로직**: 완제품 판매 대상 고객 관리

##### `sup_organization_workplaces`
- **역할**: 공급업체 사업장 정보 (SUP 관점)
- **주요 컬럼**: `organization_id`, `workplace_name`, `business_reg_no`, `country`, `address`
- **관계**: `opr_organizations`와 연결
- **로직**: 공급업체가 여러 사업장을 가질 수 있음

---

### Data Management (데이터 수집/관리)
**27개 테이블** | 생산/물류/에너지 데이터 수집 및 상태 관리

#### 데이터 수집 흐름
1. **데이터 요청**: OPR이 공급업체에게 데이터 제출 요청 (`dm_data_requests`)
2. **데이터 입력**: OPR/SUP가 각자 데이터 입력 (`opr_*` / `sup_*` 테이블)
3. **상태 관리**: 월별 데이터 제출 상태 추적 (`opr_monthly_data_states`, `sup_monthly_data_states`)
4. **검증 및 승인**: 데이터 검증 후 PCF 계산에 사용

#### 핵심 테이블

##### `dm_data_requests` / `dm_data_request_targets` / `dm_data_request_responses`
- **역할**: 데이터 수집 요청 및 응답 관리
- **주요 컬럼**: 
  - `dm_data_requests`: `project_id`, `requester_id`, `due_date`, `status`
  - `dm_data_request_targets`: `request_id`, `supplier_id`, `year_month`
  - `dm_data_request_responses`: `target_id`, `responder_id`, `submitted_at`, `status`
- **로직**: 
  1. OPR이 특정 공급업체에게 특정 월 데이터 요청
  2. 공급업체가 데이터 입력 후 제출
  3. OPR이 검토 후 승인/반려

##### `opr_company_orgs` / `sup_company_orgs`
- **역할**: 회사 조직 구조 (본사/지사/공장 등)
- **주요 컬럼**: `project_id`, `product_variant_id`, `org_type`, `org_name`, `parent_company_org_id`
- **관계**: 자기 참조 FK로 조직 트리 구성
- **로직**: 회사 내부 조직 구조를 반영하여 데이터 입력 단위 설정

##### `opr_workplaces` / `sup_workplaces`
- **역할**: 사업장(공장, 물류센터 등) 정보
- **주요 컬럼**: `project_id`, `company_org_id`, `workplace_name`, `country`, `address`, `workplace_type`
- **관계**: `company_org`의 하위 물리적 사업장
- **로직**: 생산/에너지 데이터 입력 시 사업장 단위로 집계

##### `opr_equipments`
- **역할**: 생산 설비 정보
- **주요 컬럼**: `project_id`, `workplace_id`, `equipment_name`, `equipment_type`, `capacity`
- **관계**: `opr_workplaces`의 하위 설비
- **로직**: 에너지 소비량 및 생산량 데이터 입력 시 설비 단위로 집계

##### `opr_contacts` / `sup_contacts` / `opr_workplace_contacts`
- **역할**: 담당자 연락처 정보
- **주요 컬럼**: `project_id`, `contact_name`, `email`, `phone`, `role`
- **관계**: 사업장 또는 조직과 연결
- **로직**: 데이터 요청/알림 발송 시 담당자 정보 활용

##### `opr_production_infos` / `sup_delivered_products`
- **역할**: 생산량 데이터 (OPR: 자체 생산, SUP: 납품량)
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `quantity`, `unit`, `workplace_id`
- **관계**: `opr_product_variants`, `opr_workplaces`와 연결
- **로직**: 월별 생산량 입력 → PCF 계산 시 배출량 분배 기준

##### `opr_material_infos` / `sup_material_infos`
- **역할**: 원재료 사용량 데이터
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `material_name`, `quantity`, `unit`, `supplier_name`
- **관계**: `opr_product_variants`와 연결
- **로직**: 원재료별 탄소배출 계수 적용하여 Scope 3 배출량 계산

##### `opr_input_minerals`
- **역할**: 분쟁광물(3TG) 사용량 데이터
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `mineral_type`, `quantity`, `smelter_name`
- **관계**: `ref_rmi_smelters`와 연결 (RMI 인증 제련소)
- **로직**: 분쟁광물 규제 준수 및 추적성 확보

##### `opr_energy_infos` / `sup_energy_infos`
- **역할**: 에너지 사용량 데이터 (전기, 가스, 연료 등)
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `energy_type`, `usage_amount`, `unit`, `workplace_id`
- **관계**: `opr_workplaces`와 연결
- **로직**: 에너지 타입별 탄소배출 계수 적용하여 Scope 1/2 배출량 계산

##### `opr_transport_infos` / `sup_transport_infos`
- **역할**: 물류/운송 데이터
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `transport_mode`, `distance`, `weight`, `origin`, `destination`
- **관계**: `opr_product_variants`와 연결
- **로직**: 운송 수단별 배출 계수 적용하여 Scope 3 (물류) 배출량 계산

##### `opr_process_activities`
- **역할**: 공정별 활동 데이터 (가공, 조립 등)
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `process_name`, `activity_type`, `quantity`
- **관계**: `opr_product_variants`와 연결
- **로직**: 공정별 배출 계수 적용하여 Scope 1 배출량 계산

##### `opr_monthly_data_states` / `sup_monthly_data_states`
- **역할**: 월별 데이터 제출 상태 추적
- **주요 컬럼**: `project_id`, `product_variant_id` (또는 `supplier_id`), `year_month`, `status`, `submitted_at`, `approved_at`
- **관계**: 프로젝트 및 제품/공급업체와 연결
- **로직**: 
  - `status`: draft → submitted → under_review → approved → rejected
  - 모든 필수 데이터 입력 완료 시 `submitted` 상태로 전환
  - OPR 검토 후 `approved` 시 PCF 계산 가능

##### `sup_data_submissions`
- **역할**: 공급업체 데이터 제출 이력
- **주요 컬럼**: `project_id`, `supplier_id`, `year_month`, `submission_type`, `submitted_at`, `status`
- **관계**: `opr_suppliers`와 연결
- **로직**: 공급업체가 데이터 제출 시 자동 생성, 이력 추적용

##### `sup_submission_status_logs`
- **역할**: 데이터 제출 상태 변경 로그
- **주요 컬럼**: `submission_id`, `from_status`, `to_status`, `changed_by`, `changed_at`, `comment`
- **관계**: `sup_data_submissions`와 연결
- **로직**: 상태 변경 시마다 로그 생성 (감사 추적)

##### `ref_rmi_smelters`
- **역할**: RMI(Responsible Minerals Initiative) 인증 제련소 참조 데이터
- **주요 컬럼**: `smelter_id`, `smelter_name`, `country`, `mineral_type`, `certification_status`
- **관계**: `opr_input_minerals`에서 참조
- **로직**: 분쟁광물 규제 준수 검증

##### `ref_epr_co2e_factors`
- **역할**: 배출 계수(Emission Factor) 참조 데이터
- **주요 컬럼**: `factor_id`, `category`, `item_name`, `co2e_per_unit`, `unit`, `source`, `year`
- **관계**: PCF 계산 시 참조
- **로직**: 에너지/물류/원재료별 CO2e 배출 계수 제공

---

### PCF (탄소발자국 산정)
**6개 테이블** | 탄소배출량 계산 및 결과 저장

#### 계산 흐름
1. **계산 실행**: 프로젝트/제품/기간 지정하여 PCF 계산 시작 (`pcf_calculation_runs`)
2. **제품별 결과**: 제품 변형별 총 배출량 계산 (`pcf_product_results`)
3. **Scope별 배출량**: Scope 1/2/3 세부 배출량 분해 (`pcf_scope_emissions`)
4. **물류 세그먼트**: 운송 구간별 배출량 (`pcf_logistics_segment_results`)
5. **기여도 분석**: 부품/공정별 배출 기여도 (`pcf_result_contributions`)
6. **업스트림 공유**: 상위 공급망에 배출량 공유 (`pcf_upstream_shares`)

#### 핵심 테이블

##### `pcf_calculation_runs`
- **역할**: PCF 계산 실행 이력 및 상태 관리
- **주요 컬럼**: `project_id`, `product_variant_id`, `year_month`, `status`, `started_at`, `completed_at`, `calculation_method`
- **관계**: 프로젝트 및 제품과 연결
- **로직**: 
  - `status`: queued → running → completed → failed
  - 계산 완료 시 `pcf_product_results` 생성

##### `pcf_product_results`
- **역할**: 제품별 최종 PCF 결과
- **주요 컬럼**: `calculation_run_id`, `product_variant_id`, `total_co2e`, `scope1_co2e`, `scope2_co2e`, `scope3_co2e`, `unit`
- **관계**: `pcf_calculation_runs`, `opr_product_variants`와 연결
- **로직**: 
  - Scope 1: 직접 배출 (연료 연소, 공정 배출)
  - Scope 2: 간접 배출 (전기, 스팀)
  - Scope 3: 기타 간접 배출 (원재료, 물류, 업스트림)

##### `pcf_scope_emissions`
- **역할**: Scope별 세부 배출량 분해
- **주요 컬럼**: `product_result_id`, `scope`, `category`, `emission_source`, `co2e_amount`, `activity_data`, `emission_factor`
- **관계**: `pcf_product_results`와 연결
- **로직**: 
  - Scope 1: 연료별, 공정별 배출량
  - Scope 2: 전기, 스팀별 배출량
  - Scope 3: 원재료별, 물류별, 업스트림별 배출량

##### `pcf_logistics_segment_results`
- **역할**: 물류 구간별 배출량 (Scope 3 세부)
- **주요 컬럼**: `product_result_id`, `segment_order`, `origin`, `destination`, `transport_mode`, `distance`, `co2e_amount`
- **관계**: `pcf_product_results`와 연결
- **로직**: 
  - 원재료 조달 → 생산 → 완제품 배송 전 구간 추적
  - 운송 수단별 배출 계수 적용

##### `pcf_result_contributions`
- **역할**: 부품/공정별 배출 기여도 분석
- **주요 컬럼**: `product_result_id`, `contributor_type`, `contributor_id`, `contribution_co2e`, `contribution_ratio`
- **관계**: `pcf_product_results`와 연결
- **로직**: 
  - `contributor_type`: component (부품), process (공정), material (원재료)
  - 배출량 감축 우선순위 결정에 활용

##### `pcf_upstream_shares`
- **역할**: 상위 공급망에 배출량 공유 (Scope 3 업스트림)
- **주요 컬럼**: `product_result_id`, `upstream_supplier_id`, `shared_co2e`, `share_ratio`, `shared_at`
- **관계**: `pcf_product_results`, `opr_suppliers`와 연결
- **로직**: 
  - 하위 공급업체의 배출량을 상위 공급업체/OPR에게 전달
  - 공급망 전체 배출량 가시성 확보

---

### IAM (인증/권한)
**6개 테이블** | 사용자 인증, 프로필, 권한 관리

#### 핵심 테이블

##### `users`
- **역할**: 사용자 계정 (OPR/SUP 공통)
- **주요 컬럼**: `id` (UUID), `email`, `hashed_password`, `is_active`, `is_verified`, `user_type`
- **관계**: `opr_profiles` 또는 `sup_profiles`와 1:1
- **로직**: 
  - `user_type`: opr (운영사), sup (공급업체)
  - 이메일 인증 후 `is_verified=true`

##### `iam_user_oauth_accounts`
- **역할**: OAuth 소셜 로그인 연동 (Google, Microsoft 등)
- **주요 컬럼**: `user_id`, `provider`, `provider_user_id`, `access_token`, `refresh_token`
- **관계**: `users`와 연결
- **로직**: 소셜 로그인 시 자동 계정 생성 또는 기존 계정 연동

##### `opr_profiles`
- **역할**: 운영사 사용자 프로필
- **주요 컬럼**: `user_id`, `organization_id`, `employee_id`, `name`, `department`, `position`, `role`
- **관계**: `users`, `opr_organizations`와 연결
- **로직**: 
  - `role`: admin, manager, member
  - 조직 내 권한 관리

##### `sup_profiles`
- **역할**: 공급업체 사용자 프로필
- **주요 컬럼**: `user_id`, `organization_id`, `name`, `department`, `position`, `role`
- **관계**: `users`, `opr_organizations`와 연결
- **로직**: 
  - `role`: admin, manager, member
  - 공급업체 내 권한 관리

##### `sup_signup_requests`
- **역할**: 공급업체 가입 신청 (초대 없이 자체 가입 시)
- **주요 컬럼**: `organization_id`, `requester_email`, `business_reg_no`, `status`, `requested_at`, `approved_at`
- **관계**: `opr_organizations`와 연결
- **로직**: 
  - `status`: pending → approved → rejected
  - OPR이 승인 시 `sup_profiles` 생성

##### `opr_employee_id_counters`
- **역할**: 조직별 직원 ID 자동 증가 카운터
- **주요 컬럼**: `organization_id`, `last_employee_id`
- **관계**: `opr_organizations`와 연결
- **로직**: 신규 직원 등록 시 자동으로 순번 부여 (예: EMP-001, EMP-002)

---

### Invitation (초대)
**3개 테이블** | 공급업체 초대 및 온보딩

#### 초대 흐름
1. **초대 생성**: OPR이 공급업체에게 초대장 발송 (`inv_invitations`)
2. **이벤트 로깅**: 초대 발송/열람/수락/거절 이벤트 기록 (`inv_invitation_events`)
3. **첨부파일**: 초대장에 계약서 등 첨부 (`inv_invitation_attachments`)
4. **수락 후**: 공급업체 계정 생성 및 공급망 노드 활성화

#### 핵심 테이블

##### `inv_invitations`
- **역할**: 공급업체 초대장
- **주요 컬럼**: `project_id`, `supplier_id`, `inviter_id`, `invitee_email`, `status`, `invited_at`, `accepted_at`, `expired_at`
- **관계**: `opr_projects`, `opr_suppliers`, `users`와 연결
- **로직**: 
  - `status`: pending → sent → viewed → accepted → rejected → expired
  - 초대 수락 시 `sup_profiles` 생성 및 `opr_supply_chain_nodes` 활성화

##### `inv_invitation_events`
- **역할**: 초대 이벤트 로그 (발송, 열람, 수락 등)
- **주요 컬럼**: `invitation_id`, `event_type`, `event_data`, `occurred_at`
- **관계**: `inv_invitations`와 연결
- **로직**: 
  - `event_type`: sent, viewed, accepted, rejected, expired, resent
  - 감사 추적 및 초대 상태 모니터링

##### `inv_invitation_attachments`
- **역할**: 초대장 첨부파일 (계약서, 가이드 등)
- **주요 컬럼**: `invitation_id`, `file_name`, `file_path`, `file_size`, `uploaded_at`
- **관계**: `inv_invitations`와 연결
- **로직**: 초대장 발송 시 필요 문서 첨부

---

### Data Contract (데이터 계약)
**1개 테이블** | 데이터 수집 계약 및 조건

#### 핵심 테이블

##### `dc_contract_revisions`
- **역할**: 데이터 수집 계약서 버전 관리
- **주요 컬럼**: `project_id`, `supplier_id`, `revision_number`, `contract_content`, `effective_from`, `effective_to`, `status`
- **관계**: `opr_projects`, `opr_suppliers`와 연결
- **로직**: 
  - 계약 내용 변경 시 새 버전 생성 (revision_number 증가)
  - `status`: draft → active → expired
  - 계약 기간 내에만 데이터 수집 가능

---

### Notification (알림)
**5개 테이블** | 사용자 알림 및 리마인더

#### 알림 흐름
1. **알림 생성**: 시스템 이벤트 발생 시 자동 생성 (`nt_user_notifications`)
2. **발송 설정**: 사용자별 알림 수신 설정 (`nt_delivery_settings`)
3. **발송 로그**: 이메일/SMS 발송 이력 (`nt_delivery_logs`)
4. **리마인더**: 주기적 알림 (데이터 제출 마감일 등) (`nt_reminder_runs`)
5. **수정 요청**: 데이터 수정 요청 알림 (`sup_modification_requests`)

#### 핵심 테이블

##### `nt_user_notifications`
- **역할**: 사용자별 알림 메시지
- **주요 컬럼**: `user_id`, `notification_type`, `title`, `message`, `link_url`, `is_read`, `created_at`
- **관계**: `users`와 연결
- **로직**: 
  - `notification_type`: invitation, data_request, approval, reminder, system
  - 읽음 처리 시 `is_read=true`

##### `nt_delivery_settings`
- **역할**: 사용자별 알림 수신 설정
- **주요 컬럼**: `user_id`, `notification_type`, `email_enabled`, `sms_enabled`, `push_enabled`
- **관계**: `users`와 연결
- **로직**: 사용자가 알림 타입별로 수신 채널 선택

##### `nt_delivery_logs`
- **역할**: 알림 발송 이력 (이메일, SMS, Push)
- **주요 컬럼**: `notification_id`, `delivery_channel`, `recipient`, `sent_at`, `status`, `error_message`
- **관계**: `nt_user_notifications`와 연결
- **로직**: 
  - `status`: sent, delivered, failed, bounced
  - 발송 실패 시 재시도 로직

##### `nt_reminder_runs`
- **역할**: 주기적 리마인더 실행 이력
- **주요 컬럼**: `reminder_type`, `target_date`, `run_at`, `notification_count`, `status`
- **관계**: 독립 테이블 (배치 작업)
- **로직**: 
  - `reminder_type`: data_submission_due, approval_pending, contract_expiring
  - 매일 자정 배치 실행

##### `sup_modification_requests`
- **역할**: 공급업체 데이터 수정 요청
- **주요 컬럼**: `project_id`, `supplier_id`, `year_month`, `request_reason`, `requested_by`, `status`, `approved_at`
- **관계**: `opr_projects`, `opr_suppliers`, `users`와 연결
- **로직**: 
  - 승인된 데이터 수정 시 OPR 승인 필요
  - `status`: pending → approved → rejected

---

### Meta (시스템 메타)
**3개 테이블** | 세션 관리 및 마이그레이션

#### 핵심 테이블

##### `opr_refresh_sessions` / `sup_refresh_sessions`
- **역할**: JWT Refresh Token 저장 (OPR/SUP 분리)
- **주요 컬럼**: `id` (UUID), `user_id`, `refresh_token`, `expires_at`, `created_at`, `updated_at`
- **관계**: `users`와 연결
- **로직**: 
  - Access Token 만료 시 Refresh Token으로 재발급
  - 보안상 OPR/SUP 세션 테이블 분리

##### `alembic_version`
- **역할**: Alembic 마이그레이션 버전 관리
- **주요 컬럼**: `version_num` (PK)
- **관계**: 독립 테이블
- **로직**: 현재 적용된 마이그레이션 버전 추적

---

## 핵심 비즈니스 로직

### 1. 공급망 온보딩 프로세스

```
[OPR] 프로젝트 생성
  ↓
[OPR] 제품 및 BOM 등록
  ↓
[OPR] 공급업체 초대 (inv_invitations)
  ↓
[SUP] 초대 수락 → 계정 생성 (sup_profiles)
  ↓
[OPR] 공급망 노드 승인 (opr_supply_chain_nodes.status = approved)
  ↓
[OPR] 데이터 수집 요청 (dm_data_requests)
```

### 2. 데이터 수집 및 검증

```
[OPR] 데이터 요청 생성 (dm_data_requests)
  ↓
[SUP] 알림 수신 (nt_user_notifications)
  ↓
[SUP] 데이터 입력 (sup_production_infos, sup_energy_infos, ...)
  ↓
[SUP] 제출 (sup_data_submissions.status = submitted)
  ↓
[OPR] 검토 및 승인 (sup_monthly_data_states.status = approved)
  ↓
[System] PCF 계산 가능 상태
```

### 3. PCF 계산 프로세스

```
[OPR] PCF 계산 실행 (pcf_calculation_runs)
  ↓
[System] 데이터 수집 완료 여부 확인 (monthly_data_states)
  ↓
[System] Scope 1 계산 (에너지, 공정 배출)
  ↓
[System] Scope 2 계산 (전기, 스팀)
  ↓
[System] Scope 3 계산 (원재료, 물류, 업스트림)
  ↓
[System] 결과 저장 (pcf_product_results, pcf_scope_emissions)
  ↓
[System] 업스트림 공유 (pcf_upstream_shares)
  ↓
[OPR] 결과 확인 및 리포트 생성
```

### 4. 데이터 스코프 계층 구조

```
프로젝트 (opr_projects)
  ├─ 제품 (opr_products)
  │   └─ 제품 변형 (opr_product_variants)
  │       ├─ BOM (opr_boms)
  │       └─ 공급망 노드 (opr_supply_chain_nodes)
  │           ├─ Tier 0 (OPR 직접)
  │           ├─ Tier 1 (1차 공급업체)
  │           └─ Tier N (N차 공급업체)
  └─ 데이터 수집
      ├─ 생산 데이터 (production_infos)
      ├─ 에너지 데이터 (energy_infos)
      ├─ 물류 데이터 (transport_infos)
      └─ 원재료 데이터 (material_infos)
```

### 5. 월별 데이터 상태 관리

```
draft (초안)
  ↓ [사용자 입력]
in_progress (작성 중)
  ↓ [필수 항목 완료]
submitted (제출됨)
  ↓ [OPR 검토]
under_review (검토 중)
  ↓ [승인/반려]
approved (승인됨) ← PCF 계산 가능
  or
rejected (반려됨) → 수정 후 재제출
```

### 6. 권한 및 데이터 접근 제어

- **OPR 사용자**: 
  - 자신의 조직(`organization_id`)에 속한 프로젝트만 접근
  - 프로젝트 내 모든 공급업체 데이터 조회 가능
  - 역할(`role`)에 따라 생성/수정/삭제 권한 차등

- **SUP 사용자**: 
  - 자신의 조직(`organization_id`)에 속한 데이터만 접근
  - 초대받은 프로젝트(`project_id`)만 조회 가능
  - 자신이 제출한 데이터만 수정 가능 (승인 전)

### 7. 데이터 무결성 규칙

1. **프로젝트 스코프**: 모든 데이터는 반드시 `project_id` 포함
2. **제품 연관**: 생산/물류/에너지 데이터는 `product_variant_id` 필수
3. **월별 유일성**: 동일 프로젝트/제품/월에 대해 중복 데이터 불가
4. **공급망 트리**: `supply_chain_node_id`는 순환 참조 불가 (부모 노드는 항상 상위 tier)
5. **상태 전이**: 데이터 상태는 정해진 순서대로만 변경 가능 (draft → submitted → approved)

---

## 데이터 흐름도

### 전체 시스템 데이터 흐름

```
┌─────────────────────────────────────────────────────────────────┐
│                         KJ System                                │
│                                                                   │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐  │
│  │   IAM        │      │ Supply Chain │      │ Invitation   │  │
│  │              │─────▶│              │─────▶│              │  │
│  │ - users      │      │ - projects   │      │ - invitations│  │
│  │ - profiles   │      │ - products   │      │ - events     │  │
│  └──────────────┘      │ - suppliers  │      └──────────────┘  │
│                        │ - nodes      │                         │
│                        └──────┬───────┘                         │
│                               │                                  │
│                               ▼                                  │
│                        ┌──────────────┐                         │
│                        │ Data Mgmt    │                         │
│                        │              │                         │
│                        │ - requests   │                         │
│                        │ - production │                         │
│                        │ - energy     │                         │
│                        │ - transport  │                         │
│                        │ - materials  │                         │
│                        └──────┬───────┘                         │
│                               │                                  │
│                               ▼                                  │
│                        ┌──────────────┐                         │
│                        │     PCF      │                         │
│                        │              │                         │
│                        │ - runs       │                         │
│                        │ - results    │                         │
│                        │ - emissions  │                         │
│                        └──────┬───────┘                         │
│                               │                                  │
│                               ▼                                  │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐  │
│  │ Notification │      │Data Contract │      │     Meta     │  │
│  │              │      │              │      │              │  │
│  │ - alerts     │      │ - revisions  │      │ - sessions   │  │
│  │ - reminders  │      └──────────────┘      │ - versions   │  │
│  └──────────────┘                            └──────────────┘  │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

### 도메인 간 주요 관계

1. **IAM → Supply Chain**: 사용자가 프로젝트/공급업체 생성
2. **Supply Chain → Invitation**: 공급업체 초대 발송
3. **Invitation → IAM**: 초대 수락 시 공급업체 계정 생성
4. **Supply Chain → Data Mgmt**: 공급망 구조 기반 데이터 수집
5. **Data Mgmt → PCF**: 수집된 데이터로 탄소배출량 계산
6. **PCF → Supply Chain**: 계산 결과를 공급망에 공유 (upstream_shares)
7. **All Domains → Notification**: 모든 이벤트에 대해 알림 발송
8. **Supply Chain → Data Contract**: 공급업체와 데이터 수집 계약 체결

---

## 주요 설계 패턴

### 1. OPR/SUP 이원화 패턴
- **목적**: 운영사와 공급업체의 데이터 격리 및 독립적 관리
- **구현**: 동일 스키마를 `opr_*`, `sup_*` 테이블로 분리
- **예시**: `opr_production_infos` ↔ `sup_delivered_products`

### 2. 타임스탬프 Mixin
- **목적**: 모든 테이블에 `created_at`, `updated_at` 자동 관리
- **구현**: `TimestampMixin` 클래스 상속
- **적용**: 전체 테이블 (meta 테이블 제외)

### 3. 월별 기간 Mixin
- **목적**: 시계열 데이터의 월 단위 집계
- **구현**: `MonthlyPeriodMixin` 클래스 (`year_month` 컬럼)
- **적용**: 생산/에너지/물류 데이터 테이블

### 4. 데이터 스코프 Mixin
- **목적**: 프로젝트/제품/공급업체 범위 지정
- **구현**: `DataScopeMixin` 클래스 (`project_id`, `product_id`, `supplier_id` FK)
- **적용**: 대부분의 데이터 수집 테이블

### 5. 상태 머신 패턴
- **목적**: 데이터 제출/승인 프로세스 관리
- **구현**: `status` 컬럼 + 상태 전이 로직
- **적용**: `monthly_data_states`, `data_submissions`, `invitations`

### 6. 이벤트 소싱 패턴
- **목적**: 중요 이벤트 이력 추적
- **구현**: `*_events`, `*_logs` 테이블
- **적용**: `inv_invitation_events`, `sup_submission_status_logs`, `nt_delivery_logs`

### 7. 참조 데이터 패턴
- **목적**: 외부 표준 데이터 관리
- **구현**: `ref_*` 테이블 (읽기 전용)
- **적용**: `ref_rmi_smelters`, `ref_epr_co2e_factors`

---

## 테이블 통계

| 도메인 | 테이블 수 | 주요 역할 |
|--------|-----------|-----------|
| Supply Chain | 19 | 공급망 구조, 제품, 공급업체 관리 |
| Data Management | 27 | 생산/물류/에너지 데이터 수집 |
| PCF | 6 | 탄소배출량 계산 및 결과 저장 |
| IAM | 6 | 사용자 인증 및 권한 관리 |
| Invitation | 3 | 공급업체 초대 및 온보딩 |
| Data Contract | 1 | 데이터 수집 계약 관리 |
| Notification | 5 | 알림 및 리마인더 |
| Meta | 3 | 세션 및 마이그레이션 관리 |
| **합계** | **70** | **전체 시스템** |

---

## 참고 자료

- **전체 DBML 스키마**: `erd_full_grouped.dbml` (dbdiagram.io에 붙여넣기)
- **시스템 개요 문서**: `SYSTEM_OVERVIEW.md`
- **도메인별 상세 DBML**: `domains/*.dbml`
- **ERD 생성 스크립트**: `dump_full_grouped_dbml.py`

---

**작성일**: 2026-04-09  
**버전**: 1.0  
**작성자**: KJ System Documentation
