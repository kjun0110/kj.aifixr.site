# 데이터 관리 API

**대상 사용자**: 원청(OPR: 구매팀/ESG팀) + 협력사(SUP).  
**UI 맥락**: 데이터 관리 화면(원청 1~4번, 협력사 5~8번) 기준으로, 조회/상세/저장 흐름을 API로 정의한다.

### 운영 플로우 (제품 정의): 저장 → PCF → 전송

- **저장(본 앱)**: 아래 **검증(레드) → 이상치(노랑)** 순서. **직상위 차사는 아직 열람 불가.**
- **전송(PCF 앱 `transfer/share`)**: PCF 산정 **이후** 버튼/요청으로, **산정 결과 + 산정에 쓴 입력 전체**가 **프로젝트·제품·세부제품·해당 월** 기준으로 **직상위 차사 열람**에 열림.  
- **「제출」은 전송과 다른 단계로 두지 않는다.** 직상위에 공개되는 행위는 **전송** 하나로 정의.

### 저장 시: 밸리데이션 룰 vs 이상치 검증

| 구분 | 결과 | DB 저장 | 의미 |
|------|------|---------|------|
| **밸리데이션 룰(레드)** | 위반 | **안 됨** | 규칙 통과 전까지 저장 불가. |
| **이상치 검증(노랑)** — 걸림 있음, 확인 전 | 경고 | **됨** | 데이터는 들어갔으나 **이상치 검증은 아직 끝나지 않은 상태**. |
| **이상치 없음** 또는 **경고 확인 후 재저장 등으로 이상치 검증 완료** | — | **됨** | **이상치 검증이 끝난 상태** = **PCF 산정 직전의 저장 완료 상태** (이후 PCF 산정 가능한 입력 준비됨). |

구현 참고: 원청 공정활동 저장은 `outlier_review_phase`(`none` / `before_outlier` / `after_outlier`)와 `confirm_outlier_ack` 로 위와 대응. 협력사 `PUT .../save` 는 **현재 레드(밸리데이션)만** 적용 — 이상치 단계는 동일 정책으로 확장 가능.

### 알림 연동 (현재 미연결)

- 제품 기준으로는 **전송 완료 시점**에 상위 알림을 거는 것이 플로우와 맞다.  
- 코드에는 `on_sup_submission_submitted` 등 **이름이 submission 쪽에 남아 있으나**, **`transfer/share` 성공 직후(또는 그에 맞춘 상태 동기화 후) 호출**하도록 연결하는 편이 제품과 일치한다. 현재는 **미연결**.

---

## 1. 목적

