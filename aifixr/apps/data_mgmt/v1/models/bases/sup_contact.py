"""
협력사(SUP) 담당자 정보.
프로젝트·제품·supplier·tier 스코프. 회원가입 시 입력 시 자동 반영 가능.
"""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.bases._mixin import DataScopeMixin, MonthlyPeriodMixin
from aifixr.core.database import Base, TimestampMixin


class SupContact(Base, TimestampMixin, DataScopeMixin, MonthlyPeriodMixin):
    """협력사 담당자 정보."""

    __tablename__ = "sup_contacts"
    __table_args__ = {"comment": "협력사 담당자 정보"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    supply_chain_node_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_supply_chain_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="NULL=전역 담당자, 값 있으면 해당 공급망 노드 전용",
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
        comment="세부제품 ID (opr_product_variants)",
    )
    department_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="부서명")
    position: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="직급")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")
