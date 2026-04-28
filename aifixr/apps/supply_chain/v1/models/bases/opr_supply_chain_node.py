"""
공급망 노드 테이블 (opr_supply_chain_nodes).
제품 변형별 공급망 구조(트리): 1차 협력사 → 2차 협력사 → …
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.apps.supply_chain.v1.models.enums import SupplyChainNodeStatus
from aifixr.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from .opr_product_variants import ProductVariant
    from .opr_project import Project
    from .opr_supplier import Supplier


class SupplyChainNode(Base, TimestampMixin):
    """공급망 노드 (제품 변형·협력사·차수·상위노드·초대/승인 상태)."""

    __tablename__ = "opr_supply_chain_nodes"
    __table_args__ = {"comment": "공급망 노드 (BOM 단위별 협력사 트리)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="공급망 트리가 속한 프로젝트 (동일 세부제품을 프로젝트별로 분리)",
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("opr_product_variants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="제품 변형 ID",
    )
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("opr_suppliers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="협력사 ID",
    )
    supply_chain_node_id: Mapped[int | None] = mapped_column(
        ForeignKey("opr_supply_chain_nodes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="상위 공급망 노드 ID (1차는 null, 2차는 1차 노드 참조)",
    )
    tier: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="차수 (승인 후 1=1차 협력사, 2=2차 협력사, … / 승인 전 후보는 NULL)",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=SupplyChainNodeStatus.ADDED.value,
        index=True,
        comment="SupplyChainNodeStatus (PCF 목록·레드 플래그)",
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="직상위 차사 승인 시각 (approved 시에만 설정)",
    )
    invitation_id: Mapped[int | None] = mapped_column(
        ForeignKey("inv_invitations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="가입 승인으로 이 노드가 생성될 때 사용한 초대(감사·누가 누구를 초대했는지)",
    )
    node_code: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="세부제품 트리 내 고유 표시 코드(예: A1_1, A1_11). 프로젝트/제품/세부제품은 FK로 복원",
    )

    project: Mapped["Project"] = relationship("Project", foreign_keys=[project_id])
    product_variant: Mapped["ProductVariant"] = relationship(
        "ProductVariant",
        back_populates="supply_chain_nodes",
        foreign_keys=[product_variant_id],
    )
    supplier: Mapped["Supplier"] = relationship(
        "Supplier",
        back_populates="supply_chain_nodes",
        foreign_keys=[supplier_id],
    )
    parent: Mapped["SupplyChainNode | None"] = relationship(
        "SupplyChainNode",
        remote_side="SupplyChainNode.id",
        back_populates="children",
        foreign_keys=[supply_chain_node_id],
    )
    children: Mapped[list["SupplyChainNode"]] = relationship(
        "SupplyChainNode",
        back_populates="parent",
        foreign_keys=[supply_chain_node_id],
        cascade="all, delete-orphan",
    )
