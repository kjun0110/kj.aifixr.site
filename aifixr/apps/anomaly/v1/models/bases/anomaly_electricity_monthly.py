"""
월별 사업장 전력 이상치 메인 결과 테이블.
"""
from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.anomaly.v1.models.enums import AnomalyStatus
from aifixr.core.database import Base, TimestampMixin


class AnomalyElectricityMonthly(Base, TimestampMixin):
    __tablename__ = "anomaly_electricity_monthly"
    __table_args__ = (
        UniqueConstraint(
            "workplace_name_norm",
            "reporting_year",
            "reporting_month",
            name="uq_anomaly_elec_workplace_period",
        ),
        CheckConstraint("reporting_month BETWEEN 1 AND 12", name="ck_anomaly_elec_month_1_12"),
        CheckConstraint("rule_score >= 0 AND rule_score <= 1", name="ck_anomaly_rule_score_0_1"),
        CheckConstraint("ai_score >= 0 AND ai_score <= 1", name="ck_anomaly_ai_score_0_1"),
        CheckConstraint("final_score >= 0 AND final_score <= 1", name="ck_anomaly_final_score_0_1"),
        Index("ix_anomaly_elec_period", "reporting_year", "reporting_month"),
        {"comment": "월별 사업장 전력 이상치 메인 결과"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    workplace_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="사업장명 원본")
    workplace_name_norm: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="사업장명 정규화값",
    )

    electricity_mwh: Mapped[float] = mapped_column(
        Numeric(18, 4),
        nullable=False,
        comment="월별 전력 사용량(MWh)",
    )
    waste_ton: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    production_qty: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    temperature_c: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    contract_power_mwh: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    facility_capacity_mwh: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)

    timeseries_score: Mapped[float] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0.0,
        comment="시계열 축 s2 (0 또는 1), 전력만",
    )
    rule_score: Mapped[float] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0.0,
        comment="물리 축 s1 (0 또는 1)",
    )
    ai_score: Mapped[float] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0.0,
        comment="관계 축 s3 (0 또는 1)",
    )
    final_score: Mapped[float] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0.0,
        comment="최종 점수 (0.2*s1 + 0.1*s2 + 0.7*s3)",
    )
    final_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AnomalyStatus.NORMAL.value,
        index=True,
        comment="normal | anomaly",
    )
    anomaly_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="최종 분석 텍스트",
    )
    ai_model: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="정책기반 AI 모델명",
    )
    scoring_version: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="v1",
        comment="점수 계산 버전",
    )

