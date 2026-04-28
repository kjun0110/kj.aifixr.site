"""
하위 공급망 노드 → 직상위(또 다른 노드 또는 원청)로 PCF/입력데이터 공유 동의·전송 상태.
parent_supply_chain_node_id 가 NULL 이면 수신자는 원청(OPR)으로 간주.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.pcf.v1.models.enums import PcfShareStatus
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .pcf_result_contribution import PcfResultContribution


class PcfUpstreamShare(Base, TimestampMixin):
    """하위 차사 노드 단위 공유 (연·월당 1행)."""

    __tablename__ = "pcf_upstream_shares"
    __table_args__ = (
        UniqueConstraint(
            "child_supply_chain_node_id",
            "reporting_year",
            "reporting_month",
            name="uq_pcf_upstream_share_child_period",
        ),
        {"comment": "하위→상위 PCF·데이터 공유"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    child_supply_chain_node_id: Mapped[int] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="전송 주체(하위) 공급망 노드",
    )
    parent_supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="수신 직상위 노드; NULL이면 원청(OPR) 수신",
    )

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
        comment="노드가 속한 제품 변형 (조회 편의)",
    )

    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PcfShareStatus.NOT_SHARED.value,
        index=True,
        comment="PcfShareStatus",
    )
    shared_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sup_data_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("sup_data_submissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="연계 제출 건(선택)",
    )

    contributions: Mapped[list["PcfResultContribution"]] = relationship(
        "PcfResultContribution",
        back_populates="upstream_share",
    )
