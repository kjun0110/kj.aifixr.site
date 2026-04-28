# KJ 알림(Notification) 통합 구현 전략

본 문서는 **비즈니스 요구**, **kg 참고 패턴**, **실행 인프라(스케줄러·비동기·큐·웹소켓)**를 한곳에 묶은 **구현 전략**이다.

---

## 0. 전제

| 항목 | 내용 |
|------|------|
| **kg** | `kg/aifixr/apps/notification`은 **아이디어·패턴 참고만**. 런타임 연동·코드 직접 의존 없음. |
| **kj** | `NtUserNotification`, `users.id`(int FK), `opr_supply_chain_nodes` 트리 등 **kj 스키마가 기준**. |
| **목표** | 인앱 알림을 **소스 오브 트루스**로 두고, Gmail·Slack은 **파생 채널**. 이벤트별 팬아웃·스케줄 독촉·(선택) 실시간 UI까지 단계적으로 확장. |

---

## 1. 아키텍처 개요

```
[도메인 이벤트]  가입제출 / 승인 / 월최초전송 / 수정요청 / (스케줄)리마인드
       │
       ▼
[NotificationOrchestrator]  수신자 해석 · 권한 검증 · NtUserNotification N건 생성
       │
       ├──► DB 커밋(트랜잭션 경계는 호출 측과 조율)
       │
       └──► [Delivery 파이프라인]
                 ├── 즉시: async I/O (Slack httpx, shared/email)
                 ├── 1단계: FastAPI BackgroundTasks
                 └── 2단계(필요 시): 큐에 enqueue → 워커가 전송
       │
       └──► (3단계, 선택) WebSocket / Redis pub-sub → 클라이언트 푸시
```

**원칙**

- **오케스트레이터 단일 진입점**: 각 앱(IAM, data_mgmt 등)은 “알림을 직접 여기저기 INSERT”하지 않고, 가능하면 **한 서비스/모듈**을 호출해 유지보수·정책 변경을 한곳에 모은다.
- **팬아웃과 외부 전송 분리**: DB row 생성(인앱)과 Slack/메일(느리고 실패 가능)은 **논리적으로 분리**해, 나중에 큐로 옮기기 쉽게 설계한다.

---

## 2. 기술 스택 판단 (스케줄러 · 비동기 · 큐 · 웹소켓)

### 2.1 APScheduler (`apscheduler>=3.10.0`)

| | 내용 |
|---|------|
| **역할** | 매월 1일(전월 입력 안내), 분기 15일(쿼터 마감 안내) 등 **달력·시간 기반 독촉**. HTTP로는 “아무도 호출 안 하는 시각”에 실행할 수 없으므로 **프로세스 내 스케줄러 또는 외부 Cron** 중 하나는 필요하다. |
| **kj 구현 위치** | `v1/spokes/services/scheduling/reminder_scheduler.py` — `start_reminder_scheduler` / `stop_reminder_scheduler` 를 `kj/main.py` `lifespan` 에서 호출. 끄기: `DISABLE_NOTIFICATION_SCHEDULER=1`. |
| **kj 권장** | 앱과 같이 배포할 때 **APScheduler + 매일 1회 job**(내부에서 `오늘 날짜`로 1일/15일 분기) 패턴이 단순하다. `requirements.txt`에 명시해 둔 것은 **타당**하다. |
| **운영 주의** | **인스턴스가 N대**이면 job이 N번 돌 수 있다 → **리더 선출**, **DB advisory lock**, 또는 **스케줄 전용 단일 Pod/Job**으로 **중복 발송 방지**를 반드시 설계한다. |
| **대안** | Kubernetes CronJob, 클라우드 Scheduler가 HTTP로 kj 내부 “리마인드 전용 엔드포인트”만 호출 → APScheduler 없이도 가능. |

### 2.2 비동기 (async / await)

| | 내용 |
|---|------|
| **역할** | Slack Webhook, SMTP 등 **네트워크 I/O 대기** 동안 워커를 막지 않아 **동시 요청 처리량**을 확보한다. |
| **필요 이유** | FastAPI에서 외부 채널 전송이 많아질수록 동기 블로킹은 **전체 지연**을 키운다. |
| **한계** | async만으로 “대량 팬아웃 + 재시도 + 타임아웃 분리”가 자동 해결되지는 않는다. 그 부분은 **백그라운드 작업 또는 큐**가 담당한다. |

