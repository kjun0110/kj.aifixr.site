"""
하위/체인 데이터 요청 헤더.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class DmDataRequest(Base, TimestampMixin):
    __tablename__ = "dm_data_requests"
    __table_args__ = {"comment": "데이터 요청 헤더(원청·1차 요청)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    request_mode: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="chain",
        index=True,
        comment="요청 방식(chain | direct)",
    )
    requester_owner_type: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="opr",
        index=True,
        comment="요청 주체(opr | sup)",
    )
    requester_supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requester_supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requester_tier_snapshot: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="요청 시점 차수 스냅샷",
    )
    requested_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="requested",
        index=True,
        comment="요청 상태(requested | completed | cancelled | expired)",
    )
