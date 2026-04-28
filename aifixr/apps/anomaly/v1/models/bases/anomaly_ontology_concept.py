"""
이상치 도메인 온톨로지 개념 사전.
"""
from __future__ import annotations

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class AnomalyOntologyConcept(Base, TimestampMixin):
    __tablename__ = "anomaly_ontology_concepts"
    __table_args__ = {"comment": "이상치 온톨로지 개념 사전"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    concept_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="개념 코드 (예: ELECTRICITY_USAGE)",
    )
    concept_name_ko: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="개념 한글명",
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_hint: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="권장 단위 힌트 (예: kWh)",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

