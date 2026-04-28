# IAM v1 enums

**테이블 네이밍**: 원청 `opr_`, 협력사 `sup_`, 공통 접두사 없음(`users` 등).

| 열거 | 용도 |
|------|------|
| **IamUserType** | users.user_type: opr \| sup |
| **IamSignupRequestStatus** | draft, pending_approval, approved, rejected |
| **IamOprDepartment** | 원청 부서: esg \| purchase |

초대 상태·데이터계약 버전 등은 **invitation / data_contract** 모듈 enums.
