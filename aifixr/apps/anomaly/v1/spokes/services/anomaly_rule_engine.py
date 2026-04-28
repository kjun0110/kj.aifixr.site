"""
규칙기반 이상치 평가 (DB 온톨로지 룰 + 월별 지표 행).
MVP: 단일 지표(operator+threshold+concept) 및 expression_text 복합(JSON).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly, AnomalyOntologyConcept, AnomalyOntologyRule


CONCEPT_TO_FIELD: dict[str, str] = {
    "ELECTRICITY_KWH": "electricity_mwh",
    "WASTE_TON": "waste_ton",
    "TEMPERATURE_C": "temperature_c",
    "CONTRACT_POWER_MWH": "contract_power_mwh",
    "FACILITY_CAPACITY_MWH": "facility_capacity_mwh",
}


def normalize_workplace_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _metric_float(row: AnomalyElectricityMonthly, field: str) -> float | None:
    v = getattr(row, field, None)
    if v is None:
        return None
    return float(v)


def _compare(op: str, left: float, right: float) -> bool:
    if op == "gt":
        return left > right
    if op == "gte":
        return left >= right
    if op == "lt":
        return left < right
    if op == "lte":
        return left <= right
    if op == "eq":
        return left == right
    raise ValueError(f"unsupported operator: {op}")


def _eval_condition(row: AnomalyElectricityMonthly, cond: dict[str, Any]) -> tuple[bool, str | None]:
    field = cond.get("field")
    op = cond.get("op")
    value = cond.get("value")
    if not isinstance(field, str) or not isinstance(op, str):
        return False, "invalid_condition"
    observed = _metric_float(row, field)
    if observed is None:
        return False, "missing_metric"
    if not isinstance(value, (int, float)):
        return False, "invalid_threshold"
    ok = _compare(op, observed, float(value))
    return ok, None


def _eval_composite(row: AnomalyElectricityMonthly, spec: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    t = spec.get("type")
    if t == "and":
        conds = spec.get("conditions") or []
        parts: list[bool] = []
        details: list[str] = []
        for c in conds:
            if not isinstance(c, dict):
                continue
            ok, err = _eval_condition(row, c)
            parts.append(ok)
            f = c.get("field", "?")
            o = c.get("op", "?")
            v = c.get("value", "?")
            obs = _metric_float(row, f) if isinstance(f, str) else None
            details.append(f"{f}={obs} ({o} {v}) -> {'hit' if ok else 'miss'}")
        is_hit = len(parts) > 0 and all(parts)
        return is_hit, {"parts": details}
    return False, {"error": "unknown_composite_type"}


@dataclass(frozen=True)
class RuleEvalOutcome:
    is_hit: bool
    observed_value: float | None
    threshold_value: float | None
    evidence_json: dict[str, Any]


def evaluate_rule(
    rule: AnomalyOntologyRule,
    concept: AnomalyOntologyConcept | None,
    row: AnomalyElectricityMonthly,
) -> RuleEvalOutcome:
    if rule.expression_text and rule.expression_text.strip():
        try:
            spec = json.loads(rule.expression_text)
        except json.JSONDecodeError:
            return RuleEvalOutcome(
                False,
                None,
                None,
                {"rule_name": rule.rule_name, "error": "invalid_expression_json"},
            )
        if not isinstance(spec, dict):
            return RuleEvalOutcome(False, None, None, {"rule_name": rule.rule_name, "error": "not_object"})
        is_hit, extra = _eval_composite(row, spec)
        ev = {"rule_name": rule.rule_name, **extra}
        if is_hit:
            ev["detail_ko"] = (
                f"{rule.rule_name}: 계약전력·설비용량 조합이 기준을 만족합니다(고계약전력·저설비용량)."
            )
        return RuleEvalOutcome(is_hit, None, None, ev)

    if concept is None or not concept.concept_code:
        return RuleEvalOutcome(
            False,
            None,
            None,
            {"rule_name": rule.rule_name, "error": "missing_concept"},
        )
    field = CONCEPT_TO_FIELD.get(concept.concept_code)
    if not field:
        return RuleEvalOutcome(
            False,
            None,
            None,
            {"rule_name": rule.rule_name, "error": f"unknown_concept {concept.concept_code}"},
        )
    op = (rule.operator or "").strip().lower()
    if rule.threshold_value is None or not op:
        return RuleEvalOutcome(
            False,
            None,
            None,
            {"rule_name": rule.rule_name, "error": "missing_operator_or_threshold"},
        )
    observed = _metric_float(row, field)
    th = float(rule.threshold_value)
    if observed is None:
        return RuleEvalOutcome(
            False,
            None,
            th,
            {
                "rule_name": rule.rule_name,
                "detail_ko": f"{rule.rule_name}: 지표가 없어 평가를 건너뜁니다.",
                "field": field,
            },
        )
    is_hit = _compare(op, observed, th)
    detail = f"{rule.rule_name}: 관측 {observed:g}, 기준({op}) {th:g}."
    return RuleEvalOutcome(is_hit, observed, th, {"rule_name": rule.rule_name, "detail_ko": detail, "field": field})


def weight_to_decimal(rule: AnomalyOntologyRule) -> Decimal:
    return rule.weight if isinstance(rule.weight, Decimal) else Decimal(str(rule.weight))
