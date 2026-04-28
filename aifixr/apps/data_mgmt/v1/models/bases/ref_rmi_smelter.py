"""
RMI 책임광물 이니셔티브(RMI) 스멜터/정련소 목록 — CMRT·AMRT·EMRT Export CSV 기반 조회 전용 마스터.
"""

from __future__ import annotations

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base


class RefRmiSmelter(Base):
    """RMI 스멜터 목록(Export 파일 단위 report_type 구분)."""

    __tablename__ = "ref_rmi_smelters"
    __table_args__ = (
        Index("ix_ref_rmi_smelters_report_smelter_id", "report_type", "smelter_id"),
        {"comment": "RMI 스멜터/정련소 참조 목록(CMRT·AMRT·EMRT Export)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    report_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        index=True,
        comment="출처 보고서 종류: CMRT | AMRT | EMRT",
    )
    metal: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="금속(Metal)"
    )
    smelter_reference: Mapped[str] = mapped_column(
        Text, nullable=False, comment="스멜터 참조명(Smelter Reference)"
    )
    standard_smelter_name: Mapped[str] = mapped_column(
        Text, nullable=False, comment="표준 스멜터명(Standard Smelter Name)"
    )
    country: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="국가(Country)"
    )
    smelter_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="RMI 스멜터 ID(Smelter ID, 예: CID002763)",
    )
    city: Mapped[str] = mapped_column(String(255), nullable=False, comment="도시(City)")
    state_province: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="주·지역(State Province)"
    )
