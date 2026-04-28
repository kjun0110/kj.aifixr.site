"""
원청(OPR) 공정 활동 데이터.
[호환 유지용] 서비스 레이어 import 호환을 위해 유지.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class OprProcessActivity(Base, TimestampMixin, MonthlyPeriodMixin):
    """원청 공정 활동 데이터 (레거시/호환 유지)."""

    __tablename__ = "opr_process_activities"
    __table_args__ = {"comment": "원청 공정 활동 데이터 (레거시/호환 유지)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID (opr_projects)",
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="제품 ID (opr_products), 선택",
    )

    process_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="공정명")
    input_material_category: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="투임 자재 카테고리")
    input_material_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="투입자재명")
    input_material_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="투입자재량")
    input_qty_unit: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="투입 수량 단위")
    material_recycling_rate: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="자재 재활용 비율")
    input_energy_type: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="InputEnergyType")
    energy_usage: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="에너지 사용량")
    energy_unit: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="에너지 단위")
    transport_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="TransportType")
    transport_means: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="TransportMeans")
    product_std_weight: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="제품 표준 중량")
    net_weight_actual: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="순중량 실측치")
    output_good_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="산출물(양품)")
    loss_scrap_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="손실량(Scrap)")
    output_waste: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="산출 폐기물")
    emission_factor_id: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="배출계수(EF) ID")
