"""데이터 관리 Tier0 등 — 로그인 원청 사용자·구매팀 담당자 표시용."""

from __future__ import annotations

from pydantic import BaseModel, Field


class OprDataViewContactRow(BaseModel):
    user_id: int
    employee_id: str | None = None
    department_name: str | None = None
    position: str | None = None
    name: str
    email: str | None = None
    contact: str | None = None
    is_self: bool = Field(False, description="현재 로그인 사용자 여부")


class OprDataViewContactsResponse(BaseModel):
    """본인 1행 선두 + 동일 법인 구매팀(본인 제외 중복 없음)."""

    rows: list[OprDataViewContactRow]
