"""Anomaly HTTP API용 스키마 (MVP 규칙기반)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ElectricityMonthlyEvaluateIn(BaseModel):
    """월별 지표 적재 후 동일 트랜잭션에서 규칙 평가."""

    workplace_name: str = Field(..., min_length=1, max_length=255)
    reporting_year: int = Field(..., ge=2000, le=2100)
    reporting_month: int = Field(..., ge=1, le=12)
    electricity_mwh: float = Field(..., ge=0, description="월별 전력 사용량(MWh)")
    waste_ton: float | None = Field(None, ge=0)
    production_qty: float | None = Field(None, ge=0)
    temperature_c: float | None = None
    contract_power_mwh: float | None = Field(None, ge=0)
    facility_capacity_mwh: float | None = Field(None, ge=0)
    preserve_existing_metrics: bool = Field(
        False,
        description=(
            "True이면 해당 사업장·년·월 행이 이미 DB에 있을 때 요청 본문 지표로 덮어쓰지 않고, "
            "저장된 지표로만 규칙·ML 평가(CSV 시드 보존용)"
        ),
    )

    @field_validator("workplace_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("workplace_name required")
        return s


class RuleEvaluationItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    rule_group: str
    is_hit: bool
    score_contribution: float | None = None
    observed_value: float | None = None
    threshold_value: float | None = None
    evidence_json: dict[str, Any] | None = None


class AnomalyEvaluateOut(BaseModel):
    """3축 이진 점수 + 가중 최종. 임베딩은 배치, 화면용 Gemini 문장은 /narrative."""

    anomaly_id: int
    workplace_name_norm: str
    rule_evaluations: list[RuleEvaluationItemOut]
    rule_score: float = Field(description="물리 s1 (0~1)")
    score_physical: float = Field(description="물리 s1 (0 또는 1)")
    score_timeseries: float = Field(description="시계열 전력 s2 (0 또는 1)")
    score_relation: float = Field(
        description="가중합 s3 (0 또는 1). 관계분석(FT)만 반영(이상=1·정상=0), 미로드 시 0. REL_RATIO 규칙 없음.",
    )
    final_score: float = Field(description="0.2*s1+0.1*s2+0.7*s3")
    final_threshold: float = Field(description="최종 이상 판정 임계 θ")
    final_status: str
    anomaly_reason: str | None
    scoring_version: str = Field(default="v2-three-axis", description="3축 가중")
    # 관계분석(FT-Transformer) — 체크포인트·torch 없으면 false/None (dladapter MLP 필드는 미사용·호환용)
    ml_dladapter_loaded: bool = False
    ml_dladapter_prediction: str | None = None
    ml_dladapter_anomaly_probability: float | None = None
    ml_ft_transformer_loaded: bool = Field(default=False, description="관계분석(FT) 로드 여부")
    ml_ft_transformer_prediction: str | None = Field(default=None, description="관계분석 예측 normal|anomaly")
    ml_ft_transformer_anomaly_probability: float | None = Field(default=None, description="관계분석 P(이상)")
    relation_model_status: str | None = Field(
        default=None,
        description="관계분석(FT) 로드 성공 시 모델 판정 anomaly|normal. 미로드 시 None(이때 score_relation=0).",
    )


class ElectricityMonthlyRowOut(BaseModel):
    """DB에 저장된 월별 지표 한 건 (조회 전용)."""

    anomaly_id: int
    workplace_name: str
    reporting_year: int
    reporting_month: int
    electricity_mwh: float = Field(..., ge=0)
    waste_ton: float | None = None
    production_qty: float | None = None
    temperature_c: float | None = None
    contract_power_mwh: float | None = Field(None, ge=0)
    facility_capacity_mwh: float | None = Field(None, ge=0)
    final_status: str
    anomaly_reason: str | None = None


class ElectricityMonthlyRowLookupOut(BaseModel):
    """행이 없어도 200 — 브라우저에서 404 네트워크 오류 노이즈를 줄이기 위한 프론트 전용 조회."""

    found: bool
    row: ElectricityMonthlyRowOut | None = None


class AnomalyNarrativeOut(BaseModel):
    """DB 규칙 결과 + 임베딩(있으면) 기반 Gemini 화면용 서술."""

    anomaly_id: int
    narrative: str
    embedding_present: bool = Field(description="anomaly_reason_embedding 에 벡터가 있는지")
    model_used: str
