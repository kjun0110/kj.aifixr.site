"""
환경성적표지 등 탄소발자국(kg CO2 eq.) 참조 계수 — 조회 전용 마스터.
"""
from decimal import Decimal

from sqlalchemy import Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base


class RefEprCo2eFactor(Base):
    """EPR/표준 LCI 탄소 계수 참조 테이블."""

    __tablename__ = "ref_epr_co2e_factors"
    __table_args__ = {"comment": "환경성적표지 등 참조 탄소발자국 계수(조회 전용)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dataset_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="출처·버전 키(예: epr_20210802)",
    )
    major_category: Mapped[str] = mapped_column(Text, nullable=False, comment="대분류")
    sub_category: Mapped[str] = mapped_column(Text, nullable=False, comment="구분")
    item_name: Mapped[str] = mapped_column(Text, nullable=False, comment="원료·에너지(항목명)")
    activity_unit: Mapped[str] = mapped_column(String(64), nullable=False, comment="활동 단위")
    co2e_factor: Mapped[Decimal] = mapped_column(
        Numeric(24, 12),
        nullable=False,
        comment="탄소발자국 계수 (kg CO2 eq. / activity_unit)",
    )
