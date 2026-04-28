"""users 테이블 조회 (login_id 중복 검사 등)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.bases import IamUser
from aifixr.apps.iam.v1.models.enums import IamUserType


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, user_id: int) -> IamUser | None:
        """user_id로 사용자 조회."""
        return await self._db.get(IamUser, user_id)

    async def exists_login_id(self, login_id: str) -> bool:
        """이미 사용 중인 login_id인지."""
        q = select(IamUser.id).where(IamUser.login_id == login_id).limit(1)
        result = await self._db.execute(q)
        return result.scalar() is not None

    async def get_by_login_id(self, login_id: str) -> IamUser | None:
        """login_id 정규화(소문자·trim) 기준 조회."""
        key = login_id.strip().lower()
        q = select(IamUser).where(IamUser.login_id == key).limit(1)
        result = await self._db.execute(q)
        return result.scalar_one_or_none()

    async def create_supplier_user(
        self,
        *,
        login_id: str,
        password_hash: str | None,
        is_active: bool = True,
    ) -> IamUser:
        row = IamUser(
            login_id=login_id.strip().lower(),
            password_hash=password_hash,
            user_type=IamUserType.SUP.value,
            is_active=is_active,
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row