### 2.3 워커 + 큐 (Celery, RQ, ARQ 등)

| | 내용 |
|---|------|
| **역할** | API 요청과 **느린 전송**을 분리하고, **재시도·레이트 리밋·실패 적재**를 안정적으로 처리한다. |
| **필요 시점** | 한 이벤트에 **수십~수백 건** 이상 메일/슬랙, 또는 **요청 타임아웃·외부 API 한도**가 문제로 드러날 때 도입한다. |
| **MVP** | **필수 아님**. `BackgroundTasks` 또는 “커밋 후 `asyncio.create_task` + 예외 로깅”으로 시작하고, 병목이 보이면 **ARQ(Async 친화)** 또는 **RQ/Celery** 중 인프라에 맞는 것을 선택한다. |
| **정리** | “혹시 몰라 첫날부터”가 아니라 **부하·안정성 요구가 생기면** 넣는 **확장 단계**다. |

### 2.4 WebSocket (실시간 푸시)

| | 내용 |
|---|------|
| **역할** | 브라우저에 **폴링 없이** “새 알림”을 밀어 넣는 **UX** 용도. |
| **필요 이유** | 알림 **저장·조회**와 무관. 없어도 REST 목록(또는 짧은 폴링)으로 기능은 완결된다. |
| **운영** | 단일 프로세스는 인메모리 `ConnectionManager`로 가능. **다중 워커**면 **Redis pub/sub** 등으로 브로드캐스트 설계가 필요하다. |
| **정리** | **3단계(UX 고도화)** 로 두는 것을 권장한다. |

### 2.5 동시성·신뢰성 공통 (반드시 설계에 넣을 것)

| 주제 | 내용 |
|------|------|
| **리마인드 idempotency** | 동일 `(날짜, 리마인드 유형, 수신자 또는 스코프)` **유니크 제약** 또는 “이미 발송 로그 있음” 검사로 **재시작·중복 인스턴스**에도 이중 발송 방지. |
| **팬아웃 DB** | 트랜잭션: 인앱 row 다수 insert는 **한 트랜잭션** 또는 배치 단위로 정책 결정. |
| **외부 전송 실패** | `nt_delivery_logs`(가칭)에 queued/sent/failed 저장, 필요 시 수동 재처리 또는 큐 retry. |

---

## 3. kg에서 가져올 패턴 (kj에 맞게 재구현)

| 영역 | kg 요지 | kj 적용 |
|------|---------|---------|
| 오케스트레이터 | 생성 → deliver → (WS) | 동일 흐름. 수신자 ID는 **int user id**. |
| 팬아웃 | 조상 회사 × 유저 | **SupplyChainNode** 조상 체인 × supplier × user 리졸버 **신규 작성**. |
| 수정요청 권한 | 원청·1차·그 외 티어 규칙 | 비즈니스 규칙 동일하게 오케스트레이터에서 검증. |
| 리마인드 | 날짜 분기 inside job | 동일 + **쿼터 완료 스킵** 쿼리는 data_mgmt 스키마에 맞춤. |
| delivery | 설정 테이블 + httpx Slack + 메일 자리 | `nt_delivery_settings` / `nt_delivery_logs` + `shared/email`. |

---

## 4. 비즈니스 이벤트 ↔ 구현·수신자

### 4.1 가입 제출 → 초대한 직상위 담당자

- **현황**: `SignupService._notify_inviter` → `SIGNUP_SUBMITTED_FOR_REVIEW`, 인앱만.
- **추가**: Delivery 파이프라인(슬랙/메일). 본문 풍부화 시 `signup_request_id` / `invitation_id` 조인.
- **선택**: `NtUserNotification.invitation_id` 적극 사용(딥링크).

### 4.2 승인 → 상위 체인 전원(원청까지) 참여 알림

- **현황**: `SIGNUP_APPROVED_BROADCAST` enum만 존재. **승인 API** 구현 시 브로드캐스트 호출 필수.
- **수신자**: 해당 노드 기준 **조상 노드들**의 조직·유저.

### 4.3 반려 → 로그인 불가 + (선택) 신청자 이메일

