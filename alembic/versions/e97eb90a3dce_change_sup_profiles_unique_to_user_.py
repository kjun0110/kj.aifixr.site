"""change_sup_profiles_unique_to_user_signup_request

Revision ID: e97eb90a3dce
Revises: d7d732616f2d
Create Date: 2026-04-11 13:19:26.846466

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e97eb90a3dce'
down_revision: Union[str, Sequence[str], None] = 'd7d732616f2d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    sup_profiles UNIQUE 제약 변경:
    - 제거: (user_id, project_id, supplier_id)
    - 추가: (user_id, sup_signup_request_id) — 초대/신청마다 별도 프로필·프로젝트 박스
    
    같은 프로젝트·협력사라도 제품별 납품은 별도 박스로 표시.
    """
    op.drop_constraint('uq_sup_profiles_user_project_supplier', 'sup_profiles', type_='unique')
    
    # sup_signup_request_id가 NULL인 레거시 행이 있을 수 있어 NULLS NOT DISTINCT 사용
    op.create_unique_constraint(
        'uq_sup_profiles_user_signup_request',
        'sup_profiles',
        ['user_id', 'sup_signup_request_id']
    )


def downgrade() -> None:
    """이전 제약으로 복원."""
    op.drop_constraint('uq_sup_profiles_user_signup_request', 'sup_profiles', type_='unique')
    op.create_unique_constraint(
        'uq_sup_profiles_user_project_supplier',
        'sup_profiles',
        ['user_id', 'project_id', 'supplier_id']
    )
