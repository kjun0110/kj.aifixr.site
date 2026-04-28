"""
협력사(SUP) 납품 제품 정보.
생산(납품) 제품 정보 탭 — 화면 컬럼과 동일 스키마. 전송 여부는 pcf 앱에서 관리.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class SupDeliveredProduct(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 납품(생산) 제품 정보."""

    __tablename__ = "sup_delivered_products"
    __table_args__ = {"comment": "협력사 납품(생산) 제품 정보"}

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
        comment="전역/노드 사업장 마스터 참조 (NULL이면 미연결)",
    )
    sup_contact_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("sup_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="전역/노드 담당자 마스터 참조 (NULL이면 미연결)",
    )
    product_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="제품명")
    mineral_origin: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="광물 원산지"
    )
    delivery_date: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="납품일"
    )
    delivery_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="납품 수량(생산량)"
    )
    base_unit: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="납품 단위")
    product_unit_capacity_kg: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="단위 실측 중량 (kg per unit)"
    )
    defective_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="불량품 수량"
    )
    waste_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="폐기물량")
    waste_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="폐기물량 단위"
    )
    waste_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="폐기물 배출계수"
    )
    waste_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="폐기물 배출계수 단위"
    )
