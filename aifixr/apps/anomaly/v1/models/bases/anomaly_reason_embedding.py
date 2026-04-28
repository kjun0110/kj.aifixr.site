"""
이상치 분석 텍스트 임베딩 저장.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class AnomalyReasonEmbedding(Base, TimestampMixin):
    __tablename__ = "anomaly_reason_embedding"
    __table_args__ = (
        UniqueConstraint("anomaly_id", name="uq_anomaly_reason_embedding_anomaly_id"),
        Index("ix_anomaly_reason_embedding_model", "embedding_model"),
        {"comment": "이상치 원인 텍스트 임베딩 저장"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    anomaly_id: Mapped[int] = mapped_column(
        ForeignKey("anomaly_electricity_monthly.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    embedding_model: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="gemini-embedding-001",
        comment="임베딩 모델명",
    )
    embedding_vector: Mapped[list[float] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="임베딩 벡터(JSON 배열)",
    )
    source_text: Mapped[str] = mapped_column(Text, nullable=False, comment="임베딩 입력 원문")

