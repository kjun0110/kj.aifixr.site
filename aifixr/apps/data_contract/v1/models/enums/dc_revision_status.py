"""데이터컨트랙트 개정 생명주기 (대시보드 배지·워크플로)."""
from __future__ import annotations

from enum import StrEnum


class DcRevisionStatus(StrEnum):
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    ACTIVE = "active"
    RETIRED = "retired"
