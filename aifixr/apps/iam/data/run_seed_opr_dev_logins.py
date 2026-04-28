"""
원청(Opr) 개발용 로그인 시드 — seed_opr_dev_logins.sql 과 동일 계정을 Python으로 적재.

  cd kj
  python aifixr/apps/iam/data/run_seed_opr_dev_logins.py
  # 기존 opr_profiles 가 있어 건너뛸 때 — 시드 값으로 다시 맞추려면:
  python aifixr/apps/iam/data/run_seed_opr_dev_logins.py --reset-profiles

전제: users, opr_profiles, opr_company_orgs, opr_employee_id_counters 존재(Alembic l6m7n8o9p0q1).
      DATABASE_URL 은 kj/.env (postgresql+asyncpg:// 는 자동 치환).
비밀번호 해시는 **bcrypt** 패키지 직접 사용 (passlib 과 최신 bcrypt 조합에서 나는 호환 오류 회피).
로그인 검증은 앱에서 passlib 이어도 동일 $2b$ 해시로 verify 됨.

이미 login_id 가 있으면 users INSERT 는 건너뛰고, opr_profiles 가 없을 때만 프로필을 추가합니다.

사번(employee_id)는 `allocate_next_opr_employee_id_sync` 로 자동 부여한다.
  형식: OPR-{SCOPE}-{일련} (SCOPE: esg→ESG, purchase→PUR). 일련은 스코프별로 DB 카운터가 증가시켜 중복을 막는다.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

# `python aifixr/apps/iam/data/...` 실행 시 cwd 와 무관하게 패키지 루트(kj)를 path 에 넣는다.
_KJ_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))

from aifixr.apps.iam.v1.spokes.services.opr_employee_id_service import (
    allocate_next_opr_employee_id_sync,
)

# ---------------------------------------------------------------------------
# seed_opr_dev_logins.sql 과 맞춘 값 (평문 비밀번호는 모두 DEV_PLAIN_PASSWORD)
# ---------------------------------------------------------------------------
# 사번(employee_id)은 이 딕셔너리에 넣지 않습니다. opr_profiles INSERT 직전에
# allocate_next_opr_employee_id_sync(conn, department=acc["department"]) 로 채번하며
# 형식은 OPR-ESG-01, OPR-PUR-01 과 같습니다(opr_employee_id_counters).
# users 행만 있고 opr_profiles 가 이미 있으면 프로필은 건너뛰므로(기존 사번·이름 유지),
# DB에 수동으로 넣은 사번(예: 숫자만)이 있으면 시드와 화면이 다르게 보일 수 있습니다.
DEV_PLAIN_PASSWORD = "1"

OPR_DEV_ACCOUNTS: list[dict[str, Any]] = [
    {
        "login_id": "aifixr0930@gmail.com",
        "department": "purchase",
        "department_name": "구매팀",
        "position": "매니저",
        "name": "박구매",
        "email": "aifixr0930@gmail.com",
        "contact": "010-1111-2222",
    },
    {
        "login_id": "opr@gmail.com",
        "department": "esg",
        "department_name": "ESG팀",
        "position": "팀장",
        "name": "김지속",
        "email": "opr@gmail.com",
        "contact": "010-1234-5678",
    },
]

SHARED_BUSINESS_REG_NO = "124-81-50000"
SHARED_COMPANY_NAME = "원청사"


def _digits_only(s: str) -> str:
    return "".join(c for c in (s or "") if c.isdigit())


def _ensure_opr_company_org_id(cur: Any, *, company_name: str, business_reg_no: str) -> int:
    """opr_company_orgs 에 법인이 있으면 id 반환, 없으면 INSERT 후 id 반환."""
    brn_digits = _digits_only(business_reg_no)
    if brn_digits:
        cur.execute(
            """
            SELECT id FROM opr_company_orgs
            WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') = %s
            ORDER BY id LIMIT 1
            """,
            (brn_digits,),
        )
        row = cur.fetchone()
        if row is not None:
            return int(row[0])
    cn = (company_name or "").strip() or "(미지정)"
    cur.execute(
        """
        SELECT id FROM opr_company_orgs
        WHERE lower(trim(company_name)) = lower(trim(%s))
        ORDER BY id LIMIT 1
        """,
        (cn,),
    )
    row = cur.fetchone()
    if row is not None:
        return int(row[0])
    cur.execute(
        """
        INSERT INTO opr_company_orgs (company_name, business_reg_no)
        VALUES (%s, %s)
        RETURNING id
        """,
        (cn, business_reg_no if business_reg_no.strip() else None),
    )
    return int(cur.fetchone()[0])


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def _hash_password(plain: str) -> str:
    """passlib 대신 bcrypt 모듈 사용 — bcrypt 4.x 와 passlib 1.7 조합 시 버전/72바이트 오류 방지."""
    try:
        import bcrypt as bcrypt_lib
    except ImportError as e:
        raise RuntimeError("bcrypt 패키지가 필요합니다: pip install bcrypt") from e

    return bcrypt_lib.hashpw(plain.encode("utf-8"), bcrypt_lib.gensalt(rounds=12)).decode(
        "utf-8"
    )


def main(*, reset_profiles: bool = False) -> int:
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("python-dotenv 가 필요합니다: pip install python-dotenv", file=sys.stderr)
        return 1

    try:
        import psycopg
    except ImportError:
        print("psycopg 가 필요합니다: pip install psycopg[binary]", file=sys.stderr)
        return 1

    root = _kj_root()
    load_dotenv(root / ".env")

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("DATABASE_URL 이 비어 있습니다. kj/.env 를 확인하세요.", file=sys.stderr)
        return 1

    conninfo = _normalize_database_url(url)
    try:
        password_hash = _hash_password(DEV_PLAIN_PASSWORD)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1

    insert_user = """
        INSERT INTO users (login_id, password_hash, user_type, is_active)
        VALUES (%s, %s, 'opr', TRUE)
        RETURNING id
    """
    insert_profile = """
        INSERT INTO opr_profiles (
            user_id, opr_company_org_id, employee_id, department, department_name,
            position, name, email, contact
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                org_id = _ensure_opr_company_org_id(
                    cur,
                    company_name=SHARED_COMPANY_NAME,
                    business_reg_no=SHARED_BUSINESS_REG_NO,
                )
                for acc in OPR_DEV_ACCOUNTS:
                    login_id = acc["login_id"]
                    cur.execute("SELECT id FROM users WHERE login_id = %s", (login_id,))
                    row = cur.fetchone()
                    if row is None:
                        cur.execute(
                            insert_user,
                            (login_id, password_hash),
                        )
                        uid = cur.fetchone()[0]
                        print(f"[insert user] {login_id} (id={uid})")
                    else:
                        uid = row[0]
                        print(f"[skip user]  {login_id} (id={uid}, 이미 존재)")

                    if reset_profiles:
                        cur.execute(
                            "DELETE FROM opr_profiles WHERE user_id = %s",
                            (uid,),
                        )
                        if cur.rowcount:
                            print(f"  → opr_profiles 삭제 후 재적재 예정 (user_id={uid})")

                    cur.execute(
                        "SELECT 1 FROM opr_profiles WHERE user_id = %s",
                        (uid,),
                    )
                    if cur.fetchone() is None:
                        eid = allocate_next_opr_employee_id_sync(
                            conn, department=acc["department"]
                        )
                        cur.execute(
                            insert_profile,
                            (
                                uid,
                                org_id,
                                eid,
                                acc["department"],
                                acc["department_name"],
                                acc["position"],
                                acc["name"],
                                acc["email"],
                                acc["contact"],
                            ),
                        )
                        print(f"  → opr_profiles 추가 ({eid}, {acc['department_name']})")
                    else:
                        print("  → opr_profiles 이미 있음, 건너뜀")

            conn.commit()
    except Exception as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1

    print("완료.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="원청(Opr) 개발용 users + opr_profiles 시드",
    )
    parser.add_argument(
        "--reset-profiles",
        action="store_true",
        help=(
            "OPR_DEV_ACCOUNTS 에 나온 login_id 사용자의 opr_profiles 를 지운 뒤 "
            "시드 값으로 다시 INSERT (사번은 카운터에서 재채번)"
        ),
    )
    args = parser.parse_args()
    raise SystemExit(main(reset_profiles=args.reset_profiles))
