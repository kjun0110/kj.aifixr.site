"""
PCF 결과를 구성하는 기여 행 (자사 직접분 vs 하위 공유분).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.pcf.v1.models.enums import PcfContributionSource
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_product_result import PcfProductResult
    from .pcf_upstream_share import PcfUpstreamShare


class PcfResultContribution(Base, TimestampMixin):
    """집계 내역(감사·화면 분해용)."""

    __tablename__ = "pcf_result_contributions"
    __table_args__ = {"comment": "PCF 결과 기여 분해"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    pcf_product_result_id: Mapped[int] = mapped_column(
        ForeignKey("pcf_product_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="PcfContributionSource",
    )
    co2e_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(24, 8),
        nullable=True,
        comment="해당 기여분 CO2e (kg, 기능단위 기준 합과 total 일치하도록 앱에서 관리)",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    label: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="화면용 설명 (예: 자사 공정, 하위 A사)",
    )

    pcf_upstream_share_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_upstream_shares.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="UPSTREAM_SHARE 일 때 연계 공유 행",
    )
    ref_pcf_product_result_id: Mapped[int | None] = mapped_column(
        ForeignKey("pcf_product_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="반영한 하위 측 PCF 결과 스냅샷",
    )

    product_result: Mapped["PcfProductResult"] = relationship(
        "PcfProductResult",
        back_populates="contributions",
        foreign_keys=[pcf_product_result_id],
    )
    upstream_share: Mapped["PcfUpstreamShare | None"] = relationship(
        "PcfUpstreamShare",
        back_populates="contributions",
    )
    ref_product_result: Mapped["PcfProductResult | None"] = relationship(
        "PcfProductResult",
        foreign_keys=[ref_pcf_product_result_id],
    )
