"""
원청(OPR) 담당자 정보.

- 원천시스템 **법인 단위 마스터**: `project_id`·`opr_profile_id` 가 모두 NULL.
- **프로젝트·세부제품별 입력 담당**: ESG 등 데이터를 넣는 **로그인 계정(`opr_profiles`)** 을 화면에 보여 주고
  저장 시 같은 테이블에 연결한다. 스코프당 여러 담당자(프로필) 저장 가능하며, 중복은 `(project_id, product_variant_id, opr_profile_id)` 기준으로 막는다.
"""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aifixr.core.database import Base, TimestampMixin


class OprContact(Base, TimestampMixin):
    """원청 담당자 (원천 마스터 + 프로젝트·세부제품별 입력 담당 프로필)."""

    __tablename__ = "opr_contacts"
    __table_args__ = {"comment": "원청 담당자 (원천 인터페이스 마스터 및 프로젝트별 입력 담당)"}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    opr_company_org_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("opr_company_orgs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="원청 기업/조직 ID (opr_company_orgs); 지정 행에서도 스코프·권한용으로 채움",
    )
    project_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="프로젝트 ID; NULL 이면 법인 마스터 행",
    )
    product_variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_product_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="세부제품 ID; NULL 이면 프로젝트 전체(제품 미특정) 지정",
    )
    opr_profile_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("opr_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="입력 담당 IAM 원청 프로필; 마스터 행에서는 NULL",
    )
    employee_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="사번")
    department_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="부서명")
    position: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="직급")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="이름")
    email: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="이메일")
    contact: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="연락처")
