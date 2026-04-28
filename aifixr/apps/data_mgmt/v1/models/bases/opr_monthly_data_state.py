"""
원청(OPR) 월별 스코프(프로젝트·제품·연월)당 이상치 검정 단계 등 메타.
공정활동 행(opr_process_activities)은 동일 스코프에 여러 행 — 상태는 월 단위로 1건.
"""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.enums.opr_outlier_review_phase import OprOutlierReviewPhase
from aifixr.core.database import Base, TimestampMixin


class OprMonthlyDataState(Base, TimestampMixin):
    """원청 데이터 관리: (project, product, 연·월)당 이상치 검정 단계."""

    __tablename__ = "opr_monthly_data_states"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "product_id",
            "reporting_year",
            "reporting_month",
            name="uq_opr_monthly_data_state_scope",
        ),
        {"comment": "원청 월별 이상치 검정 단계 등 (공정활동과 별도 메타)"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID (opr_projects)",
    )
    product_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="제품 ID (opr_products); 세부제품은 product로 귀속",
    )
    reporting_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="데이터 해당 연도",
    )
    reporting_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="1~12",
    )
    outlier_review_phase: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=OprOutlierReviewPhase.NONE.value,
        index=True,
        comment="OprOutlierReviewPhase",
    )
