"""
원청(OPR) 운송 정보.
엑셀 업로드/직접 입력으로 관리하는 운송정보 탭 데이터.
"""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class OprTransportInfo(Base, TimestampMixin):
    """원청 운송 정보(수기/엑셀 입력)."""

    __tablename__ = "opr_transport_infos"
    __table_args__ = {"comment": "원청 운송 정보 (수기/엑셀 입력)"}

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
    origin_country: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="출발지 국가"
    )
    origin_address_detail: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="출발지 상세 주소"
    )
    destination_country: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="도착지 국가"
    )
    destination_address_detail: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="도착지 상세 주소"
    )
    transport_mode: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        comment="운송 수단 단일(육운·해운·항공·철도)",
    )
    transport_fuel_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="사용연료"
    )
    transport_fuel_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="사용연료량"
    )
    transport_fuel_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="사용연료량 단위"
    )
    transport_qty: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="운송 물량"
    )
    transport_qty_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="물량 단위"
    )
    transport_emission_factor: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="운송 배출계수"
    )
    transport_emission_factor_unit: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="운송 배출계수 단위"
    )
