"""정책기반: 이상치 화면용 Gemini 서술 — DB 규칙 결과 + anomaly_reason_embedding 반영."""
from __future__ import annotations

import asyncio
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.anomaly.v1.models.bases import (
    AnomalyElectricityMonthly,
    AnomalyReasonEmbedding,
    AnomalyRuleEvaluation,
)
from aifixr.apps.anomaly.v1.models.transfers.anomaly_api import AnomalyNarrativeOut
from aifixr.apps.anomaly.v1.spokes.agents.anomaly_gemini_client import (
    format_embedding_preview,
    generate_display_narrative,
)
from aifixr.core.config import get_settings


def _fmt_dec(v: Decimal | float | None) -> str:
    if v is None:
        return "null"
    return f"{float(v):g}"


class AnomalyNarrativeService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_display_narrative(self, anomaly_id: int) -> AnomalyNarrativeOut:
        settings = get_settings()
        if not settings.anomaly_ai_enabled or not settings.google_api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ANOMALY_AI_ENABLED=true 이고 GOOGLE_API_KEY 가 필요합니다.",
            )

        db = self._db
        row = (await db.execute(select(AnomalyElectricityMonthly).where(AnomalyElectricityMonthly.id == anomaly_id))).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="anomaly_id 를 찾을 수 없습니다.")

        ev_r = await db.execute(
            select(AnomalyRuleEvaluation)
            .where(AnomalyRuleEvaluation.anomaly_id == anomaly_id)
            .order_by(AnomalyRuleEvaluation.id)
        )
        evals = list(ev_r.scalars().all())

        lines: list[str] = []
        for e in evals:
            lines.append(
                f"- {e.rule_code} (group={e.rule_group}) hit={e.is_hit} "
                f"contrib={_fmt_dec(e.score_contribution)} observed={_fmt_dec(e.observed_value)} "
                f"threshold={_fmt_dec(e.threshold_value)}"
            )
        rule_evaluations_text = "\n".join(lines) if lines else "(평가 로그 없음)"

        metrics = [
            f"전력 {_fmt_dec(row.electricity_mwh)} MWh",
        ]
        if row.waste_ton is not None:
            metrics.append(f"폐기물 {_fmt_dec(row.waste_ton)} ton")
        if row.production_qty is not None:
            metrics.append(f"생산량 {_fmt_dec(row.production_qty)}")
        if row.temperature_c is not None:
            metrics.append(f"온도 {_fmt_dec(row.temperature_c)} °C")
        if row.contract_power_mwh is not None:
            metrics.append(f"계약전력 {_fmt_dec(row.contract_power_mwh)} MWh")
        if row.facility_capacity_mwh is not None:
            metrics.append(f"설비용량 {_fmt_dec(row.facility_capacity_mwh)} MWh")
        metrics_summary = ", ".join(metrics)

        emb_row = (
            await db.execute(select(AnomalyReasonEmbedding).where(AnomalyReasonEmbedding.anomaly_id == anomaly_id))
        ).scalar_one_or_none()

        vec: list[float] | None = None
        if emb_row and emb_row.embedding_vector is not None:
            raw = emb_row.embedding_vector
            if isinstance(raw, list) and raw and all(isinstance(x, (int, float)) for x in raw):
                vec = [float(x) for x in raw]

        dim, preview = format_embedding_preview(vec)
        emb_model = emb_row.embedding_model if emb_row else None
        source_txt = emb_row.source_text if emb_row else (row.anomaly_reason or "")

        ts = float(getattr(row, "timeseries_score", 0) or 0)
        narrative = await asyncio.to_thread(
            generate_display_narrative,
            api_key=settings.google_api_key,
            model_name=settings.gemini_model,
            workplace_name=row.workplace_name,
            reporting_year=row.reporting_year,
            reporting_month=row.reporting_month,
            final_status=row.final_status,
            rule_score=float(row.rule_score or 0),
            final_score=float(row.final_score or 0),
            metrics_summary=metrics_summary,
            rule_engine_reason=(row.anomaly_reason or "").strip() or "(없음)",
            rule_evaluations_text=rule_evaluations_text,
            embedding_model=emb_model,
            embedding_dimension=dim,
            embedding_vector_preview=preview,
            embedded_source_text=source_txt.strip() if source_txt else None,
            score_physical=float(row.rule_score or 0),
            score_timeseries=ts,
            score_relation=float(row.ai_score or 0),
            final_threshold=settings.anomaly_final_threshold,
        )

        if not narrative:
            # Gemini 빈 응답·SDK 오류 시에도 화면은 200 + 규칙 요약 기반 폴백(502는 게이트웨이/프론트 혼동 유발)
            fb = (
                f"{row.workplace_name} {row.reporting_year}년 {row.reporting_month}월 판정({row.final_status})에 대해 "
                f"Gemini가 설명 문장을 반환하지 않았습니다(키·모델·쿼터·네트워크를 확인하세요). "
                f"아래는 DB 규칙 요약입니다.\n\n{(row.anomaly_reason or '').strip() or '(요약 없음)'}"
            )
            return AnomalyNarrativeOut(
                anomaly_id=anomaly_id,
                narrative=fb[:8000],
                embedding_present=vec is not None and len(vec) > 0,
                model_used=f"{settings.gemini_model} (fallback: Gemini 미응답)",
            )

        return AnomalyNarrativeOut(
            anomaly_id=anomaly_id,
            narrative=narrative,
            embedding_present=vec is not None and len(vec) > 0,
            model_used=settings.gemini_model,
        )
