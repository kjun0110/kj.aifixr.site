"""remove_sup_profiles_user_id_unique_allow_multi_project

Revision ID: 7482d36be0aa
Revises: g2b3c4d5e6f7
Create Date: 2026-04-11 12:12:39.490047

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7482d36be0aa'
down_revision: Union[str, Sequence[str], None] = 'g2b3c4d5e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    sup_profiles.user_id UNIQUE 제약 제거 → 한 사용자가 여러 프로젝트 참여 가능 (1:N).
    """
    # UNIQUE INDEX 삭제
    op.drop_index('ix_sup_profiles_user_id', table_name='sup_profiles')
    
    # 일반 INDEX 재생성 (UNIQUE 없이)
    op.create_index('ix_sup_profiles_user_id', 'sup_profiles', ['user_id'], unique=False)
    
    # 테이블 코멘트 업데이트
    op.execute("""
        COMMENT ON TABLE sup_profiles IS '협력사 사용자 확장 프로필 (user:project = 1:N)'
    """)
    
    op.execute("""
        COMMENT ON COLUMN sup_profiles.user_id IS 'users.id (user_type=sup) — 한 사용자가 여러 프로젝트 참여 가능'
    """)


def downgrade() -> None:
    """
    UNIQUE 제약 복원 (롤백 시 중복 데이터가 있으면 실패할 수 있음).
    """
    op.drop_index('ix_sup_profiles_user_id', table_name='sup_profiles')
    op.create_index('ix_sup_profiles_user_id', 'sup_profiles', ['user_id'], unique=True)
    
    op.execute("""
        COMMENT ON TABLE sup_profiles IS '협력사 사용자 확장 프로필'
    """)
    
    op.execute("""
        COMMENT ON COLUMN sup_profiles.user_id IS 'users.id (user_type=sup)'
    """)
