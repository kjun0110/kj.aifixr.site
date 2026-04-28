"""
협력사(SUP) 월별 (공급망 노드·연월)당 이상치 검정 단계.
원청 `opr_monthly_data_states` 와 동일 정책(레드 통과 후 저장 → 노랑 분기).
project_id·product_id·supplier_id 는 비정규화(조회용).
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.enums.opr_outlier_review_phase import OprOutlierReviewPhase
from aifixr.core.database import Base, TimestampMixin


class SupMonthlyDataState(Base, TimestampMixin):
    """협력사 데이터 관리: (공급망 노드, 연·월)당 이상치 검정 단계."""

    __tablename__ = "sup_monthly_data_states"
    __table_args__ = (
        UniqueConstraint(
            "supply_chain_node_id",
            "reporting_year",
            "reporting_month",
            name="uq_sup_monthly_data_state_node_period",
        ),
        {"comment": "협력사 월별 이상치 검정 단계 (sup_* 입력과 별도 메타)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supply_chain_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_supply_chain_nodes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="공급망 노드 ID",
    )
    reporting_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reporting_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    outlier_review_phase: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=OprOutlierReviewPhase.NONE.value,
        index=True,
        comment="OprOutlierReviewPhase 와 동일 값 사용",
    )
