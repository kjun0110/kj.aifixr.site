"""Create anomaly v1 tables with ontology FK links.

Revision ID: c3d4e5f6a7b8
Revises: b1c2d3e4f5a6
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b1c2d3e4f5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_ontology_concepts (
            id BIGSERIAL PRIMARY KEY,
            concept_code VARCHAR(64) NOT NULL UNIQUE,
            concept_name_ko VARCHAR(128) NOT NULL,
            description TEXT NULL,
            unit_hint VARCHAR(32) NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_ontology_rules (
            id BIGSERIAL PRIMARY KEY,
            rule_code VARCHAR(32) NOT NULL UNIQUE,
            rule_name VARCHAR(255) NOT NULL,
            rule_group VARCHAR(16) NOT NULL DEFAULT 'physical',
            concept_id BIGINT NULL REFERENCES anomaly_ontology_concepts(id) ON DELETE SET NULL,
            operator VARCHAR(32) NULL,
            threshold_value NUMERIC(18, 6) NULL,
            expression_text TEXT NULL,
            weight NUMERIC(5, 4) NOT NULL DEFAULT 0.0,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_electricity_monthly (
            id BIGSERIAL PRIMARY KEY,
            reporting_year INTEGER NOT NULL,
            reporting_month INTEGER NOT NULL,
            workplace_name VARCHAR(255) NOT NULL,
            workplace_name_norm VARCHAR(255) NOT NULL,
            electricity_kwh NUMERIC(18, 4) NOT NULL,
            waste_ton NUMERIC(18, 4) NULL,
            production_qty NUMERIC(18, 4) NULL,
            temperature_c NUMERIC(18, 4) NULL,
            contract_power_kw NUMERIC(18, 4) NULL,
            facility_capacity_kva NUMERIC(18, 4) NULL,
            rule_score NUMERIC(5, 4) NOT NULL DEFAULT 0,
            ai_score NUMERIC(5, 4) NOT NULL DEFAULT 0,
            final_score NUMERIC(5, 4) NOT NULL DEFAULT 0,
            final_status VARCHAR(16) NOT NULL DEFAULT 'normal',
            anomaly_reason TEXT NULL,
            ai_model VARCHAR(64) NULL,
            scoring_version VARCHAR(32) NOT NULL DEFAULT 'v1',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_anomaly_elec_month_1_12 CHECK (reporting_month BETWEEN 1 AND 12),
            CONSTRAINT ck_anomaly_rule_score_0_1 CHECK (rule_score >= 0 AND rule_score <= 1),
            CONSTRAINT ck_anomaly_ai_score_0_1 CHECK (ai_score >= 0 AND ai_score <= 1),
            CONSTRAINT ck_anomaly_final_score_0_1 CHECK (final_score >= 0 AND final_score <= 1),
            CONSTRAINT uq_anomaly_elec_workplace_period UNIQUE (workplace_name_norm, reporting_year, reporting_month)
        );
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_rule_evaluation (
            id BIGSERIAL PRIMARY KEY,
            anomaly_id BIGINT NOT NULL REFERENCES anomaly_electricity_monthly(id) ON DELETE CASCADE,
            rule_code VARCHAR(32) NOT NULL REFERENCES anomaly_ontology_rules(rule_code) ON DELETE RESTRICT,
            rule_group VARCHAR(16) NOT NULL DEFAULT 'physical',
            is_hit BOOLEAN NOT NULL DEFAULT FALSE,
            score_contribution NUMERIC(5, 4) NULL,
            observed_value NUMERIC(18, 6) NULL,
            threshold_value NUMERIC(18, 6) NULL,
            evidence_json JSONB NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_reason_embedding (
            id BIGSERIAL PRIMARY KEY,
            anomaly_id BIGINT NOT NULL UNIQUE REFERENCES anomaly_electricity_monthly(id) ON DELETE CASCADE,
            embedding_model VARCHAR(64) NOT NULL DEFAULT 'text-embedding-004',
            embedding_vector JSONB NULL,
            source_text TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS anomaly_policy_state (
            id BIGSERIAL PRIMARY KEY,
            anomaly_id BIGINT NOT NULL UNIQUE REFERENCES anomaly_electricity_monthly(id) ON DELETE CASCADE,
            state VARCHAR(16) NOT NULL DEFAULT 'queued',
            retry_count INTEGER NOT NULL DEFAULT 0,
            last_error TEXT NULL,
            started_at TIMESTAMPTZ NULL,
            ended_at TIMESTAMPTZ NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_concept_code ON anomaly_ontology_concepts(concept_code);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_rule_code ON anomaly_ontology_rules(rule_code);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_rule_group ON anomaly_ontology_rules(rule_group);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_elec_period ON anomaly_electricity_monthly(reporting_year, reporting_month);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_elec_status ON anomaly_electricity_monthly(final_status);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_elec_workplace_norm ON anomaly_electricity_monthly(workplace_name_norm);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_rule_eval_anomaly_id ON anomaly_rule_evaluation(anomaly_id);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_rule_eval_rule_code ON anomaly_rule_evaluation(rule_code);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_anomaly_policy_state_state ON anomaly_policy_state(state);")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS anomaly_policy_state;")
    op.execute("DROP TABLE IF EXISTS anomaly_reason_embedding;")
    op.execute("DROP TABLE IF EXISTS anomaly_rule_evaluation;")
    op.execute("DROP TABLE IF EXISTS anomaly_electricity_monthly;")
    op.execute("DROP TABLE IF EXISTS anomaly_ontology_rules;")
    op.execute("DROP TABLE IF EXISTS anomaly_ontology_concepts;")