| 구분 | 설명 |
|------|------|
| **무엇을** | 프로젝트·제품·세부제품(BOM)·월 단위로 데이터 관리 조회/입력/저장을 수행한다. |
| **원청(OPR)** | 구매팀은 열람 중심, ESG(PCF 관점)는 공정활동 데이터 입력/저장 가능. |
| **협력사(SUP)** | 프로젝트 카드 진입, 월별 트리 조회, 상세 입력/**저장**(전송은 PCF 산정 후 `pcf` 앱). |
| **무엇이 아님** | 보고서 내보내기 자동작성, 하위 협력사 알림 발송, **PCF 상위 공유(`transfer/share`)** 는 `pcf` 앱. |
| **데이터 출처** | 프로젝트/제품/세부제품/BOM/공급망 노드는 `supply_chain`의 `opr_*` 마스터 기반. |
| **우리가 쓰는 테이블** | `opr_process_activities`, `sup_*`, `sup_data_submissions`, `opr_monthly_data_states` 등. |

---

## 2. 요청 흐름 (아키텍처)

```
[프론트]
   → HTTPS 게이트웨이 (예: api.aifixr.site)
        → Spring Cloud Gateway: Path=/api/data-mgmt/**
        → KJ FastAPI :8000 (동일 경로 유지)
   → FastAPI 라우터
      - v1/routers/opr/opr_data_mgmt_router.py
      - v1/routers/sup/sup_data_mgmt_router.py
   → 오케스트레이터
      - v1/hub/orchestrators/opr_data_mgmt_orchestrator.py
      - v1/hub/orchestrators/sup_data_mgmt_orchestrator.py
   → 서비스(spokes)
      - v1/spokes/services/opr_data_mgmt_*.py
      - v1/spokes/services/sup_data_mgmt_*.py
   → 리포지토리(hub)
      - v1/hub/repositories/opr_data_mgmt_repository.py
      - v1/hub/repositories/sup_data_mgmt_repository.py
   → transfers
      - v1/models/transfers/opr_data_mgmt.py
      - v1/models/transfers/sup_data_mgmt.py
   → DB
      - supply_chain opr_* + data_mgmt opr_* / sup_*
```

앱 마운트: `kj/main.py` 에서 `prefix="/api/data-mgmt"` 로 등록.

---

## 3. Base URL

| 환경 | Base URL | 비고 |
|------|----------|------|
| 운영(권장) | `https://{API도메인}/api/data-mgmt` | 프론트는 게이트웨이 도메인 기준 |
| KJ 직접 | `http://{KJ호스트}:8000/api/data-mgmt` | 로컬/내부 테스트 |

아래 경로는 Base URL 뒤에 이어 붙인다.

---

## 4. OPR API (원청)

### 4.1 조회/다운로드

| 화면 동작 | 메서드 | 경로 | 설명 |
|-----------|--------|------|------|
| 조회(1/4번) | `POST` | `/opr/query` | 세부제품별 탭 구성용 조회 결과 |
| CSV 다운로드 | `POST` | `/opr/export/csv` | 조회 조건 기준 전체 평탄화 CSV |
| XLSX 다운로드 | `POST` | `/opr/export/xlsx` | 조회 조건 기준 전체 평탄화 XLSX |
| BOM+프로젝트기간 | `GET` | `/opr/product-variants/{product_variant_id}/bom-period` | 제품 변형 선택 시 자동 표시용 |

### 4.2 월별 상세/저장

| 화면 동작 | 메서드 | 경로 | 설명 |
|-----------|--------|------|------|
| 월별 요약 테이블 | `GET` | `/opr/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/overview` | Tier 0 + 하위 노드 상태 |
| 공정활동 조회 | `GET` | `/opr/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/process-activities` | `team`에 따라 readonly 플래그 |
| 공정활동 저장 | `PUT` | `/opr/product-variants/{product_variant_id}/months/{reporting_year}/{reporting_month}/process-activities` | 검증/이상치 단계 반영 저장 |

쿼리 파라미터:
- `team=purchase|esg|pcf`
- `purchase`: 조회는 가능, 저장은 `403`.
- `esg` 또는 `pcf`: 저장 가능.

---

## 5. OPR 화면 규칙 반영

### 5.1 세부제품 미선택 (1번 화면)
- 조회 스코프: `cust_branch_id`(한 지사) **또는** `opr_customer_id`(고객사 소속 모든 지사) **중 하나만** 본문에 넣는다.
- `product_variant_id` 미지정 시 `period_start`, `period_end` 필수.
- 프로젝트 기간과 사용자 기간의 교집합 월만 유효. `opr_customer_id`인 경우 지사별로 교집합을 구한 뒤 결과 행을 합친다.
- 응답 `product_variants` 각 항목에 `cust_branch_id`, `project_id`가 포함되며, 월별 `overview` 호출 시 해당 지사 기준으로 쿼리한다.

### 5.2 세부제품 선택 (4번 화면)
- BOM은 `/bom-period`로 자동 채움.
- 월 선택(`selected_months`)은 `[[연,월], ...]` 형식.
- 기간 직접 선택 대신 프로젝트 기간 기반으로 월 필터 가능.

### 5.3 저장 검증/상태
- **레드 플래그(validation 실패)**: DB 저장 안 함.
- **옐로 경고(outlier)**: 현재 스텁(향후 전용 모듈 교체).
- 월 상태는 `opr_monthly_data_states.outlier_review_phase` 로 관리:
  - `none`
  - `before_outlier`
  - `after_outlier`

---

## 6. SUP API (협력사)

### 6.1 프로젝트 진입/트리

| 화면 동작 | 메서드 | 경로 | 설명 |
|-----------|--------|------|------|
| 프로젝트 카드(5번) | `GET` | `/sup/suppliers/{supplier_id}/project-cards` | 공급망 노드 기준 카드 목록 |
| 진입 컨텍스트(6번) | `GET` | `/sup/projects/{project_id}/products/{product_id}/context` | `supplier_id` 쿼리로 차수 확인 |
| 월별 트리(7번) | `POST` | `/sup/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/supply-chain/tree` | 해당 월 트리 조회 |
| 하위 요청(알림 연계) | `POST` | `/sup/request-lower-tier` | 현재는 accepted 응답만, 알림은 타 앱 |

### 6.2 상세/저장 (8번)

| 화면 동작 | 메서드 | 경로 | 설명 |
|-----------|--------|------|------|
| 상세 조회 | `GET` | `/sup/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/detail` | 기업/조직 식별 정보 등 열람 |
| 저장 | `PUT` | `/sup/projects/{project_id}/products/{product_id}/suppliers/{supplier_id}/months/{reporting_year}/{reporting_month}/save` | 납품/활동 데이터 저장(검증만) |

저장 규칙:
- 기업/조직/사업장/담당자 정보는 읽기 중심(프로필 관리 연계 전제).
- 납품 제품/활동 데이터는 저장 가능.
- 상위 전송 확정은 본 API 미포함(PCF 단계에서 처리 예정).

---

## 7. HTTP 오류 요약

| 코드 | 예시 상황 |
|------|-----------|
| `400` | 필수 기간 누락, 프로젝트 기간과 교집합 없음, 잘못된 team 값 |
| `403` | `team=purchase` 로 OPR 저장 시도 |
| `404` | branch/project/product/product_variant/supplier/node 미존재 또는 스코프 불일치 |
| `409` | (현재 data_mgmt에는 명시적 중복 충돌 미사용, 추후 제출 상태 확정 시 확장 가능) |

---

## 8. 코드 위치 (구현 맵)

| 역할 | 경로 |
|------|------|
| OPR 라우터 | `v1/routers/opr/opr_data_mgmt_router.py` |
| SUP 라우터 | `v1/routers/sup/sup_data_mgmt_router.py` |
| 오케스트레이터 | `v1/hub/orchestrators/*.py` |
| 서비스 | `v1/spokes/services/*data_mgmt*.py` |
| 리포지토리 | `v1/hub/repositories/*data_mgmt*.py` |
| DTO(transfers) | `v1/models/transfers/*.py` |
| ORM(bases) | `v1/models/bases/*.py` |
| enum | `v1/models/enums/*.py` |

---

## 9. 인증·권한 (현재/권장)

- 현재 라우터 자체는 인증 의존성 미적용(연동 우선).
- 권장:
  - 게이트웨이에서 `OPR`/`SUP` 주체 필터
  - OPR 내 `purchase`/`esg` 팀 클레임 검사
  - KJ에서도 `Depends`로 2차 검사(우회 방지)

---

## 10. 연관 기능

| 기능 | 참고 |
|------|------|
| 프로젝트/공급망 | `apps/supply_chain/PROJECT_SUPPLY_CHAIN_API.md` |
| 초대·노드 승인 | `apps/invitation/` |
| 회원가입/인증 | `apps/iam/` |
| 알림 | `apps/notification/` |
| PCF 전송/산정 | `apps/pcf/` |

---

## 11. 변경 이력 메모

- 본 문서는 현재 구현된 `data_mgmt` API 기준이다.
- 이상치 검정/보고서/알림/상위 전송 확정 로직은 후속 기능과 함께 업데이트 필요.