- `SIGNUP_REJECTED`. 유저 row 없을 수 있어 **이메일** 위주 고려.

### 4.4 월별 최초 데이터 전송 → 상위 체인 전원

- `DATA_MONTH_FIRST_SUBMITTED_UPSTREAM`, `sup_data_submission_id`.
- data_mgmt에서 **해당 월·스코프 최초 1회** 확정 시 오케스트레이터만 호출.

### 4.5 수정요청 → 대상 하위 사용자

- 테이블 + 타입 추가. 권한: 직상위→직하위 기본, **원청/1차는 하위 전체** 예외.
- data_mgmt 또는 전용 API에서 생성 후 알림.

### 4.6 매월 1일 — 전월 입력 리마인드

- 스케줄 job + idempotency. 수신 범위(전 협력사 vs 의무 노드만) 운영 정의.

### 4.7 분기 15일 — 쿼터 마감 안내 (완료 시 스킵)

- 해당 쿼터 3개월 **모두 전송 완료**인 주체는 제외. 스키마(`opr_monthly_data_states` / `sup_data_submissions` 등)와 동일한 정의로 쿼리.

### 4.8 Slack / Gmail

- 유저(또는 조직)별 채널 설정 + 로그. 메일은 기존 SMTP/Gmail 팩토리 연동.

---

## 5. kj 전역 변경·연동 체크리스트

| 구분 | 작업 |
|------|------|
| **IAM** | 승인/반려 API, 트랜잭션(유저·프로필·노드) 완료 후 브로드캐스트·반려 알림. |
| **notification** | 타입 enum 확장, 오케스트레이터·리포지토리·라우터(목록/읽음/설정), Delivery 모듈. |
| **supply_chain** | 노드→조상→supplier→user 규칙은 `spokes/services/supply_chain_user_resolver.py`(알림·타 앱에서 import 공유 가능). |
| **data_mgmt / pcf** | **전송 완료** 시점에 상위 알림(제품 정의). `on_sup_submission_submitted` 는 이름 레거시 — `transfer/share` 후 연동 예정, **현재 미연결**. |
| **main.py** | `/api/notification` 마운트, lifespan에서 **스케줄러 시작/종료**. |
| **Alembic** | 배송 설정·로그, 알림 참조 FK, 리마인드 idempotency 인덱스. |

---

## 6. 단계별 로드맵 (권장)

### Phase A — MVP (기능·채널 최소)

1. 오케스트레이터 골격 + `NtUserNotification` CRUD API(인증 연동 시 본인만).
2. Delivery: 설정 테이블 + Slack(httpx) + 메일(`shared/email`) + delivery log.
3. 기존 `_notify_inviter` 경로에 **Delivery만 연결**해 E2E 검증.
4. 공급망 체인 리졸버(`spokes/services`) + 승인 시 브로드캐스트(승인 API와 함께).

### Phase B — 도메인 이벤트 확장

5. 월 최초 전송 훅, 수정요청 엔티티·알림.
6. APScheduler 리마인드(매일 job + 내부 분기) + idempotency + 멀티 인스턴스 대책.

### Phase C — 규모·UX

7. 팬아웃·외부 API가 병목이면 **큐+워커**로 Delivery 이전.
8. (선택) WebSocket 또는 Redis 기반 실시간 푸시.

---

## 7. requirements·설정 메모

- `apscheduler>=3.10.0`: **스케줄 독촉**용. 외부 Cron만 쓰면 제거 가능.
- 큐 도입 시: Redis/RabbitMQ 등 **브로커** + 선택 라이브러리(ARQ/RQ/Celery) 추가.
- WebSocket 다중 인스턴스: **Redis** 등 추가 인프라 검토.

---

## 8. 참고 경로

- **kg**: `notification_orchestrator.py`, `delivery_service.py`, `reminder_scheduler.py`, `connection_manager.py`
- **kj**: 리마인드 스케줄 — `v1/spokes/services/scheduling/reminder_scheduler.py`
- **kj**: `iam/.../signup_service.py`, `supply_chain/.../opr_supply_chain_node.py`, `notification/.../nt_user_notification.py`

---

*문서 버전: 통합 전략(스케줄러·비동기·큐·WS·idempotency 포함). 구현 시 Phase별로 이 문서 절을 이슈/PR 단위로 쪼개면 된다.*
