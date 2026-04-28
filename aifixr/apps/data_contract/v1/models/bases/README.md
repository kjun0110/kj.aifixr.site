# data_contract bases

**역할**: 협력사 가입·데이터 제출 시 동의하는 **데이터컨트랙트 문서의 버전(개정)** 관리. 초대(invitation) 첨부·가입 신청(IAM) 동의 시 **`dc_contract_revisions.id`** 를 참조.

**선행**: 없음. 이후 `inv_invitations.data_contract_revision_id`, `sup_signup_requests` 동의 컬럼이 FK로 연결.

---

## dc_contract_revisions

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| id | int, PK | N | |
| version_code | varchar(64) | N | 버전 식별자, **unique**, index |
| title | varchar(255) | N | 약정 제목 |
| document_storage_key | varchar(512) | N | 전문 파일 스토리지 키 |
| summary | text | Y | 요약·변경 이력 |
| effective_from | timestamptz | N | 시행일시, index |
| is_current | boolean | N | 자동 첨부용 최신본 표시(통상 1건만 true), index + DB partial unique 권장 |
| status | varchar(32) | N | `DcRevisionStatus`: draft / review / approved / active / retired |
| effective_until | timestamptz | Y | 시행 종료(표시) |
| retired_at | timestamptz | Y | 퇴역 시각 |
| approver_label | varchar(255) | Y | 담당·승인 표시 |
| created_at | timestamptz | N | |
| updated_at | timestamptz | N | |

**`sup_profiles.data_contract_revision_id`**: 협력사 사용자에 묶인 개정(하위 초대 첨부 1순위). 상세는 루트 `DATA_CONTRACT_IMPLEMENTATION.md`.

운영: 원청 구매 초대는 **`is_current` + `status=active`** 개정만 자동 첨부. 새 개정 등록 시 이전 건 `is_current=false` 처리.
