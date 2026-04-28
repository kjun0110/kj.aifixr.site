"""
원청 사번(employee_id) 자동 채번용 카운터 — 부서 스코프별 마지막 일련.

형식: OPR-{SCOPE}-{일련} (예: OPR-ESG-01). 채번은 OprEmployeeIdService / allocate_* 참고.
"""
from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class IamOprEmployeeIdCounter(Base, TimestampMixin):
    """원청 사번 일련 카운터 (부서 코드당 1행)."""

    __tablename__ = "opr_employee_id_counters"
    __table_args__ = {"comment": "원청 employee_id 자동 채번 — scope_key별 last_serial"}

    scope_key: Mapped[str] = mapped_column(String(16), primary_key=True, comment="ESG, PUR 등")
    last_serial: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="해당 스코프에서 마지막으로 부여한 일련"
    )
