"""규칙기반: DB에 적재된 월별 전력 행 조회 (프론트 표시용)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly
from aifixr.apps.anomaly.v1.models.transfers.anomaly_api import ElectricityMonthlyRowOut
from aifixr.apps.anomaly.v1.spokes.services.anomaly_rule_engine import normalize_workplace_name


class AnomalyElectricityMonthlyReadService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_workplace_period(
        self,
        *,
        workplace_name: str,
        reporting_year: int,
        reporting_month: int,
    ) -> ElectricityMonthlyRowOut | None:
        norm = normalize_workplace_name(workplace_name)
        q = select(AnomalyElectricityMonthly).where(
            AnomalyElectricityMonthly.workplace_name_norm == norm,
            AnomalyElectricityMonthly.reporting_year == reporting_year,
            AnomalyElectricityMonthly.reporting_month == reporting_month,
        )
        row = (await self._db.execute(q)).scalar_one_or_none()
        if row is None:
            return None

        def f(x: object) -> float | None:
            if x is None:
                return None
            return float(x)

        def f_nonneg(x: object) -> float | None:
            """Pydantic ge=0 와 맞추기 — DB에 음수·오염 값이 있어도 조회 500 방지."""
            if x is None:
                return None
            return max(0.0, float(x))

        def f_nonneg_req(x: object) -> float:
            return max(0.0, float(x))

        return ElectricityMonthlyRowOut(
            anomaly_id=row.id,
            workplace_name=row.workplace_name,
            reporting_year=row.reporting_year,
            reporting_month=row.reporting_month,
            electricity_mwh=f_nonneg_req(row.electricity_mwh),
            waste_ton=f(row.waste_ton),
            production_qty=f(row.production_qty),
            temperature_c=f(row.temperature_c),
            contract_power_mwh=f_nonneg(row.contract_power_mwh),
            facility_capacity_mwh=f_nonneg(row.facility_capacity_mwh),
            final_status=row.final_status,
            anomaly_reason=row.anomaly_reason,
        )
