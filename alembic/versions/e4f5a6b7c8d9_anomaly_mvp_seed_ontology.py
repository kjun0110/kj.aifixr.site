"""Anomaly MVP: 온톨로지 개념·규칙 시드 (규칙기반 v1).

Revision ID: e4f5a6b7c8d9
Revises: c3d4e5f6a7b8
"""

from __future__ import annotations

import json
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

revision: str = "e4f5a6b7c8d9"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO anomaly_ontology_concepts (concept_code, concept_name_ko, description, unit_hint, is_active)
        VALUES
          ('ELECTRICITY_KWH', '전력 사용량', '월별 전력 사용량(MWh)', 'MWh', TRUE),
          ('WASTE_TON', '폐기물 배출량', '월별 폐기물', 'ton', TRUE),
          ('TEMPERATURE_C', '평균 온도', '월별 평균 온도', '°C', TRUE),
          ('CONTRACT_POWER_MWH', '계약전력', '계약전력', 'MWh', TRUE),
          ('FACILITY_CAPACITY_MWH', '설비용량', '설비용량', 'MWh', TRUE)
        ON CONFLICT (concept_code) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO anomaly_ontology_rules (
            rule_code, rule_name, rule_group, concept_id, operator, threshold_value, expression_text, weight, is_active
        )
        SELECT 'PHY_001', '전력 사용량 상한', 'physical', c.id, 'gt', 130, NULL, 0.25, TRUE
        FROM anomaly_ontology_concepts c WHERE c.concept_code = 'ELECTRICITY_KWH'
        ON CONFLICT (rule_code) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO anomaly_ontology_rules (
            rule_code, rule_name, rule_group, concept_id, operator, threshold_value, expression_text, weight, is_active
        )
        SELECT 'PHY_002', '폐기물 배출 상한', 'physical', c.id, 'gt', 18, NULL, 0.25, TRUE
        FROM anomaly_ontology_concepts c WHERE c.concept_code = 'WASTE_TON'
        ON CONFLICT (rule_code) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO anomaly_ontology_rules (
            rule_code, rule_name, rule_group, concept_id, operator, threshold_value, expression_text, weight, is_active
        )
        SELECT 'PHY_003', '평균 온도 상한', 'physical', c.id, 'gt', 28, NULL, 0.25, TRUE
        FROM anomaly_ontology_concepts c WHERE c.concept_code = 'TEMPERATURE_C'
        ON CONFLICT (rule_code) DO NOTHING;
        """
    )
    # JSON 안의 ":3200" 등이 SQLAlchemy text 바인드로 오인되므로 파라미터로 전달
    phy004_expr = json.dumps(
        {
            "type": "and",
            "conditions": [
                {"field": "contract_power_mwh", "op": "gt", "value": 3200},
                {"field": "facility_capacity_mwh", "op": "lt", "value": 1800},
            ],
        },
        separators=(",", ":"),
    )
    op.get_bind().execute(
        text(
            """
            INSERT INTO anomaly_ontology_rules (
                rule_code, rule_name, rule_group, concept_id, operator, threshold_value, expression_text, weight, is_active
            )
            VALUES (
                'PHY_004',
                :rule_name,
                'physical',
                NULL,
                NULL,
                NULL,
                :expr,
                0.25,
                TRUE
            )
            ON CONFLICT (rule_code) DO NOTHING
            """
        ),
        {"rule_name": "계약전력 대비 설비용량 비정상 조합", "expr": phy004_expr},
    )


def downgrade() -> None:
    op.execute("DELETE FROM anomaly_ontology_rules WHERE rule_code IN ('PHY_001','PHY_002','PHY_003','PHY_004');")
    op.execute(
        """
        DELETE FROM anomaly_ontology_concepts
        WHERE concept_code IN (
          'ELECTRICITY_KWH','WASTE_TON','TEMPERATURE_C','CONTRACT_POWER_MWH','FACILITY_CAPACITY_MWH'
        );
        """
    )
