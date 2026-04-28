"""스케줄 리마인드 멱등 키."""
from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class NtReminderRun(Base, TimestampMixin):
    __tablename__ = "nt_reminder_runs"
    __table_args__ = {"comment": "리마인드 중복 실행 방지"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dedupe_key: Mapped[str] = mapped_column(String(256), nullable=False, unique=True)
