"""anomaly_electricity_monthly: 전력량 kWh → MWh (컬럼명·값·PHY_001 임계).

Revision ID: f1a2b3c4d5e6
Revises: e4f5a6b7c8d9
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect, text

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e4f5a6b7c8d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    cols = {c["name"] for c in insp.get_columns("anomaly_electricity_monthly")}
    if "electricity_kwh" in cols:
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN electricity_kwh TO electricity_mwh"))
        op.execute(text("UPDATE anomaly_electricity_monthly SET electricity_mwh = electricity_mwh / 1000"))
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_rules
            SET threshold_value = threshold_value / 1000
            WHERE rule_code = 'PHY_001'
              AND threshold_value IS NOT NULL
              AND threshold_value >= 1000
            """
        )
    )
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET unit_hint = 'MWh',
                description = '월별 전력 사용량(MWh)'
            WHERE concept_code = 'ELECTRICITY_KWH'
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    cols = {c["name"] for c in insp.get_columns("anomaly_electricity_monthly")}
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_rules
            SET threshold_value = threshold_value * 1000
            WHERE rule_code = 'PHY_001'
              AND threshold_value IS NOT NULL
              AND threshold_value < 1000
            """
        )
    )
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET unit_hint = 'kWh',
                description = '월별 전력 사용량'
            WHERE concept_code = 'ELECTRICITY_KWH'
            """
        )
    )
    if "electricity_mwh" in cols:
        op.execute(text("UPDATE anomaly_electricity_monthly SET electricity_mwh = electricity_mwh * 1000"))
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN electricity_mwh TO electricity_kwh"))
