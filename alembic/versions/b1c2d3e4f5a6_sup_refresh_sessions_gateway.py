"""SUP 리프레시 세션 테이블 (Java Gateway / Neon 공용 DB)

sup_refresh_sessions 는 SQLAlchemy 모델에 없고 gateway 가 직접 사용합니다.
opr_refresh_sessions 와 동일 구조이며 users(id) 를 FK 로 참조합니다.

Revision ID: b1c2d3e4f5a6
Revises: a0b1c2d3e4f5
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, Sequence[str], None] = "a0b1c2d3e4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS sup_refresh_sessions (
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
        CREATE INDEX IF NOT EXISTS idx_sup_refresh_sessions_user_active
            ON sup_refresh_sessions (user_id)
            WHERE revoked_at IS NULL;
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS sup_refresh_sessions;")
