"""
원청(opr) 사번 `employee_id` 자동 채번.

형식: OPR-{SCOPE}-{일련} — SCOPE는 DB `opr_profiles.department` 와 매핑(esg→ESG, purchase→PUR).
일련은 스코프별로 1부터 증가하며, `opr_employee_id_counters` 에서 UPDATE 한 번으로 원자적 부여.

동시에 여러 요청이 와도 같은 번호가 나오지 않도록 DB 카운터에 의존한다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.iam.v1.models.enums.iam_opr_department import IamOprDepartment

_DEPT_TO_SCOPE: dict[str, str] = {
    IamOprDepartment.ESG.value: "ESG",
    IamOprDepartment.PURCHASE.value: "PUR",
}


def department_to_scope(department: str) -> str:
    d = (department or "").strip().lower()
    if d not in _DEPT_TO_SCOPE:
        raise ValueError(
            f"지원하지 않는 원청 부서 코드: {department!r}. "
            f"허용: {', '.join(sorted(_DEPT_TO_SCOPE))}"
        )
    return _DEPT_TO_SCOPE[d]


def _format_serial(n: int) -> str:
    if n < 100:
        return f"{n:02d}"
    return str(n)


def allocate_next_opr_employee_id_sync(conn: Any, *, department: str) -> str:
    """
    psycopg 등 동기 연결. 트랜잭션 안에서 호출하고, 호출 측에서 commit.
    """
    scope = department_to_scope(department)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO opr_employee_id_counters (scope_key, last_serial)
            VALUES (%s, 0)
            ON CONFLICT (scope_key) DO NOTHING
            """,
            (scope,),
        )
        cur.execute(
            """
            UPDATE opr_employee_id_counters
            SET last_serial = last_serial + 1, updated_at = now()
            WHERE scope_key = %s
            RETURNING last_serial
            """,
            (scope,),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError(f"opr_employee_id_counters 에 scope_key={scope!r} 행이 없습니다.")
        n = int(row[0])
    return f"OPR-{scope}-{_format_serial(n)}"


async def allocate_next_opr_employee_id(session: AsyncSession, *, department: str) -> str:
    """비동기 SQLAlchemy 세션. 호출 측에서 commit."""
    scope = department_to_scope(department)
    await session.execute(
        text(
            """
            INSERT INTO opr_employee_id_counters (scope_key, last_serial)
            VALUES (:sk, 0)
            ON CONFLICT (scope_key) DO NOTHING
            """
        ),
        {"sk": scope},
    )
    r = await session.execute(
        text(
            """
            UPDATE opr_employee_id_counters
            SET last_serial = last_serial + 1, updated_at = now()
            WHERE scope_key = :sk
            RETURNING last_serial
            """
        ),
        {"sk": scope},
    )
    n = r.scalar_one()
    return f"OPR-{scope}-{_format_serial(n)}"
