"""월별 전력 이상치: 물리·시계열 규칙 + 관계 s3는 FT만(미로드 시 s3=0, REL_RATIO 규칙 미사용)."""
from __future__ import annotations

import asyncio
import logging
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly, AnomalyRuleEvaluation
from aifixr.apps.anomaly.v1.models.enums import AnomalyStatus
from aifixr.apps.anomaly.v1.models.transfers.anomaly_api import (
    AnomalyEvaluateOut,
    ElectricityMonthlyEvaluateIn,
    RuleEvaluationItemOut,
)
from aifixr.apps.anomaly.v1.spokes.services.anomaly_rule_engine import normalize_workplace_name
from aifixr.apps.anomaly.v1.spokes.agents.anomaly_ml_inference import (
    ArtifactPred,
    format_ml_appendix,
    run_artifact_inference,
)
from aifixr.apps.anomaly.v1.spokes.services.anomaly_three_axis_service import (
    AxisHits,
    compute_axis_hits,
    weighted_final,
)
from aifixr.core.config import get_settings


def _build_anomaly_reason(
    hits: AxisHits,
    final: float,
    theta: float,
    status: str,
    pred_ft: ArtifactPred | None,
    s3_effective: int,
) -> str:
    lines = [
        f"물리(s1)={'이상' if hits.s1 else '정상'} — 계약초과={hits.phy_contract}, 설비초과={hits.phy_facility}, 30%미만={hits.phy_low30}.",
        f"시계열 전력(s2)={'이상' if hits.s2 else '정상'} — 전월3σ={hits.ts_mom}, 전년동월3σ={hits.ts_yoy}, 직전3월3σ={hits.ts_3m}.",
    ]
    if pred_ft is not None and pred_ft.loaded:
        ap = pred_ft.anomaly_probability
        ap_s = f"{ap:.4f}" if ap is not None else "?"
        lab = "이상" if pred_ft.prediction == "anomaly" else "정상"
        lines.append(
            f"관계분석(FT)={lab} — P(이상)={ap_s}. 가중합 s3={s3_effective}(이상=1·정상=0). REL_RATIO 규칙은 점수에 사용하지 않음.",
        )
    else:
        lines.append(
            f"관계 s3={s3_effective} — FT 미로드·실패 시 s3=0 고정(REL_RATIO 규칙 미사용).",
        )
    lines.append(
        f"가중합 0.2·s1+0.1·s2+0.7·s3={final:.4f}, 임계 θ={theta:.4f} → {'이상치' if status == AnomalyStatus.ANOMALY.value else '정상'}.",
    )
    return "\n".join(lines)


def _relation_model_detail_ko(pred: ArtifactPred) -> str:
    """관계 분석 카드( REL_RATIO 행 )에 넣을 관계분석(FT) 설명."""
    ap = pred.anomaly_probability
    ap_s = f"{ap:.4f}" if ap is not None else "?"
    lab = "이상" if pred.prediction == "anomaly" else "정상"
    return f"관계분석 모델(FT-Transformer) 결과: 판정={lab}, P(이상)={ap_s}."


def _eval_rows(
    *,
    anomaly_id: int,
    hits: AxisHits,
    relation_display: tuple[bool, str] | None = None,
) -> list[AnomalyRuleEvaluation]:
    """REL_RATIO 행은 UI 관계 카드용. FT 있으면 모델 문구·히트, 없으면 미로드 안내(규칙 REL_RATIO로 점수 내지 않음)."""

    def ev(
        code: str,
        group: str,
        is_hit: bool,
        detail: str,
    ) -> AnomalyRuleEvaluation:
        return AnomalyRuleEvaluation(
            anomaly_id=anomaly_id,
            rule_code=code,
            rule_group=group,
            is_hit=is_hit,
            score_contribution=Decimal("1") if is_hit else Decimal("0"),
            observed_value=None,
            threshold_value=None,
            evidence_json={"detail_ko": detail},
        )

    if relation_display is not None:
        rel_hit, rel_detail = relation_display
    else:
        rel_hit = False
        rel_detail = (
            "관계분석(FT)가 로드되지 않았습니다. 가중합 s3는 0으로 두었으며 "
            "전력/생산 REL_RATIO 규칙은 점수에 반영하지 않습니다."
        )

    return [
        ev(
            "PHY_CONTRACT",
            "physical",
            hits.phy_contract,
            "전력 사용량이 계약전력을 초과하면 이상(물리).",
        ),
        ev(
            "PHY_FACILITY",
            "physical",
            hits.phy_facility,
            "전력 사용량이 설비용량을 초과하면 이상(물리).",
        ),
        ev(
            "PHY_LOW30",
            "physical",
            hits.phy_low30,
            "전력 사용량이 계약전력의 30% 미만이면 이상(물리).",
        ),
        ev("TS_MOM", "timeseries", hits.ts_mom, "전력 전월 대비 증감이 과거 분포 대비 3σ 초과."),
        ev("TS_YOY", "timeseries", hits.ts_yoy, "전력 전년 동월 대비 증감이 과거 동월 YoY 분포 대비 3σ 초과."),
        ev("TS_3M", "timeseries", hits.ts_3m, "전력이 직전 3개월 평균·분산 대비 3σ 초과."),
        ev("REL_RATIO", "relation", rel_hit, rel_detail),
    ]


