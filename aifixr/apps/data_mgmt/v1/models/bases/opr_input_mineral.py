"""
원청(OPR) 투입 광물 정보.
엑셀 업로드/직접 입력으로 관리하는 자재 탭 내 투입 광물 데이터.
"""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class OprInputMineral(Base, TimestampMixin):
    """원청 투입 광물 정보(수기/엑셀 입력)."""

    __tablename__ = "opr_input_minerals"
    __table_args__ = {"comment": "원청 투입 광물 정보 (수기/엑셀 입력)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID (opr_projects)",
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 ID (opr_product_variants)",
    )
    reporting_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="입력(데이터) 해당 연도",
    )
    reporting_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="입력(데이터) 해당 월 1~12",
    )
    process_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="공정명")
    input_mineral_type: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="투입 광물 종류")
    input_mineral_amount: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="투입 광물량")
    input_mineral_amount_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="투입 광물량 단위"
    )
    mineral_origin_country: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="광물 원산지")
    mineral_emission_factor: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="광물 배출계수")
    mineral_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="광물 배출계수 단위"
    )
