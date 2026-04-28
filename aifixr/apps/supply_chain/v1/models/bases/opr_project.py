"""
프로젝트 테이블 (opr_projects).
지사별 프로젝트, 기간·코드 포함 (예: 2026 Battery Program).
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin


class Project(Base, TimestampMixin):
    """프로젝트."""

    __tablename__ = "opr_projects"
    __table_args__ = {"comment": "프로젝트"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cust_branch_id: Mapped[int] = mapped_column(
        ForeignKey("opr_cust_branches.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="고객사 지사 ID (지사당 프로젝트 1개)",
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="프로젝트명")
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="프로젝트 코드 (예: PRJ_2026_BATT)",
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, comment="시작일")
    end_date: Mapped[date] = mapped_column(Date, nullable=False, comment="종료일")

    branch: Mapped["Branch"] = relationship("Branch", back_populates="project")
    product_links: Mapped[list["ProjectProduct"]] = relationship(
        "ProjectProduct",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    product_variant_scopes: Mapped[list["ProjectProductVariantScope"]] = relationship(
        "ProjectProductVariantScope",
        back_populates="project",
        cascade="all, delete-orphan",
    )
