# Invitation bases — 컬럼 및 설명

**역할**: 협력사 가입 초대(링크·이메일·첨부), 공급망 트리 부착 위치(1차 vs N차). IAM **`sup_signup_requests.invitation_id`** → **`inv_invitations.id`** (FK).

**네이밍**: 테이블 접두사 **`inv_`**. 모듈: `inv_invitation.py` ↔ `inv_invitations` 등.

**공통**: 모든 테이블에 `created_at`, `updated_at` (TimestampMixin, timestamptz).

**열거형**: DB에는 `varchar(n)` + 허용 문자열. 정의는 `v1/models/enums`.

**선행 FK**: `opr_projects`, `opr_products`, `opr_product_variants`, `opr_supply_chain_nodes`(선택), `users`(inviter).

---

## 초대 → 체인 연결 (누가 누구를 초대했는지 · 내 하위만 보이기)

1. **초대 1건 = 키 1개**  
   **`inv_invitations.id`** 가 초대 단위 키.  
   한 행에 **어디(project_id, product_id, product_variant_id)** 에서 **누가(inviter_user_id)** 가 **누구 밑(parent_supply_chain_node_id)** 으로 초대했는지 다 들어 있다.

2. **가입 승인 시 체인에 붙기**  
   승인 시 **`opr_supply_chain_nodes`** 에 새 행을 만든다.  
   - **product_variant_id** = 해당 초대의 product_variant_id  
   - **supplier_id** = 승인된 협력사의 opr_suppliers.id (sup_profiles 등과 연동)  
   - **supply_chain_node_id(parent)** = **해당 초대의 parent_supply_chain_node_id**  
   - **invitation_id** = 그 초대 id (감사·추적용)  
   → 그래서 **“이 노드는 그 초대의 결과”** 로 남고, **부모 노드 = 초대한 사람 쪽 노드** 로 고정된다.

3. **같은 제품이어도 “내 하위”만 보이게**  
   한 세부제품 안에 **1차 노드가 여러 개**일 수 있다(A사 1차, B사 1차, …).  
   각 1차 노드부터 **parent → children** 만 따라가면 **서브트리**가 갈린다.  
   - **내가 초대한 하위** = 내 노드(id)를 **조상**으로 가지는 노드들만 (parent를 타고 올라가면 내 노드에 도달).  
   - **같은 차수 다른 협력사**가 초대한 쪽 = 그쪽 1차 노드의 서브트리 → **parent가 다르므로** 내 서브트리와 겹치지 않는다.  
   따라서 **데이터·PCF·알림**은 “내 노드 + 내 서브트리”만 조회하면 되고, 동일 제품이라도 **다른 1차의 하위는 보이지 않는다.**

4. **정리**  
   - **누가 어느 프로젝트·제품·세부제품에서 초대했는지** → `inv_invitations` (id, inviter_user_id, project_id, product_id, product_variant_id).  
   - **누구의 초대를 받았는지(구조)** → `parent_supply_chain_node_id` (= 승인 후 만들어지는 노드의 parent).  
   - **누가 누구를 초대했는지** → 초대의 inviter_user_id + (승인 후 노드의 supplier_id = “누구”).  
   - **이 노드가 어느 초대에서 생겼는지** → `opr_supply_chain_nodes.invitation_id` (선택 컬럼).

---

## 1. inv_invitations (초대 마스터)

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | 자동 증가 |
| purpose | varchar(32) | N | **InvitationPurpose** (기본 `supplier_signup`), index |
| channel | varchar(32) | N | **InvitationChannel**: `email` \| `manual_link` |
| status | varchar(32) | N | **InvitationStatus**, index. 흐름: draft→sent→in_progress→completed / expired / revoked |
| project_id | int, FK→opr_projects.id | N | 프로젝트, index |
| product_id | int, FK→opr_products.id | N | 제품, index |
| product_variant_id | int, FK→opr_product_variants.id | N | 세부제품(공급망 트리 기준), index |
| parent_supply_chain_node_id | int, FK→opr_supply_chain_nodes.id | Y | **NULL**=해당 세부제품 **1차** 자리 초대. 지정 시 **해당 노드 직하위**(티어=부모+1). 상위 노드 삭제 시 RESTRICT |
| inviter_user_id | int | N | 발송자 **users.id**, index |
| invitee_email | varchar(256) | Y | 수신(담당자) 이메일(`manual_link` 시 NULL 가능), index |
| invitee_company_hint | varchar(255) | Y | 초대 시 회사명. **회사명·담당자명·이메일 3개 일치** 시 IAM에서 컨트랙트만 플로우 |
| invitee_name | varchar(128) | Y | 초대 시 담당자 이름. 위 3개 일치 조건에 사용 |
| public_token | varchar(64) | N | URL용 토큰, **unique**, index |
| expires_at | timestamptz | Y | 만료 시각, index |
| max_redemptions | int | N | 링크당 허용 가입(사용) 횟수, 기본 1 |
| redemption_count | int | N | 현재까지 사용 횟수, 기본 0 |
| email_subject | varchar(512) | Y | 발송 시 제목 스냅샷 |
| email_body_snapshot | text | Y | 발송 시 본문 스냅샷 |
| data_contract_revision_id | int, FK→dc_contract_revisions.id | Y | 발송 시점 첨부 계약 개정, index |
| last_signup_request_id | int | Y | 최근 연결 **sup_signup_requests.id**(앱에서 설정), index |
| sent_at | timestamptz | Y | 최초(또는 마지막) 발송 시각 |
| completed_at | timestamptz | Y | 목적 달성 시각(예: 가입 승인 후) |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

---

## 2. inv_invitation_attachments (초대 첨부)

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | |
| invitation_id | int, FK→inv_invitations.id | N | 상위 초대, CASCADE 삭제, index |
| storage_object_key | varchar(512) | N | 객체 스토리지 키 |
| original_filename | varchar(255) | N | 원본 파일명 |
| mime_type | varchar(128) | Y | MIME |
| byte_size | int | Y | 바이트 크기 |
| display_order | int | N | 표시 순서, 기본 0 |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

---

## 3. inv_invitation_events (초대 감사 로그)

append-only. 전송·링크 오픈·가입 연결 등.

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | |
| invitation_id | int, FK→inv_invitations.id | N | 대상 초대, CASCADE 삭제, index |
| event_type | varchar(32) | N | **InvitationEventType**, index |
| actor_user_id | int | Y | 행위자 **users.id**, index |
| message | text | Y | 사유·메타(JSON 문자열 등) |
| created_at | timestamptz | N | 이벤트 시각(생성 시각) |
| updated_at | timestamptz | N | TimestampMixin 공통 |

---

## 관계 요약

- **inv_invitations** 1 → N **inv_invitation_attachments** / **inv_invitation_events**
- **sup_signup_requests**.invitation_id → **inv_invitations**.id

열거형 값 표: `v1/models/enums/README.md`.
