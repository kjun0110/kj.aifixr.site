# 프로젝트 / 공급망 관리 API

**대상 사용자**: 원청(OPR) 구매팀만.  
**UI 맥락**: 원청 프론트 레포 **`opr.aifixr.sitetest`** 등에서 **고객사 → 지사 → 프로젝트 → 제품 → 세부제품(BOM 단위)** 을 고른 뒤, **해당 제품에 SRM으로 묶인 1차 협력사만** 골라 공급망 노드로 추가하는 **1번 화면**에 대응한다.

---

## 1. 목적

| 구분 | 설명 |
|------|------|
| **무엇을** | 원청이 프로젝트·제품·세부제품(BOM) 맥락에서 **1차 협력사를 공급망 구조에 등록**한다. |
| **무엇이 아님** | 2·3차 협력사를 이 화면에서 직접 추가하지 않는다(하위 차사의 초대·회원가입·승인 후 반영). |
| **데이터 출처** | 고객사·지사·프로젝트·제품·세부제품·BOM·제품별 협력사 목록은 **원천(SRM 등)에서 인터페이스된 `opr_*` 마스터**로 가정한다. |
| **우리가 쓰는 테이블** | 공급망 **노드**는 `opr_supply_chain_nodes`에만 쓴다(상태·트리 관계). |

자세한 테이블 정의·관계는 **`v1/models/bases/README.md`** 를 기준으로 한다.

---

## 2. 요청 흐름 (아키텍처)

```
[프론트]
   → HTTPS 게이트웨이 (예: api.aifixr.site)
        → Spring Cloud Gateway: Path=/api/supply-chain/**
        → KJ FastAPI :8000 (동일 경로 유지)
   → FastAPI 라우터  v1/routers/project_supply_chain.py
   → 오케스트레이터 v1/hub/orchestrators/project_supply_chain_orchestrator.py
   → 서비스        v1/spokes/services/project_supply_chain_service.py  (규칙)
   → 리포지토리    v1/hub/repositories/project_supply_chain_repository.py (CRUD/조회)
   → transfers     v1/models/transfers/project_supply_chain.py (요청·응답 DTO)
   → DB            opr_* 마스터 + opr_supply_chain_nodes
```

- **게이트웨이 문서**: 저장소 `api.aifixr.site/gateway/FRONTEND_API.md` 의 `/api/supply-chain` 절.  
- **게이트웨이 설정**: **`KJ_SERVICE_URI`** (KJ FastAPI 호스트:포트 한 곳이면 됨).

---

## 3. Base URL

| 환경 | Base URL | 비고 |
|------|----------|------|
| 운영(권장) | `https://{API도메인}/api/supply-chain/project-supply-chain` | 프론트는 **게이트웨이 도메인**만 알면 됨. |
| KJ 직접 | `http://{KJ호스트}:8000/api/supply-chain/project-supply-chain` | 로컬·내부 테스트용. |

아래 표의 **경로**는 Base URL 뒤에 이어 붙인다.

---

## 4. API 엔드포인트

### 4.1 화면 플로우와 대응 (조회)

화면에서 **위에서 아래로** 고르는 순서와 API 호출 순서를 맞추면 된다.

| 순서 | 화면 동작 | 메서드 | 경로 | 설명 |
|:----:|-----------|--------|------|------|
| 1 | 고객사 드롭다운 | `GET` | `/customers` | `opr_customers` 목록 (응답에 `organization`: `id`/`code`/`name`) |
| 2 | 지사 드롭다운 | `GET` | `/customers/{customer_id}/branches` | 해당 고객사의 `opr_cust_branches` |
| 3 | 조회 후 프로젝트 메타 | `GET` | `/branches/{branch_id}/project` | 지사당 프로젝트 1건 (`opr_projects.cust_branch_id` UNIQUE) |
| 4 | 제품 탭/선택 | `GET` | `/projects/{project_id}/products` | `opr_products` |
| 5 | 제품 변형(BOM 단위) 선택 | `GET` | `/projects/{project_id}/products/{product_id}/product-variants` | `opr_product_variants` |
| 6 | BOM 자동 표시 | `GET` | `/projects/{project_id}/product-variants/{product_variant_id}/bom` | 제품 변형 1:1 `opr_boms` |
| 7 | 공급망 다이어그램 | `GET` | `/projects/{project_id}/product-variants/{product_variant_id}/nodes` | 해당 제품 변형의 `opr_supply_chain_nodes` (+ 협력사명 등) |

### 4.2 1차 협력사 추가 (모달)

| 화면 동작 | 메서드 | 경로 | 설명 |
|-----------|--------|------|------|
| “+ 1차 협력사 추가” 후보 목록 | `GET` | `/projects/{project_id}/products/{product_id}/suppliers` | **이 제품의 SRM 1차 협력사만** (`opr_suppliers.product_id` = 선택한 제품) |
| 추가 확정 | `POST` | `/projects/{project_id}/product-variants/{product_variant_id}/tier1-suppliers` | Body: `{ "supplier_id": <int> }`. 성공 시 **201** |

**POST 제약 (서비스에서 검증)**

- `supplier`가 존재하고, `supplier.product_id`가 **해당 세부제품의 `product_id`와 동일**해야 한다.  
  → 다른 제품에 붙은 협력사는 선택 불가.
- 동일 세부제품에 **같은 협력사의 tier=1·상위 없음** 노드가 이미 있으면 **409 Conflict**.

---

