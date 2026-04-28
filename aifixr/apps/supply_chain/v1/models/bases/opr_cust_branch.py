"""
고객사 소속 지사 테이블 (opr_cust_branches).
예: Audi Germany.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_customer import Customer
    from .opr_project import Project


class Branch(Base, TimestampMixin):
    """지사."""

    __tablename__ = "opr_cust_branches"
    __table_args__ = {"comment": "고객사 소속 지사"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("opr_customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="고객사 ID",
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="지사명")
    code: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="지사 코드"
    )

    customer: Mapped["Customer"] = relationship("Customer", back_populates="branches")
    project: Mapped["Project | None"] = relationship(
        "Project",
        back_populates="branch",
        uselist=False,
        cascade="all, delete-orphan",
    )
