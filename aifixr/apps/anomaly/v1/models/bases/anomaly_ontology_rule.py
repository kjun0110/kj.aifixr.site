"""
이상치 도메인 온톨로지 규칙 정의.
"""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.anomaly.v1.models.enums import RuleGroup
from aifixr.core.database import Base, TimestampMixin


class AnomalyOntologyRule(Base, TimestampMixin):
    __tablename__ = "anomaly_ontology_rules"
    __table_args__ = {"comment": "이상치 온톨로지 규칙 정의"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
        index=True,
        comment="규칙 코드 (예: PHY_001)",
    )
    rule_name: Mapped[str] = mapped_column(String(255), nullable=False)
    rule_group: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        index=True,
        default=RuleGroup.PHYSICAL.value,
        comment="physical | timeseries",
    )
    concept_id: Mapped[int | None] = mapped_column(
        ForeignKey("anomaly_ontology_concepts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="개념 사전 FK(선택)",
    )
    operator: Mapped[str | None] = mapped_column(String(32), nullable=True)
    threshold_value: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)
    expression_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    weight: Mapped[float] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0.0,
        comment="규칙 자체 가중치(참고용)",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

