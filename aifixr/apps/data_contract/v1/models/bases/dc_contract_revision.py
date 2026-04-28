"""
데이터컨트랙트 개정 1건 = 배포 가능한 버전.
초대 시 첨부·가입 동의 시 어떤 revision에 동의했는지 FK로 참조.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.apps.data_contract.v1.models.enums import DcRevisionStatus
from aifixr.core.database import Base, TimestampMixin


class DcContractRevision(Base, TimestampMixin):
    """계약서 PDF(또는 문서) 버전."""

    __tablename__ = "dc_contract_revisions"
    __table_args__ = {"comment": "데이터컨트랙트 개정·버전"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    version_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        comment="표시용 버전 (예: DC-2026-03, semver)",
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="약정 명칭",
    )
    document_storage_key: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="전문 PDF 등 객체 스토리지 키",
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="요약·변경점")

    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="이 개정의 시행 시작 시각",
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="초대 시 자동 첨부용 최신 플래그(앱에서 하나만 true 유지 권장)",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DcRevisionStatus.ACTIVE.value,
        index=True,
        comment="DcRevisionStatus: draft|review|approved|active|retired",
    )
    effective_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="시행 종료(표시용)",
    )
    retired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="퇴역 처리 시각",
    )
    approver_label: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="승인·담당 표시용(시드·법무)",
    )
    document_content: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True,
        comment="PDF 파일 바이너리 데이터 (BYTEA)",
    )
