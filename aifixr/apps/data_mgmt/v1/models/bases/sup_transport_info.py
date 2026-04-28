"""
협력사(SUP) 운송 정보 탭.
전송 여부는 PCF 앱에서 관리.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class SupTransportInfo(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 운송 정보 (직접 입력/엑셀)."""

    __tablename__ = "sup_transport_infos"
    __table_args__ = {"comment": "협력사 운송 정보"}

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
    origin_country: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="출발지 국가"
    )
    origin_address_detail: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="출발지 상세 주소"
    )
    destination_country: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="도착지 국가"
    )
    destination_address_detail: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="도착지 상세 주소"
    )
    origin_country_code: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
        index=True,
        comment="출발지 ISO 3166-1 alpha-2",
    )
    dest_country_code: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
        index=True,
        comment="도착지 ISO 3166-1 alpha-2",
    )
    transport_mode: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        comment="운송 수단 단일: SupTransportMode land|sea|air|rail (육운·해운·항공·철도)",
    )
    transport_fuel_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="사용연료"
    )
    transport_fuel_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="사용연료량"
    )
    transport_fuel_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="사용연료량 단위"
    )
    transport_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="운송 물량"
    )
    transport_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="물량 단위"
    )
    transport_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="운송 배출계수"
    )
    transport_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="운송 배출계수 단위"
    )
