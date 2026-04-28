# Invitation enums

DB 컬럼에는 아래 **값 문자열** 저장. 진입: `from aifixr.apps.invitation.v1.models.enums import InvitationStatus, …`

---

## InvitationStatus — `inv_invitations.status`

| 값 | 설명 |
|----|------|
| draft | 미발송 |
| sent | 발송됨·링크 유효 |
| in_progress | 링크 진입 후 가입 진행 중 |
| completed | 목적 달성(가입 승인 등) |
| expired | 만료 |
| revoked | 취소 |

---

## InvitationChannel — `inv_invitations.channel`

| 값 | 설명 |
|----|------|
| email | 이메일 발송 |
| manual_link | 링크만 복사 전달 |

---

## InvitationPurpose — `inv_invitations.purpose`

| 값 | 설명 |
|----|------|
| supplier_signup | 협력사 가입·공급망 부착 |

---

## InvitationEventType — `inv_invitation_events.event_type`

| 값 | 설명 |
|----|------|
| created | 초대 생성 |
| updated | 초대 수정 |
| email_queued | 메일 큐 적재 |
| email_sent | 메일 발송 성공 |
| email_failed | 메일 발송 실패 |
| link_opened | 초대 링크 오픈 |
| signup_started | 가입 신청 연결 |
| redemption_incremented | 사용 횟수 증가 |
| revoked | 초대 취소 |
| expired | 만료 처리 |
