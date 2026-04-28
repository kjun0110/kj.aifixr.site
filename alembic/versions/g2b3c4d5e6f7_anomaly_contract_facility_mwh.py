"""anomaly: 계약/설비 컬럼·개념을 MWh로 통일.

Revision ID: g2b3c4d5e6f7
Revises: f1a2b3c4d5e6
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
from sqlalchemy import inspect, text

revision: str = "g2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    cols = {c["name"] for c in insp.get_columns("anomaly_electricity_monthly")}

    if "contract_power_kw" in cols and "contract_power_mwh" not in cols:
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN contract_power_kw TO contract_power_mwh"))
    if "facility_capacity_kva" in cols and "facility_capacity_mwh" not in cols:
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN facility_capacity_kva TO facility_capacity_mwh"))

    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET concept_code = 'CONTRACT_POWER_MWH',
                unit_hint = 'MWh',
                description = '계약전력(MWh)'
            WHERE concept_code = 'CONTRACT_POWER_KW'
            """
        )
    )
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET concept_code = 'FACILITY_CAPACITY_MWH',
                unit_hint = 'MWh',
                description = '설비용량(MWh)'
            WHERE concept_code = 'FACILITY_CAPACITY_KVA'
            """
        )
    )

    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET unit_hint = 'MWh'
            WHERE concept_code IN ('ELECTRICITY_KWH', 'CONTRACT_POWER_MWH', 'FACILITY_CAPACITY_MWH')
            """
        )
    )

    op.execute(
        text(
            """
            UPDATE anomaly_ontology_rules
            SET expression_text = REPLACE(
                REPLACE(expression_text, 'contract_power_kw', 'contract_power_mwh'),
                'facility_capacity_kva', 'facility_capacity_mwh'
            )
            WHERE expression_text IS NOT NULL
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
            SET expression_text = REPLACE(
                REPLACE(expression_text, 'contract_power_mwh', 'contract_power_kw'),
                'facility_capacity_mwh', 'facility_capacity_kva'
            )
            WHERE expression_text IS NOT NULL
            """
        )
    )

    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET concept_code = 'CONTRACT_POWER_KW',
                unit_hint = 'kW',
                description = '계약전력'
            WHERE concept_code = 'CONTRACT_POWER_MWH'
            """
        )
    )
    op.execute(
        text(
            """
            UPDATE anomaly_ontology_concepts
            SET concept_code = 'FACILITY_CAPACITY_KVA',
                unit_hint = 'kVA',
                description = '설비용량'
            WHERE concept_code = 'FACILITY_CAPACITY_MWH'
            """
        )
    )

    if "contract_power_mwh" in cols and "contract_power_kw" not in cols:
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN contract_power_mwh TO contract_power_kw"))
    if "facility_capacity_mwh" in cols and "facility_capacity_kva" not in cols:
        op.execute(text("ALTER TABLE anomaly_electricity_monthly RENAME COLUMN facility_capacity_mwh TO facility_capacity_kva"))