## 5. 노드 상태 (`opr_supply_chain_nodes.status`)

원청이 **지금 구현된 API로 추가한 1차**는 항상 아래로 시작한다.

| 값 (`SupplyChainNodeStatus`) | 의미 | 데이터 수집·PCF “전체 협력사” |
|------------------------------|------|--------------------------------|
| `added` | 공급망에만 올려 둔 상태(초대 전) | **제외** |
| `invited` | 초대 발송됨 | 제외 |
| `signed_up` | 회원가입 제출, 승인 대기 | 제외 |
| `approved` | 직상위 차사 승인 완료 | **포함** |

즉, **“데이터를 받을 대상”** 은 `approved`까지 간 노드로 보면 된다.  
`added`만 한 협력사는 다이어그램에는 나올 수 있으나(레드 플래그 UI 등), 수집 대상은 아니다 — `v1/models/bases/README.md` 와 동일 정책.

**2·3차 노드**는 이 API로 원청이 직접 만들지 않고, 초대·IAM·승인 플로우가 붙은 뒤 생성·갱신된다(추후 invitation / IAM 연동).

---

## 6. HTTP 오류 요약

| 코드 | 예시 상황 |
|------|-----------|
| `404` | 존재하지 않는 `customer_id`, `branch_id`, `project_id`, `product_id`, `product_variant_id`, `supplier_id`, 또는 지사에 프로젝트 없음, 제품 변형에 BOM 없음 |
| `400` | POST 시 협력사가 해당 세부제품의 제품에 속하지 않음 |
| `409` | 동일 세부제품·동일 협력사 1차 노드 중복 |

---

## 7. 코드 위치 (구현 맵)

| 역할 | 경로 |
|------|------|
| 라우터 | `v1/routers/project_supply_chain.py` |
| 오케스트레이터 | `v1/hub/orchestrators/project_supply_chain_orchestrator.py` |
| 서비스 | `v1/spokes/services/project_supply_chain_service.py` |
| 리포지토리 | `v1/hub/repositories/project_supply_chain_repository.py` |
| DTO (transfers) | `v1/models/transfers/project_supply_chain.py` |
| ORM (bases) | `v1/models/bases/*.py` |
| 노드 상태 enum | `v1/models/enums/supply_chain_node_status.py` |
| 차수 enum | `v1/models/enums/partner_tier.py` |

앱 마운트: `kj/main.py` 에서 `prefix="/api/supply-chain"` 로 라우터 등록.

---

## 8. 인증·권한 (현재·향후)

### 8.1 현재 구현

- 이 라우터에는 **아직 인증·권한 필터가 붙어 있지 않다.** (개발·연동 우선)

### 8.2 원청(OPR) vs 협력사(SUP)

- **로그인 화면 자체가 원청용 / 협력사용으로 나뉘는 설계**이면, 진입 URL·클라이언트가 달라져 **주체 구분이 자연스럽다.**
- 백엔드·게이트웨이에서는 발급 **토큰(JWT 등)에 주체를 명시**하면 된다. 예: `user_type` / `tenant_type` = `OPR` | `SUP`, 또는 원청·협력사별 **OAuth 클라이언트·리다이렉트**를 분리해 토큰 풀을 나눈다.
- **본 API(프로젝트/공급망 관리)** 는 **원청만** 호출 가능하도록 게이트웨이 라우트 또는 KJ 의존성에서 **`OPR`만 통과**시키면 된다. 협력사용 API는 `SUP`만 허용하는 식으로 대칭적으로 두면 된다.

### 8.3 원청 내 구매팀 vs ESG팀

- **로그인 시점에 구매 / ESG 를 구분**해 두는 방향을 채택한다. (예: 로그인 폼에서 팀 선택, 또는 계정에 소속 팀 1개 고정 후 토큰 클레임에 `opr_team`: `purchase` | `esg` 반영 — `data_mgmt` 의 `OprTeam` 등과 맞출 수 있음.)
- 이후 **화면·API별로 필요한 팀만** 허용하면 된다. (예: 프로젝트/공급망 1번 화면은 구매팀 위주, ESG 전용 화면은 `esg` 만.)

### 8.4 나중에 바뀔 수 있는 경우

- 한 계정이 **구매·ESG 둘 다** 써야 하면, 로그인 시 한 가지만 고르는 방식은 한계가 있을 수 있다. 그때는 **토큰에 복수 역할(roles)** 을 넣거나, 로그인 후 **앱 내에서 팀/컨텍스트 전환**으로 확장하면 된다.

### 8.5 권장 적용 위치

- **게이트웨이**: 경로 prefix 또는 JWT 클레임 검사로 `OPR` / 팀(`purchase` | `esg`) 필터.
- **KJ**: 동일 정책을 FastAPI `Depends` 로 중복 검사(게이트웨이 우회 대비) 선택.

---

## 9. 연관 기능

| 기능 | 참고 |
|------|------|
| 협력사 회원가입 | `apps/iam/` — 초대·승인 후 로그인 가능 |
| 초대·트리 연결 | `apps/invitation/` — `parent_supply_chain_node_id` 등 |
| 프론트 경로 정리 | `api.aifixr.site/gateway/FRONTEND_API.md` |

---

## 10. 변경 이력 메모

- 문서는 **1번 화면(원청 프로젝트/공급망 관리)** 기준 API를 설명한다.  
- 엔드포인트·규칙이 바뀌면 본 문서와 `FRONTEND_API.md` 를 함께 갱신하는 것이 좋다.
