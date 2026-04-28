"""
협력사(SUP) 에너지 정보 탭.
전송 여부는 PCF 앱에서 관리.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class SupEnergyInfo(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 에너지 정보 (직접 입력/엑셀)."""

    __tablename__ = "sup_energy_infos"
    __table_args__ = {"comment": "협력사 에너지 정보"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 ID (opr_product_variants)",
    )
    supply_chain_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_supply_chain_nodes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="공급망 노드 ID (PCF 노드와 동일)",
    )
    sup_workplace_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("sup_workplaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="사업장 마스터 참조",
    )
    sup_contact_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("sup_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="담당자 마스터 참조",
    )
    product_name: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="제품명"
    )
    energy_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="에너지 유형 (InputEnergyType)",
    )
    energy_usage: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="에너지 사용량"
    )
    energy_unit: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="에너지 단위 (kg|MJ|kWh 등)",
    )
    energy_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="에너지 배출계수"
    )
    energy_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="에너지 배출계수 단위"
    )
