# 알림(notification) 구현 요약 (KJ)

## 마이그레이션

- `alembic upgrade head` → 베이스라인 `f9e8d7c6b5a4` (`Base.metadata.create_all`)  
- 테이블·컬럼은 ORM 모델에 정의된 대로 생성됨 (`nt_*`, `sup_modification_requests` 등)

## 폴더 구조 (요약)

```
notification/
  NOTIFICATION_IMPLEMENTATION.md
  NOTIFICATION_STRATEGY.md
  v1/
    routers/
      notification_router.py
      notification_deps.py          # Depends → invitation 액터 위임
    hub/
      orchestrators/
        notification_orchestrator.py
      repositories/
        notification_repository.py
        delivery_setting_repository.py
        delivery_log_repository.py
        reminder_run_repository.py
        modification_request_repository.py
    spokes/
      services/
        delivery_service.py         # 슬랙/메일(초대 메일 팩토리는 invitation `services/email` 재사용)
        modification_permission.py
        supply_chain_user_resolver.py
        data_mgmt_notification_trigger.py
        scheduling/
          reminder_scheduler.py     # APScheduler — `main.py` lifespan 에서 기동
    models/
      bases/ | enums/ | transfers/
```

- HTTP 액터: `invitation.v1.models.transfers.InvitationActorContext` + `invitation.v1.routers.invitation_deps.get_invitation_actor` (notification_deps에서 re-export).

## API (게이트웨이 경유 가정)

| 메서드 | 경로 | 헤더 |
|--------|------|------|
| GET | `/api/notification/items` | `X-Actor-User-Id` |
| POST | `/api/notification/items/{id}/read` | 동일 |
| GET/PUT | `/api/notification/delivery-settings` | 동일 |
| POST | `/api/notification/modification-requests` | 동일 |

## IAM 승인/반려

| POST | `/api/iam/signup-requests/{id}/approve` | 초대 보낸 사람(`inviter_user_id`)만 |
| POST | `/api/iam/signup-requests/{id}/reject` | body `{ "reason": "..." }` 선택 |

승인 시: `opr_suppliers` + `opr_supply_chain_nodes` + `users` + `sup_profiles` 생성 후 `SIGNUP_APPROVED_BROADCAST` 팬아웃.

## 환경 변수

- `SLACK_NOTIFICATION_WEBHOOK_URL` — 전역 슬랙 웹훅(유저 설정 없을 때)
- `NOTIFY_BROADCAST_INCLUDE_OPR=true` — 브로드캐스트에 활성 원청(Opr) 사용자 포함
- `DISABLE_NOTIFICATION_SCHEDULER=1` — APScheduler 리마인드 끔  
- 스케줄러 코드: `v1/spokes/services/scheduling/reminder_scheduler.py` (`main.py` lifespan에서 기동)

## data_mgmt / PCF 연동

제품 정의: 직상위 열람은 **PCF 전송(`transfer/share`) 완료**로 열린다. 알림 트리거도 **전송 완료 시점**이 자연스럽다.

`on_sup_submission_submitted` 는 **함수명·내부가 submission 테이블 기준**으로 남아 있으나, **`transfer/share` 성공 직후**(또는 그에 맞춰 `SupDataSubmission` 을 동기화한 뒤) 호출하도록 연결하는 것이 제품과 맞다. **현재 미연결**.

```python
from aifixr.apps.notification.v1.spokes.services import on_sup_submission_submitted
await on_sup_submission_submitted(db, submission)
```

## 의존성

`requirements.txt`: `httpx`, `APScheduler>=3.10.0`
