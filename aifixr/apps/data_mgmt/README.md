# 데이터 관리 (`data_mgmt`)

원청(OPR)과 협력사(SUP) 흐름을 **폴더·파일명으로 분리**했습니다.

## 구조

| 구분 | 경로 |
|------|------|
| 원청 라우터 | `v1/routers/opr/opr_data_mgmt_router.py` |
| 협력사 라우터 | `v1/routers/sup/sup_data_mgmt_router.py` |
| 오케스트레이터 | `v1/hub/orchestrators/opr_data_mgmt_orchestrator.py`, `sup_data_mgmt_orchestrator.py` |
| 리포지토리 | `v1/hub/repositories/opr_data_mgmt_repository.py`, `sup_data_mgmt_repository.py` |
| 규칙 서비스 | `v1/spokes/services/opr_data_mgmt_*.py`, `sup_data_mgmt_*.py` |
| DTO | `v1/models/transfers/` |
| DB 모델 | `v1/models/bases/` |

## API 마운트

- `GET /api/data-mgmt/...` — `kj/main.py`에서 `data_mgmt_router` 등록.

## 원청 요약

- `POST /api/data-mgmt/opr/query` — 조회. 스코프는 **`cust_branch_id`(단일 지사)** 또는 **`opr_customer_id`(고객사 전체 지사 합산)** 중 하나만 지정. 세부제품 미선택 시 `period_start`·`period_end` 필수. 응답의 각 `product_variants` 항목에 해당 행의 `cust_branch_id`·`project_id`가 포함됨.
- `POST /api/data-mgmt/opr/export/csv`, `POST .../export/xlsx` — 조회와 동일 본문으로 **전체 평탄화** 내보내기.
- `GET .../process-activities?team=purchase|esg` — 구매는 열람, `team=esg`(또는 `pcf`)는 편집 가능 플래그.
- `PUT .../process-activities?team=esg` — 저장: **레드 실패 시 저장 안 됨**; **옐로(이상치)만 있으면 저장은 되나 검증 미완** → 확인 후 재저장 시 **PCF 산정 전 저장 완료**(`after_outlier`). `opr_monthly_data_states`.

## 협력사 요약

- `GET /api/data-mgmt/sup/suppliers/{id}/project-cards` — 카드 목록(공급망 노드 기준).
- `POST .../supply-chain/tree` — 기간·세부제품 옵션 포함 트리.
- `PUT .../save` — 납품·활동 **저장**: 현재 **밸리데이션(레드)만**(실패 시 미저장). 이상치(노랑) 단계는 원청과 동일 정책으로 확장 예정. **직상위 열람**은 PCF 산정 후 **전송**.

### 용어 (제품)

**저장** → **PCF 산정** → **전송**. 제품에는 **제출**을 전송과 따로 두지 않음; 전송으로 직상위가 입력·산정을 본다.  
**알림**: 이상적으로 **전송 완료**에 연결; `on_sup_submission_submitted` 는 이름 레거시·**아직 미연결**.

## 의존성

- XLSX: `openpyxl` (`requirements.txt`에 추가됨).

## DB

- `opr_monthly_data_states` — 월 단위 이상치 검정 단계 메타. Alembic `create_all` 또는 마이그레이션으로 반영하세요.
