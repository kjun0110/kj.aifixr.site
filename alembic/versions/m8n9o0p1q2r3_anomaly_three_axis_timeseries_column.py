"""anomaly: 시계열 점수 컬럼 + 3축 규칙 코드 시드, 구 PHY 데모 룰 비활성화.

Revision ID: m8n9o0p1q2r3
Revises: e97eb90a3dce
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "m8n9o0p1q2r3"
down_revision: Union[str, Sequence[str], None] = "e97eb90a3dce"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE anomaly_electricity_monthly
        ADD COLUMN IF NOT EXISTS timeseries_score NUMERIC(5, 4) NOT NULL DEFAULT 0;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = 'ck_anomaly_timeseries_score_0_1'
          ) THEN
            ALTER TABLE anomaly_electricity_monthly
            ADD CONSTRAINT ck_anomaly_timeseries_score_0_1
            CHECK (timeseries_score >= 0 AND timeseries_score <= 1);
          END IF;
        END $$;
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN anomaly_electricity_monthly.rule_score IS '물리 축 s1 (0 또는 1)';
        COMMENT ON COLUMN anomaly_electricity_monthly.timeseries_score IS '시계열 축 s2 전력만 (0 또는 1)';
        COMMENT ON COLUMN anomaly_electricity_monthly.ai_score IS '관계 축 s3 (0 또는 1)';
        COMMENT ON COLUMN anomaly_electricity_monthly.final_score IS '0.2*s1 + 0.1*s2 + 0.7*s3';
        """
    )
    op.execute(
        """
        UPDATE anomaly_ontology_rules SET is_active = FALSE
        WHERE rule_code IN ('PHY_001','PHY_002','PHY_003','PHY_004');
        """
    )
    op.execute(
        """
        INSERT INTO anomaly_ontology_rules (
            rule_code, rule_name, rule_group, concept_id, operator, threshold_value, expression_text, weight, is_active
        ) VALUES
          ('PHY_CONTRACT', '전력이 계약전력 초과', 'physical', NULL, NULL, NULL, NULL, 0, TRUE),
          ('PHY_FACILITY', '전력이 설비용량 초과', 'physical', NULL, NULL, NULL, NULL, 0, TRUE),
          ('PHY_LOW30', '전력이 계약전력의 30% 미만', 'physical', NULL, NULL, NULL, NULL, 0, TRUE),
          ('TS_MOM', '전력 전월대비 3시그마', 'timeseries', NULL, NULL, NULL, NULL, 0, TRUE),
          ('TS_YOY', '전력 전년동월대비 3시그마', 'timeseries', NULL, NULL, NULL, NULL, 0, TRUE),
          ('TS_3M', '전력 직전3개월 대비 3시그마', 'timeseries', NULL, NULL, NULL, NULL, 0, TRUE),
          ('REL_RATIO', '전력/생산 비율 3시그마', 'relation', NULL, NULL, NULL, NULL, 0, TRUE)
        ON CONFLICT (rule_code) DO UPDATE SET
          rule_name = EXCLUDED.rule_name,
          rule_group = EXCLUDED.rule_group,
          is_active = TRUE;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM anomaly_rule_evaluation WHERE rule_code IN (
          'PHY_CONTRACT','PHY_FACILITY','PHY_LOW30','TS_MOM','TS_YOY','TS_3M','REL_RATIO'
        );
        """
    )
    op.execute(
        """
        DELETE FROM anomaly_ontology_rules WHERE rule_code IN (
          'PHY_CONTRACT','PHY_FACILITY','PHY_LOW30','TS_MOM','TS_YOY','TS_3M','REL_RATIO'
        );
        """
    )
    op.execute(
        """
        UPDATE anomaly_ontology_rules SET is_active = TRUE
        WHERE rule_code IN ('PHY_001','PHY_002','PHY_003','PHY_004');
        """
    )
    op.execute("ALTER TABLE anomaly_electricity_monthly DROP CONSTRAINT IF EXISTS ck_anomaly_timeseries_score_0_1;")
    op.execute("ALTER TABLE anomaly_electricity_monthly DROP COLUMN IF EXISTS timeseries_score;")
