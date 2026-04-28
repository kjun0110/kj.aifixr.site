"""
원청(OPR) 생산 정보.
엑셀 업로드/직접 입력으로 관리하는 생산정보 탭 데이터.
"""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin


class OprProductionInfo(Base, TimestampMixin):
    """원청 생산 정보(수기/엑셀 입력)."""

    __tablename__ = "opr_production_infos"
    __table_args__ = {"comment": "원청 생산 정보 (수기/엑셀 입력)"}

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
    opr_workplace_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_workplaces.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="사업장 ID (opr_workplaces)",
    )

    production_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="생산량")
    production_qty_unit: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="생산량 단위")
    product_unit_capacity_kg: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="제품단위 실측 중량 (kg per unit)",
    )
    defective_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="불량품량")
    waste_qty: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="폐기물량")
    waste_qty_unit: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="폐기물량 단위")
    waste_emission_factor: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="폐기물 배출계수")
    waste_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="폐기물 배출계수 단위"
    )

    workplace = relationship("OprWorkplace")
