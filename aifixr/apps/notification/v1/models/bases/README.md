# notification bases

## 왜 알림을 **테이블**로 두나

1. **읽음/미읽음**  
   웹·모바일 여러 기기에서 동일한 “알림함” 상태를 맞추려면 서버에 **수신자별·건별 `read_at`** 이 있어야 한다. 이메일만내면 인앱 배지/목록을 만들기 어렵다.

2. **감사·분쟁 대응**  
   “언제 누구에게 어떤 사유로 알림이 갔는지”를 남기려면 **행 단위 보관**이 유리하다. 푸시/메일 로그만으로는 제품 내 흐름과 연결하기 번거롭다.

3. **체인 브로드캐스트**  
   가입 승인·**월별 데이터 최초 전송** 등에서 원청까지 상위 N명에게 알림 → **수신자마다 1행** insert. 큐만 쓰면 “사용자 A가 나중에 앱을 켰을 때 목록”을 재구성하기 어렵다.

4. **채널 분리**  
   동일 이벤트에 대해 **인앱(테이블)** + 이메일(외부)을 병행할 수 있다. 테이블은 인앱/배지의 **소스 오브 트루스**로 쓴다.

5. **재조회·페이징**  
   “지난 알림 30건” API는 DB 쿼리가 자연스럽다.

이메일만으로 충분한 도메인도 있지만, **포털 내 알림 탭·승인 대기 연동**을 하려면 위 이유로 테이블이 맞다.

---

## 체인(상위 차사) 연결 — 어떻게 “상위 전원”을 찾나

알림을 **직상위 → 그 상위 → … → 원청**까지 보내려면, **공급망 트리**에서 “위로 올라가는 경로”를 구한 뒤, 각 단계를 **로그인 사용자(users)** 로 바꿔야 한다.

### 1단계: 트리 구조 (supply_chain)

- **`opr_supply_chain_nodes`** 가 체인이다.  
  한 행 = **제품 변형(product_variant)** 안에서 **한 협력사(supplier)** 가 **몇 차사(tier)** 인지 + **직상위 노드(parent)**.
- **`supply_chain_node_id`(parent)**  
  - **NULL** → 1차 협력사(해당 세부제품 트리의 루트).  
  - **값 있음** → 그 노드가 **직상위** 노드.
- 따라서 **한 노드에서 “상위로 올라가기”** =  
  `현재 노드 → parent → parent.parent → …` 를 **parent가 NULL일 때까지** 반복.

### 2단계: 노드 → 프로젝트

- 노드는 **product_variant_id** 만 갖고 있다.  
  **프로젝트**는 **product_variant → product → project** 로 따라가면 된다.  
  (모두 supply_chain의 `opr_product_variants`, `opr_products`, `opr_projects`.)

### 3단계: (프로젝트, 협력사) → 협력사 **로그인 사용자**

- **협력사**는 노드의 **supplier_id** 로 정해진다.  
  **원청은 노드에 없다** (노드는 협력사만).
- **같은 프로젝트·같은 협력사**에 속한 로그인 계정은 **IAM** 에서:  
  **`sup_profiles`** 가 **(project_id, supplier_id)** 를 갖고, **user_id** 와 1:1이다.  
  → **project_id**(위 2단계) + **supplier_id**(노드) 로 **sup_profiles** 조회 → **user_id** 가 “그 단계의 상위 사용자” 후보다.  
  (한 협력사·한 프로젝트에 담당자 여러 명이면 정책에 따라 여러 user_id 가 나올 수 있다.)

### 4단계: 원청(맨 위)

- **1차 협력사**의 parent는 **NULL** 이라, **노드로는 원청을 표현하지 않는다.**
- 원청 쪽 **로그인 사용자**는 **`opr_profiles`** (user_id, 회사/부서 등).  
  “이 프로젝트 담당 원청”을 정하려면 **프로젝트↔원청 담당자** 매핑이 필요한데, 현재 스키마에는 **별도 테이블이 없다.**  
  → **정책**으로 처리: 예) 해당 프로젝트가 속한 지사/고객사에 연결된 **opr_profiles 전원**, 또는 나중에 **project_assignees** 같은 테이블을 두고 **project_id → user_id** 로 넣는다.

### 요약

| 단계 | 테이블/필드 | 용도 |
|------|-------------|------|
| 트리 위로 올라가기 | **opr_supply_chain_nodes**.supply_chain_node_id (parent) | 직상위 노드 → 반복 시 상위 체인 전 노드 |
| 노드 → 프로젝트 | **opr_product_variants** → opr_products → **opr_projects** | project_id 확보 |
| 노드(협력사) → 사용자 | **sup_profiles**(project_id, supplier_id) → user_id | 상위 **협력사** 알림 수신자 |
| 맨 위(원청) | **opr_profiles** 또는 향후 project 담당 테이블 | 원청 알림 수신자 |

알림 발송 시: **발생한 노드(또는 제출의 스코프)** 에서 위 규칙으로 **상위 노드 경로**를 구하고, 각 노드의 (project_id, supplier_id)로 **sup_profiles → user_id** 를 모은 뒤, **원청**은 별도 정책으로 user_id 목록을 보강하면 된다.

---

## nt_user_notifications

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | |
| recipient_user_id | int, FK→users.id | N | 수신자, CASCADE, index |
| notification_type | varchar(64) | N | **NotificationType**, index |
| title | varchar(256) | N | 제목 |
| body | text | Y | 본문 |
| read_at | timestamptz | Y | 읽음 시각, index |
| invitation_id | int | Y | 연관 초대, index |
| signup_request_id | int | Y | 연관 가입 신청, index |
| sup_data_submission_id | int, FK→sup_data_submissions.id | Y | 월별 최초 전송 알림(`data_month_first_submitted_upstream`) 등, index |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |
