"""
협력사 직하위 등록 시 입력하는 공급 계약 (sup_supply_contracts).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_supply_chain_node import SupplyChainNode


class SupSupplyContract(Base, TimestampMixin):
    """직하위 공급망 노드 1건당 협력사가 입력한 납품 품목·기간·월 동일 계획 수량."""

    __tablename__ = "sup_supply_contracts"
    __table_args__ = {"comment": "협력사 직하위 등록 시 공급 계약(노드 1:1)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    supply_chain_node_id: Mapped[int] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    supplied_item_name: Mapped[str] = mapped_column(Text, nullable=False)
    supplied_item_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    contract_start: Mapped[date] = mapped_column(Date, nullable=False)
    contract_end: Mapped[date] = mapped_column(Date, nullable=False)
    monthly_planned_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)

    supply_chain_node: Mapped["SupplyChainNode"] = relationship(
        "SupplyChainNode",
        foreign_keys=[supply_chain_node_id],
    )
