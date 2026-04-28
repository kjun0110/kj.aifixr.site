"""
data_mgmt 공통 믹스인.
입력 주체(원청/협력사·차수) 및 프로젝트·제품 스코프 표현.
전송 여부는 PCF 앱(pcf)에서 관리.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_mgmt.v1.models.enums import DataOwnerType
from aifixr.apps.supply_chain.v1.models.enums import PartnerTier


class MonthlyPeriodMixin:
    """
    매월 입력·적재 구분. 해당 행이 어느 연·월 데이터인지 표시 (예: 2025년 3월 → 2025, 3).
    월은 DB에 int(1~12); 검증·UI는 enums **ReportingMonth** 사용.
    """
    reporting_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="데이터 해당 연도 (예: 2025)",
    )
    reporting_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
        comment="데이터 해당 월 1~12 (ReportingMonth와 동일 값)",
    )


class DataScopeMixin:
    """
    데이터 입력 주체 및 프로젝트/제품 스코프.
    - owner_type: 'opr'(원청) | 'sup'(협력사)
    - tier: 0=원청, 1=1차, 2=2차, ...
    - project_id, product_id, supplier_id: 스코프 (supplier_id는 SUP일 때만)
    """
    owner_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=DataOwnerType.SUP.value,
        index=True,
        comment="입력 주체: DataOwnerType (opr|sup)",
    )
    tier: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=PartnerTier.OPR.value,
        index=True,
        comment="차수: PartnerTier (supply_chain.enums, 0=원청)",
    )
    project_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="프로젝트 ID (opr_projects)",
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("opr_products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="제품 ID (opr_products), 선택적",
    )
    supplier_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("opr_suppliers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="협력사 ID (opr_suppliers), SUP일 때 사용",
    )
