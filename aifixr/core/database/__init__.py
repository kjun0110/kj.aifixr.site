"""
데이터베이스 연결 및 세션 관리
Base, Mixin은 즉시 로드. engine/get_db 등은 지연 로드 (Alembic·테스트에서 asyncpg 없이 import 가능).
"""
from typing import Any

from .base import Base
from .mixin import (
    TimestampMixin,
    SoftDeleteMixin,
    StatusMixin,
)

__all__ = [
    "Base",
    "TimestampMixin",
    "SoftDeleteMixin",
    "StatusMixin",
    "engine",
    "AsyncSessionLocal",
    "get_db",
    "init_database",
    "check_migration_status",
    "close_database",
    "create_database_engine",
]

_SESSION_EXPORTS = frozenset(
    {
        "engine",
        "AsyncSessionLocal",
        "get_db",
        "init_database",
        "check_migration_status",
        "close_database",
        "create_database_engine",
    }
)


def __getattr__(name: str) -> Any:
    if name in _SESSION_EXPORTS:
        from . import session as _session

        return getattr(_session, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
