# AIFIXR 앱 도메인 · 스키마 통합 정리

`kj/aifixr/apps` 하위 모델·테이블·흐름을 한곳에 모은 문서입니다.  
세부 컬럼 타입·NULL은 각 앱 `v1/models/bases/README.md` 를 참고하세요.

---

## 1. 비즈니스 맥락 (요약)

| 영역 | 내용 |
|------|------|
| **원청(OPR)** | 고객사·지사·프로젝트·제품·세부제품·BOM·협력사 마스터를 관리. 공급망 노드 트리는 **세부제품 단위**. |
| **협력사(SUP)** | 단일 `users` 로 로그인 후 `user_type`·프로필로 OPR/SUP 구분. 협력사는 **프로젝트 선택** 시 해당 프로젝트·공급망 노드 맥락에서 동작. |
| **초대** | 프로젝트·제품·세부제품 + **누구 밑인지(`parent_supply_chain_node_id`)** 로 하위 차사 초대. 링크는 `public_token`. 데이터 계약 개정(`dc_contract_revisions`) 연동. |
| **가입·승인** | 초대 링크 → 계약 동의·가입 폼 제출 시 **`users`(협력사) 즉시 생성** + `sup_signup_requests`로 **프로젝트 진입 요청**. 승인 시 **`sup_profiles`** + **`opr_supply_chain_nodes`** 연결. 반려 시 계정은 유지, 해당 초대 스코프 프로필·노드 없음(프로젝트/제품 탭 미표시). |
| **체인·가시성** | 같은 세부제품이라도 **1차 노드가 여러 개**일 수 있음. **내 노드의 서브트리(자손만)** 만 “내가 초대한 하위”; **동일 차수 다른 협력사**의 서브트리는 부모가 달라 **데이터/PCF/알림에서 격리**. |
| **월별 데이터** | 협력사가 월별로 입력·검증 후 전송. **전송·수정요청·승인**은 `sup_data_submissions` + `sup_submission_status_logs` 로 관리(레드/옐로 플래그 등은 앱 로직·추후 확장). |
| **PCF** | 리프는 자기 데이터만, 상위는 **자기 + 하위(전송된 데이터)** 로 롤업. `pcf_calculation_runs`(배치/노드 단위), `pcf_product_results`, `pcf_result_contributions`, `pcf_upstream_shares`(공유·전달). |
| **알림** | 가입 제출/승인 브로드캐스트, **월별 최초 전송 시 상위 차사 전원** 등 → `nt_user_notifications`. 수신자는 **공급망 트리를 위로 타고** `sup_profiles`·`users` 로 해석. |
| **데이터 계약** | 법적 문서 버전은 `data_contract` 앱에서 개정 단위로 관리. 가입 시 동의 시각·개정 ID는 `sup_signup_requests` 등에 연결. |

---

## 2. 테이블·파일 네이밍 규칙

| 접두/구분 | 의미 | 예시 |
|-----------|------|------|
| **`opr_`** | 원청 마스터·원천 연동 데이터 | `opr_projects`, `opr_supply_chain_nodes` |
| **`sup_`** | 협력사 측 데이터·가입 | `sup_profiles`, `sup_data_submissions` |
| **`inv_`** | 초대 | `inv_invitations` |
| **`dc_`** | 데이터 계약 | `dc_contract_revisions` |
| **`nt_`** | 알림 | `nt_user_notifications` |
| **`pcf_`** | PCF 산정·결과 | `pcf_product_results` |
| **공통** | OPR/SUP 공통 | `users` |

`supply_chain` 은 Python 모듈명도 `opr_*.py` 와 테이블명을 맞춤.

---

## 3. 앱별 역할

| 앱 | 역할 |
|----|------|
| **supply_chain** | 고객사→지사→프로젝트→제품→세부제품·BOM·협력사·**공급망 노드 트리** |
| **iam** | 로그인 사용자(`login_id`), 원청/협력 프로필, 가입 신청·계약 동의 |
| **invitation** | 초대 마스터·첨부·이벤트 로그, 세부제품·부모 노드 스코프 |
| **data_contract** | 계약 문서 개정 버전 |
| **data_mgmt** | 월별 제출 단위, OPR 템플릿·협력사 입력(공장·조직·활동 등) |
| **pcf** | 산정 실행·제품별 결과·기여 분해·상류 공유 |
| **notification** | 사용자 단위 인앱 알림 |

