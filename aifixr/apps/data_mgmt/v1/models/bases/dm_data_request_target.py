"""
데이터 요청 대상(수신자) 행.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class DmDataRequestTarget(Base, TimestampMixin):
    __tablename__ = "dm_data_request_targets"
    __table_args__ = (
        UniqueConstraint(
            "data_request_id",
            "target_supply_chain_node_id",
            name="uq_dm_data_request_target_request_node",
        ),
        {"comment": "데이터 요청 대상별 상태"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    data_request_id: Mapped[int] = mapped_column(
        ForeignKey("dm_data_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_supply_chain_node_id: Mapped[int] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_supplier_id: Mapped[int] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_tier_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="requested",
        index=True,
        comment="대상 상태(requested | completed | rejected)",
    )
    assigned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
