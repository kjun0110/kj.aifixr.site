"""Baseline schema: Base.metadata.create_all (ORM 전체)

다단계 마이그레이션을 제거하고 현재 SQLAlchemy Base 메타데이터 한 번에 반영.
Neon 등에서는 `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` 후 `alembic upgrade head`.

Revision ID: f9e8d7c6b5a4
Revises:
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "f9e8d7c6b5a4"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from aifixr.core.database.alembic_models import import_all_models
    from aifixr.core.database.base import Base

    import_all_models()
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    from aifixr.core.database.alembic_models import import_all_models
    from aifixr.core.database.base import Base

    import_all_models()
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
