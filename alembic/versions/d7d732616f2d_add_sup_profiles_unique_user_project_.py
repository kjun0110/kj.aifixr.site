"""add_sup_profiles_unique_user_project_supplier

Revision ID: d7d732616f2d
Revises: 7482d36be0aa
Create Date: 2026-04-11 13:14:43.629437

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd7d732616f2d'
down_revision: Union[str, Sequence[str], None] = '7482d36be0aa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    sup_profiles에 (user_id, project_id, supplier_id) UNIQUE 제약 추가.
    한 사용자가 같은 프로젝트에 여러 협력사(supplier)로 참여 가능.
    """
    op.create_unique_constraint(
        'uq_sup_profiles_user_project_supplier',
        'sup_profiles',
        ['user_id', 'project_id', 'supplier_id']
    )


def downgrade() -> None:
    """UNIQUE 제약 제거."""
    op.drop_constraint('uq_sup_profiles_user_project_supplier', 'sup_profiles', type_='unique')
