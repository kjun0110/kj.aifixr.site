"""
물리/시계열 규칙 평가 로그.
"""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.anomaly.v1.models.enums import RuleGroup
from aifixr.core.database import Base, TimestampMixin


class AnomalyRuleEvaluation(Base, TimestampMixin):
    __tablename__ = "anomaly_rule_evaluation"
    __table_args__ = (
        Index("ix_anomaly_rule_eval_anomaly_rule", "anomaly_id", "rule_code"),
        {"comment": "규칙별 평가 결과 로그"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    anomaly_id: Mapped[int] = mapped_column(
        ForeignKey("anomaly_electricity_monthly.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_code: Mapped[str] = mapped_column(
        ForeignKey("anomaly_ontology_rules.rule_code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="온톨로지 규칙 코드 FK",
    )
    rule_group: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=RuleGroup.PHYSICAL.value,
        index=True,
    )
    is_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    score_contribution: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    observed_value: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)
    threshold_value: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)
    evidence_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