---

## 4. 테이블 목록 (앱별)

### 4.1 supply_chain (`opr_*`)

| 테이블 | 설명 |
|--------|------|
| `opr_organizations` | 법인/조직 마스터 (전역 고유 `code`) |
| `opr_organization_profiles` | 법인 **1:1** 전역 메타(사업자번호·주소·대표·DUNS 등). 협력사 포털·가입 승인의 단일 원천. |
| `opr_customers` | 고객사 (`organization_id` → 법인) |
| `opr_cust_branches` | 고객사 세부 지사 |
| `opr_projects` | 프로젝트 |
| `opr_products` | 제품 |
| `opr_product_variants` | 제품 변형 (공급망·BOM 단위, 구 세부제품) |
| `opr_boms` | BOM (세부제품 1:1) |
| `opr_suppliers` | 협력사 마스터 (제품별 구분, `organization_id` → 법인) |
| `opr_supply_chain_nodes` | 세부제품별 트리 노드: `supply_chain_node_id`(부모), `tier`, `status`, **`invitation_id`** |

### 4.2 iam

| 테이블 | 설명 |
|--------|------|
| `users` | 공통 로그인 (`login_id`, `user_type` 등) |
| `opr_profiles` | 원청 사용자 확장 |
| `sup_profiles` | 협력사 사용자 확장 (project_id, supplier_id) |
| `sup_signup_requests` | 가입 신청, `invitation_id`, `data_contract_revision_id`, 동의 시각 등 |

### 4.3 invitation (`inv_*`)

| 테이블 | 설명 |
|--------|------|
| `inv_invitations` | 초대 1건: project/product/product_variant, `parent_supply_chain_node_id`, `inviter_user_id`, `public_token`, 계약 개정 FK |
| `inv_invitation_attachments` | 초대 첨부(PDF 등) |
| `inv_invitation_events` | 초대 라이프사이클 감사 |

### 4.4 data_contract (`dc_*`)

| 테이블 | 설명 |
|--------|------|
| `dc_contract_revisions` | 계약 버전·유효일·문서 키·현행 여부 |

### 4.5 data_mgmt

**OPR 쪽 (템플릿·마스터 성격)**

| 테이블 | 설명 |
|--------|------|
| `opr_workplaces` | 사업장 |
| `opr_company_orgs` | 조직 |
| `opr_contacts` | 담당자 |
| `opr_materials` | 자재 |
| `opr_equipments` | 설비 |
| `opr_process_activities` | 공정 활동 |

**협력사 측 + 월별 제출**

| 테이블 | 설명 |
|--------|------|
| `sup_data_submissions` | **월별 전송 단위** (프로젝트·제품·협력사·년월·상태) |
| `sup_submission_status_logs` | 제출 상태 변경 이력 |
| `sup_workplaces` | 협력사 사업장 |
| `sup_company_orgs` | 협력사 조직 |
| `sup_contacts` | 협력사 담당자 |
| `sup_delivered_products` | 납품 제품 |
| `sup_material_infos` | 자재 정보 |
| `sup_energy_infos` | 에너지 정보 |
| `sup_transport_infos` | 운송 정보 |

### 4.6 pcf

| 테이블 | 설명 |
|--------|------|
| `pcf_calculation_runs` | 산정 배치/노드 롤업 (`run_kind`, `subject_supply_chain_node_id` 등) |
| `pcf_product_results` | 제품(·엔티티)별 PCF 스냅샷 |
| `pcf_result_contributions` | 결과 기여 분해 |
| `pcf_upstream_shares` | 상류 데이터/결과 공유·전달 상태 |

### 4.7 notification (`nt_*`)

