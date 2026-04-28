"""
원청 법인 마스터(opr_company_orgs) 개발용 시드 — seed_opr_company_org_dev.sql 과 동일 데이터를 Python으로 적재.

  cd kj
  python aifixr/apps/data_mgmt/data/run_seed_opr_company_org_dev.py

전제: Alembic 베이스라인으로 스키마 적용 후 실행 (`cd kj && alembic upgrade head`).
      DATABASE_URL 은 kj/.env (postgresql+asyncpg:// 는 자동 치환).

동작:
  - 사업자등록번호 **숫자만 정규화**해 동일 법인이 있으면 UPDATE 로 필드를 시드 값과 맞춤(개발 DB 갱신용).
  - 없으면 INSERT.

이후 IAM 개발 로그인 시드는 동일 사업자번호(124-81-50000)를 쓰므로, 본 스크립트를 먼저 실행해 두면 opr_profiles FK가 자연스럽게 맞는다.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def _require_public_table(cur: Any, table: str) -> None:
    cur.execute(
        """
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = current_schema()
          AND table_name = %s
        """,
        (table,),
    )
    if cur.fetchone() is None:
        raise RuntimeError(
            f'테이블 "{table}" 이(가) 없습니다. 먼저 스키마를 만드세요:\n'
            "  cd kj\n"
            "  alembic upgrade head\n"
            "(Neon 등 초기화: DROP SCHEMA public CASCADE; CREATE SCHEMA public; 후 위 명령)"
        )


# seed_opr_company_org_dev.sql 과 동일
ORG_ROW: dict[str, Any] = {
    "company_name": "원청사",
    "business_reg_no": "124-81-50000",
    "country": "대한민국",
    "address": "경기도 용인시 기흥구 공세로 150-20",
    "duns_number": "68-742-0000",
    "tax_id": "KR1248150000",
    "website_url": "https://www.samsungsdi.co.kr",
    "rep_name": "김원청",
    "rep_email": "sdi.contact@samsung.com",
    "rep_contact": "031-210-7114",
}


def main() -> int:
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

    select_id = """
        SELECT id FROM opr_company_orgs
        WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g')
              = regexp_replace(%s, '[^0-9]', '', 'g')
          AND regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g') <> ''
        ORDER BY id
        LIMIT 1
    """
    insert_sql = """
        INSERT INTO opr_company_orgs (
            company_name, business_reg_no, country, address,
            duns_number, tax_id, website_url, rep_name, rep_email, rep_contact
        )
        VALUES (
            %(company_name)s, %(business_reg_no)s, %(country)s, %(address)s,
            %(duns_number)s, %(tax_id)s, %(website_url)s, %(rep_name)s, %(rep_email)s, %(rep_contact)s
        )
        RETURNING id
    """
    update_sql = """
        UPDATE opr_company_orgs SET
            company_name = %(company_name)s,
            business_reg_no = %(business_reg_no)s,
            country = %(country)s,
            address = %(address)s,
            duns_number = %(duns_number)s,
            tax_id = %(tax_id)s,
            website_url = %(website_url)s,
            rep_name = %(rep_name)s,
            rep_email = %(rep_email)s,
            rep_contact = %(rep_contact)s
        WHERE id = %(id)s
    """

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                cur.execute(select_id, (ORG_ROW["business_reg_no"],))
                row = cur.fetchone()
                if row is None:
                    cur.execute(insert_sql, ORG_ROW)
                    new_id = cur.fetchone()[0]
                    print(f"[insert] opr_company_orgs id={new_id} ({ORG_ROW['company_name']})")
                else:
                    oid = int(row[0])
                    params = {**ORG_ROW, "id": oid}
                    cur.execute(update_sql, params)
                    print(f"[update] opr_company_orgs id={oid} ({ORG_ROW['company_name']})")
            conn.commit()
    except Exception as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1

    print("완료.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
