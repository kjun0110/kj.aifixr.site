# PCF (`kj/aifixr/apps/pcf`) 구현 요약

## 협력사 제품 플로우: 저장 → PCF 산정 → 전송 (직상위 열람)

제품 UX·용어는 **「저장」** 과 **「전송」** 두 단계만 둔다. **「제출」을 전송과 별도 단계로 두지 않는다.**

| 단계 | 의미 |
|------|------|
| **저장** (`data_mgmt` 등) | 밸리데이션 룰(레드) 통과 후에만 저장; 이상치(노랑)만 있으면 **저장은 되나 이상치 검증 미완** → 확인·재저장 후 **이상치 검증 완료**가 **PCF 산정 직전 저장 완료 상태**. 직상위는 여전히 **열람 불가**. |
| **PCF 산정** (`runs/execute` 등) | 위에서 저장된 입력을 바탕으로 산정·결과 적재. |
| **전송** (`/transfer/share`, `pcf_upstream_shares`) | 산정 **이후** 전송 시, **산정 내역 + 산정에 사용한 입력 데이터 전체**가 **프로젝트·제품·세부제품·해당 연·월** 스코프로 **직상위 차사에게 열람 가능**해지는 것. 즉 직상위 공개 = 전송 한 번으로 묶인다. |

구현·DB 레거시: `SupDataSubmission` 의 `submitted` 등 이름이 남아 있을 수 있으나, **제품 관점에서 “직상위가 본다”는 시점은 전송 완료와 맞춘다** (별도 ‘제출’ 버튼/단계 없음).

### 역할: 누가 전송하나

- **협력사(SUP)만** `GET/POST /transfer/*` (`require_pcf_supplier`).  
- **원청(OPR·ESG)** 은 직상위로 올릴 대상이 없어 **PCF 전송 없음** — 배치 산정·열람·준비도 조회 등.

## 권한

- **원청**: `opr_profiles.department = esg` 만 PCF API 사용 가능 (**구매 `purchase` 제외**).
- **협력사**: `user_type=sup` + `supplier_id` 있음.

인증: `X-Actor-User-Id` → `invitation.v1.routers.invitation_deps.get_invitation_actor` 와 동일.

## API (`/api/pcf`, 게이트웨이 프리픽스는 `main.py` 기준)

| Method | Path | 설명 |
|--------|------|------|
| GET | `/bom-preview?product_variant_id=` | 제품 변형·BOM 코드·공급망 노드 트리(플랫) |
| GET | `/readiness/opr` | 원청: 1차 노드 **원청 전송**(`pcf_upstream_shares` SHARED·parent NULL) 전부 → 산정 가능 |
| GET | `/readiness/supplier` | 협력사: 자사 **`sup_monthly_data_states` after_outlier** + 하위 **`pcf_upstream_shares` SHARED** |
| POST | `/runs/execute/opr` | 원청 배치 산정 (`run_kind=batch`) |
| POST | `/runs/execute/supplier` | 협력사 노드 롤업 (`run_kind=node_rollup`) |
| GET | `/runs` | 이력 (협력사는 `product_variant_id` 필수) |
| GET | `/runs/export` | 이력 엑셀 |
| GET | `/transfer/readiness` | 협력사: 상위 전송 전 체크리스트 |
| POST | `/transfer/share` | 전송: `pcf_upstream_shares` SHARED — 직상위가 해당 월 **입력+산정** 열람 |

## 비즈니스 규칙 (요약)

1. **원청 ESG 산정**: 해당 세부제품의 **모든 1차 노드**가 해당 연·월 **원청으로 전송 완료**(`PcfUpstreamShare` SHARED, `parent_supply_chain_node_id` NULL). 응답 필드: `tier1_transfer_complete_count`, `all_tier1_transferred_to_opr`.
2. **협력사 산정**: 자사 **`sup_monthly_data_states.outlier_review_phase == after_outlier`** + **각 직접 하위 노드**의 해당 연·월 `PcfUpstreamShare` 가 `shared`. 하위가 없으면 자사 입력 준비만으로 실행 가능. 응답: `own_pcf_input_ready`, `all_children_shared`.
3. **전송(`transfer/share`)**: 자사 쪽 준비도 + 하위 전부 shared + **해당 연·월 PCF 결과(총배출 있음)** 를 만족할 때 허용. 전송 시 직상위는 **입력+산정**을 묶어 열람.

## 산정 수치

현재 **플레이스홀더** 공식(추후 실제 LCA 엔진·BOM 매칭으로 교체).

## DB

- 모델: `v1/models/bases/` (`PcfCalculationRun`, `PcfProductResult`, `PcfUpstreamShare`, …).
- `pcf_calculation_runs.product_variant_id`: 마이그레이션 `c3d4e5f6a1b2`·`g2h3i4j5k6l7` (기존 DB는 컬럼/테이블 리네임 마이그레이션 참고).

## 폴더

- `v1/routers/` — `pcf_router.py`, `pcf_guards.py`
- `v1/hub/repositories/pcf_repository.py`, `v1/hub/orchestrators/pcf_orchestrator.py`
- `v1/spokes/services/pcf_excel_export.py`
- `v1/models/transfers/pcf_api.py`
