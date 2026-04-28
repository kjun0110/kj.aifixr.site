"""
협력사(SUP) 데이터 제출 단위 상태.
(공급망 노드, 연·월)당 1행 — PCF `child_supply_chain_node_id` 축과 정합.
project_id·product_id·supplier_id는 조회·알림용 비정규화.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.data_mgmt.v1.models.enums import SupSubmissionStatus
from aifixr.core.database import Base, TimestampMixin


class SupDataSubmission(Base, TimestampMixin):
    """협력사 제출 패키지. 노드·연월당 1건."""

    __tablename__ = "sup_data_submissions"
    __table_args__ = (
        UniqueConstraint(
            "supply_chain_node_id",
            "reporting_year",
            "reporting_month",
            name="uq_sup_data_submission_node_period",
        ),
        {"comment": "협력사 데이터 제출 단위·전송·승인 상태"},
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
        comment="제품 ID (opr_products)",
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="협력사 ID (opr_suppliers)",
    )
    supply_chain_node_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_supply_chain_nodes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="공급망 노드 ID (PCF·sup_* 명세와 동일 스코프)",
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
        comment="데이터 해당 월 (1~12)",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=SupSubmissionStatus.DRAFT.value,
        index=True,
        comment="SupSubmissionStatus",
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="마지막 전송(제출) 시각",
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="직상위 승인 시각",
    )
    revision_note: Mapped[str | None] = mapped_column(
        String(2000),
        nullable=True,
        comment="직상위 수정요청 시 최신 요청 사유(요약, 상세는 로그)",
    )

    status_logs: Mapped[list["SupSubmissionStatusLog"]] = relationship(
        "SupSubmissionStatusLog",
        back_populates="submission",
        cascade="all, delete-orphan",
    )
