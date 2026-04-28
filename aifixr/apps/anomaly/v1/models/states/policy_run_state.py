"""
정책기반(에이전트) 실행 상태 DTO — states 패키지(정책기반 전용).
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from aifixr.apps.anomaly.v1.models.enums import PolicyState


class PolicyRunStateDto(BaseModel):
    """이상치 행(anomaly_id)에 대한 정책 실행 상태 표현."""

    model_config = ConfigDict(from_attributes=True)

    anomaly_id: int = Field(..., description="anomaly_electricity_monthly.id")
    state: PolicyState = Field(..., description="실행 단계")
    retry_count: int = Field(0, ge=0)
    last_error: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
