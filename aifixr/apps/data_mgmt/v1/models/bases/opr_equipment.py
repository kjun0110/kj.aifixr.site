"""
원청(OPR) 주요 설비 정보.
원천시스템에서 인터페이스. 사업장은 opr_workplaces FK로 연결한다.
제품·법인·프로젝트 스코프는 사업장 행을 통해 조회한다.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_workplace import OprWorkplace


class OprEquipment(Base, TimestampMixin):
    """원청 주요 설비 정보 (원천 인터페이스)."""

    __tablename__ = "opr_equipments"
    __table_args__ = {"comment": "원청 주요 설비 정보 (원천 인터페이스)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    opr_workplace_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_workplaces.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="사업장 ID (opr_workplaces)",
    )

    equipment_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="설비유형"
    )
    process_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="공정명")
    equipment_no: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="주요 설비 번호",
    )
    equipment_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="설비명")

    workplace: Mapped["OprWorkplace"] = relationship(
        "OprWorkplace",
        back_populates="equipments",
    )
