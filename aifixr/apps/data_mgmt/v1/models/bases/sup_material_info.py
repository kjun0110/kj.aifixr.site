"""
협력사(SUP) 자재 정보 탭.
생산(납품) 제품 정보의 제품명과 연동. 전송 여부는 PCF 앱에서 관리.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class SupMaterialInfo(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 자재 정보 (직접 입력/엑셀)."""

    __tablename__ = "sup_material_infos"
    __table_args__ = {"comment": "협력사 자재 정보"}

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
        String(255), nullable=False, comment="제품명 (납품 탭과 동일 라벨)"
    )
    input_material_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="투입 자재명"
    )
    input_material_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="투입량"
    )
    input_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="투입량 단위"
    )
    material_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="자재 배출계수"
    )
    material_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="자재 배출계수 단위"
    )
    input_mineral_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="투입 광물 종류"
    )
    input_mineral_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="투입 광물량"
    )
    input_mineral_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="투입 광물량 단위"
    )
    mineral_origin: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="광물 원산지"
    )
    mineral_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="광물 배출계수"
    )
    mineral_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="광물 배출계수 단위"
    )
