# notification enums

| Enum | 컬럼 |
|------|------|
| **NotificationType** | `nt_user_notifications.notification_type` |

**`data_month_first_submitted_upstream`**: 하위 차사가 해당 프로젝트·제품·연·월 제출을 **처음 전송**했을 때, 공급망 상 **직상위→원청** 라인에 속한 사용자마다 `nt_user_notifications` 1행 + `sup_data_submission_id` 로 연결.
