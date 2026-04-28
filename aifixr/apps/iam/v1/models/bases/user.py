"""
로그인 주체 (users). 원청(opr)·협력사(sup) 구분.
협력사 계정: 회원가입 폼 제출 시 생성. 프로젝트·제품 스코프(sup_profiles 등)는 진입 승인 시 연결.
"""
from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aifixr.core.database import Base, TimestampMixin


class IamUser(Base, TimestampMixin):
    """IAM 사용자 (로그인 ID·해시 비밀번호)."""

    __tablename__ = "users"
    __table_args__ = {"comment": "로그인 사용자 공통 (원청·협력사, 접두사 없음)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    login_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
        comment="로그인용 아이디(사람 이름 name과 구분)",
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="비밀번호 해시",
    )
    user_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        index=True,
        comment="IamUserType: opr | sup",
    )
    is_active: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="협력사: 승인 전 false. 원청: 프로비저닝 시 true 등",
    )

    opr_profile: Mapped["IamOprProfile | None"] = relationship(
        "IamOprProfile",
        back_populates="user",
        uselist=False,
    )
    supplier_profiles: Mapped[list["IamSupplierProfile"]] = relationship(
        "IamSupplierProfile",
        back_populates="user",
        uselist=True,
    )