class AnomalyEvaluateService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def evaluate_electricity_monthly(self, body: ElectricityMonthlyEvaluateIn) -> AnomalyEvaluateOut:
        db = self._db
        settings = get_settings()
        theta = settings.anomaly_final_threshold
        norm = normalize_workplace_name(body.workplace_name)

        q = select(AnomalyElectricityMonthly).where(
            AnomalyElectricityMonthly.workplace_name_norm == norm,
            AnomalyElectricityMonthly.reporting_year == body.reporting_year,
            AnomalyElectricityMonthly.reporting_month == body.reporting_month,
        )
        existing = (await db.execute(q)).scalar_one_or_none()
        is_new = existing is None

        if body.preserve_existing_metrics and is_new:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "preserve_existing_metrics 는 이미 DB에 해당 사업장·년·월 행이 있을 때만 사용할 수 있습니다. "
                    "CSV 시드 후 다시 시도하거나, 이 플래그를 끄고 지표를 보내 새 행을 만드세요."
                ),
            )

        row = existing
        if row is None:
            row = AnomalyElectricityMonthly(
                workplace_name=body.workplace_name.strip(),
                workplace_name_norm=norm,
                reporting_year=body.reporting_year,
                reporting_month=body.reporting_month,
            )
            db.add(row)
            # electricity_mwh 는 NOT NULL — 아래에서 지표를 채운 뒤 flush

        row.workplace_name = body.workplace_name.strip()
        if not (body.preserve_existing_metrics and not is_new):
            row.electricity_mwh = Decimal(str(body.electricity_mwh))
            row.waste_ton = Decimal(str(body.waste_ton)) if body.waste_ton is not None else None
            row.production_qty = Decimal(str(body.production_qty)) if body.production_qty is not None else None
            row.temperature_c = Decimal(str(body.temperature_c)) if body.temperature_c is not None else None
            row.contract_power_mwh = Decimal(str(body.contract_power_mwh)) if body.contract_power_mwh is not None else None
            row.facility_capacity_mwh = (
                Decimal(str(body.facility_capacity_mwh)) if body.facility_capacity_mwh is not None else None
            )
        await db.flush()

        hist_q = (
            select(AnomalyElectricityMonthly)
            .where(AnomalyElectricityMonthly.workplace_name_norm == norm)
            .order_by(
                AnomalyElectricityMonthly.reporting_year,
                AnomalyElectricityMonthly.reporting_month,
            )
        )
        history = list((await db.execute(hist_q)).scalars().all())

        hits = compute_axis_hits(row, history)
        s1, s2 = hits.s1, hits.s2

        pred_ft: ArtifactPred | None = None
        relation_display: tuple[bool, str] | None = None
        if settings.anomaly_ml_artifacts_inference_enabled:
            try:
                em_ft = float(row.electricity_mwh)
                wt_ft = float(row.waste_ton) if row.waste_ton is not None else None
                pq_ft = float(row.production_qty) if row.production_qty is not None else None
                tc_ft = float(row.temperature_c) if row.temperature_c is not None else None
                pred_ft = await asyncio.to_thread(
                    run_artifact_inference,
                    reporting_year=body.reporting_year,
                    reporting_month=body.reporting_month,
                    electricity_mwh=em_ft,
                    waste_ton=wt_ft,
                    production_qty=pq_ft,
                    temperature_c=tc_ft,
                )
                if pred_ft.loaded:
                    relation_display = (
                        pred_ft.prediction == "anomaly",
                        _relation_model_detail_ko(pred_ft),
                    )
            except Exception:
                logger.exception(
                    "관계분석(FT) 추론 실패 — s3=0, REL_RATIO 규칙은 가중합에 쓰지 않습니다.",
                )
                pred_ft = None

        if pred_ft is not None and pred_ft.loaded:
            s3 = 1 if pred_ft.prediction == "anomaly" else 0
        else:
            s3 = 0

        final_f = weighted_final(s1, s2, s3)
        is_anomaly = final_f >= theta

        await db.execute(delete(AnomalyRuleEvaluation).where(AnomalyRuleEvaluation.anomaly_id == row.id))
        for ev in _eval_rows(anomaly_id=row.id, hits=hits, relation_display=relation_display):
            db.add(ev)
        try:
            await db.flush()
        except IntegrityError as e:
            logger.exception("anomaly_rule_evaluation 저장 실패 — anomaly_ontology_rules 시드 확인")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "규칙 로그 저장에 실패했습니다. DB에 anomaly_ontology_rules(PHY_CONTRACT 등) 시드가 있는지 "
                    "Alembic 마이그레이션을 적용했는지 확인하세요."
                ),
            ) from e

        eval_rows = (
            (
                await db.execute(
                    select(AnomalyRuleEvaluation)
                    .where(AnomalyRuleEvaluation.anomaly_id == row.id)
                    .order_by(AnomalyRuleEvaluation.id)
                )
            )
            .scalars()
            .all()
        )
        out_items = [RuleEvaluationItemOut.model_validate(e) for e in eval_rows]

        row.rule_score = Decimal(str(s1))
        row.timeseries_score = Decimal(str(s2))
        row.ai_score = Decimal(str(s3))
        row.final_score = Decimal(str(round(final_f, 6)))
        row.final_status = AnomalyStatus.ANOMALY.value if is_anomaly else AnomalyStatus.NORMAL.value
        row.scoring_version = "v2-three-axis"
        base_reason = _build_anomaly_reason(
            hits,
            final_f,
            theta,
            row.final_status,
            pred_ft if settings.anomaly_ml_artifacts_inference_enabled else None,
            s3,
        )

        ml_dladapter_loaded = False
        ml_dladapter_prediction: str | None = None
        ml_dladapter_anomaly_probability: float | None = None
        ml_ft_loaded = False
        ml_ft_prediction: str | None = None
        ml_ft_anomaly_probability: float | None = None

        if settings.anomaly_ml_artifacts_inference_enabled and pred_ft is not None:
            ml_ft_loaded = pred_ft.loaded
            ml_ft_prediction = pred_ft.prediction
            ml_ft_anomaly_probability = pred_ft.anomaly_probability
            row.anomaly_reason = f"{base_reason}\n\n{format_ml_appendix(pred_ft)}"
            row.ai_model = "관계분석" if pred_ft.loaded else None
        else:
            row.anomaly_reason = base_reason
            row.ai_model = None

        await db.flush()
        await db.refresh(row)

        return AnomalyEvaluateOut(
            anomaly_id=row.id,
            workplace_name_norm=row.workplace_name_norm,
            rule_evaluations=out_items,
            rule_score=float(row.rule_score),
            score_physical=float(s1),
            score_timeseries=float(s2),
            score_relation=float(s3),
            final_score=float(row.final_score),
            final_threshold=theta,
            final_status=row.final_status,
            anomaly_reason=row.anomaly_reason,
            scoring_version=row.scoring_version,
            ml_dladapter_loaded=ml_dladapter_loaded,
            ml_dladapter_prediction=ml_dladapter_prediction,
            ml_dladapter_anomaly_probability=ml_dladapter_anomaly_probability,
            ml_ft_transformer_loaded=ml_ft_loaded,
            ml_ft_transformer_prediction=ml_ft_prediction,
            ml_ft_transformer_anomaly_probability=ml_ft_anomaly_probability,
            relation_model_status=ml_ft_prediction if ml_ft_loaded else None,
        )
