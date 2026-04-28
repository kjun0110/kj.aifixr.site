"""협력사 간 데이터 수정 요청."""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class SupModificationRequest(Base, TimestampMixin):
    __tablename__ = "sup_modification_requests"
    __table_args__ = {"comment": "직상위→하위 수정요청"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=True,
        comment="발신 협력사; OPR 발신 시 NULL",
    )
    to_supplier_id: Mapped[int] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="requested")