| 테이블 | 설명 |
|--------|------|
| `nt_user_notifications` | 수신자별 알림 (타입·제목·본문·읽음, 초대/가입/제출 FK 선택) |

---

## 5. 열거형 (Enums) 요약

| 앱 | Enum (개념) |
|----|-------------|
| **supply_chain** | `SupplyChainNodeStatus`, `PartnerTier` |
| **iam** | `IamUserType`, `IamOprDepartment`, `IamSignupRequestStatus` |
| **data_mgmt** | `DataOwnerType`, `OprTeam`, `SupSubmissionStatus`, `SupSubmissionActorType`, `ReportingMonth`, `InputEnergyType`, `InputEnergyResourceCategory`, `TransportType`, `TransportMeans` (에너지·수송 표준 단위 매핑) |
| **invitation** | `InvitationStatus`, `InvitationChannel`, `InvitationPurpose`, `InvitationEventType` |
| **pcf** | `PcfCalcRunKind`, `PcfCalcRunStatus`, `PcfRunStatus`, `PcfShareStatus`, `PcfContributionSource` |
| **notification** | `NotificationType` |

DB에는 주로 `varchar` 로 저장.

---

## 6. 핵심 흐름 (구현 시 체크리스트)

1. **1차 공급망 반영**  
   원천 또는 UI에서 `opr_supply_chain_nodes` (tier=1, parent NULL) 생성 가능.

2. **하위 차사 초대**  
   `inv_invitations` 에 `product_variant_id` + `parent_supply_chain_node_id`(초대하는 쪽 노드) + `inviter_user_id` 저장, 링크에 `public_token`.

3. **가입 승인(프로젝트 진입 승인)**  
   가입 폼 제출 시점에 이미 `users` 행이 있음. `sup_signup_requests` **승인** 시 `sup_profiles` 생성 + `opr_supply_chain_nodes` 행 추가:  
   `supply_chain_node_id` = 초대의 `parent_supply_chain_node_id`,  
   `invitation_id` = 해당 초대 id,  
   `supplier_id`·`tier` 등 앱 규칙에 맞게 설정.  
   **승인 순서**: 동일 `inviter_user_id`·동일 `product_variant_id`·동일 `parent_supply_chain_node_id`(1차면 둘 다 NULL) 슬롯에서 `PENDING_APPROVAL`은 **`sup_signup_requests.id` 오름차순**으로만 승인 가능(먼저 대기한 건부터). 반려는 순서 제한 없음.

4. **데이터·PCF 가시성**  
   조회 시 **현재 사용자의 공급망 노드**를 기준으로 **자손 노드만** 포함 (동일 세부제품의 다른 1차 가지 제외).

5. **월별 전송**  
   `sup_data_submissions` 상태 전이 + 로그; 상위 알림은 `NotificationType` 중 월별 최초 전송 등.

6. **PCF 롤업**  
   하위 전송·공유 완료 후 `pcf_calculation_runs` 실행 → `pcf_product_results` / `pcf_result_contributions` / 필요 시 `pcf_upstream_shares`.

---

## 7. 문서·코드 위치

| 앱 | 상세 README·모델 |
|----|------------------|
| supply_chain | `supply_chain/v1/models/bases/README.md`, `enums/README.md` |
| iam | `iam/v1/models/bases/README.md` |
| invitation | `invitation/v1/models/bases/README.md` |
| data_contract | `data_contract/v1/models/bases/README.md` |
| data_mgmt | `data_mgmt/v1/models/bases/README.md` |
| pcf | `pcf/v1/models/bases/README.md`, `pcf/v1/models/enums/README.md` |
| notification | `notification/v1/models/bases/README.md` |

---

## 8. 아직 스키마 밖·후속 작업 예시

- 이상치(레드/옐로) 규칙 테이블·전용 플래그 (요청 시 별도 설계).
- 초대 링크 PIN/고정 IP 등 (현 단계에서는 `public_token` 중심).
- Alembic 마이그레이션은 로컬/배포 파이프라인에서 생성·적용.

---

*마지막 정리일: 도메인·스키마 통합 문서 초안 기준.*
