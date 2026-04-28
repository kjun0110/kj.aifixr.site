"""OPR 리프레시 세션 테이블 (Java Gateway / Neon 공용 DB)

opr_refresh_sessions 는 SQLAlchemy 모델에 없고 gateway 가 직접 사용합니다.
베이스라인 create_all 로는 생성되지 않으므로 별도 마이그레이션으로 추가합니다.

Revision ID: a0b1c2d3e4f5
Revises: f9e8d7c6b5a4
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "a0b1c2d3e4f5"
down_revision: Union[str, Sequence[str], None] = "f9e8d7c6b5a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS opr_refresh_sessions (
            id BIGSERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            jti VARCHAR(64) NOT NULL UNIQUE,
            expires_at TIMESTAMPTZ NOT NULL,
            revoked_at TIMESTAMPTZ,
            replaced_by_jti VARCHAR(64),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_opr_refresh_sessions_user_active
            ON opr_refresh_sessions (user_id)
            WHERE revoked_at IS NULL;
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS opr_refresh_sessions;")
