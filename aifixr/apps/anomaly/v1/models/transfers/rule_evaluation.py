"""
규칙기반(물리/시계열 온톨로지 룰) 평가 결과 — API·서비스 계층용 DTO.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aifixr.apps.anomaly.v1.models.enums import RuleGroup


class RuleEvaluationDto(BaseModel):
    """규칙별 평가 로그(anomaly_rule_evaluation) 표현."""

    model_config = ConfigDict(from_attributes=True)

    anomaly_id: int = Field(..., description="anomaly_electricity_monthly.id")
    rule_code: str = Field(..., description="anomaly_ontology_rules.rule_code FK")
    rule_group: RuleGroup = Field(..., description="physical | timeseries 등")
    is_hit: bool = False
    score_contribution: float | None = Field(None, description="규칙 점수 기여")
    observed_value: float | None = None
    threshold_value: float | None = None
    evidence_json: dict[str, Any] | None = Field(None, description="근거 스냅샷")
