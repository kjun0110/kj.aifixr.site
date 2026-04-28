"""
원청 사업장(opr_workplaces) 개발용 시드 — 카탈로그 제품 prodA(opr_products.code=prodA)에 연결된 사업장 5건.

  cd kj
  python aifixr/apps/data_mgmt/data/run_seed_opr_workplaces_product_a_dev.py

연결 규칙(중요):
  - **모든 사업장 행의 `opr_company_org_id`는 원청 법인 마스터(opr_company_orgs) 한 건뿐**이다.
  - 마스터는 아래 **본법인 사업자번호**로만 조회한다. 각 사업장의 `business_reg_no`(124-85-xxxxx 등)는
    종사업장·지점 등록번호를 **표시·식별용**으로만 저장하며, **법인 FK를 바꾸지 않는다**.
  - 즉 사업장 번호가 본점과 달라도 전부 같은 원청사 소속으로 연결된다.

전제:
  - opr_company_orgs 에 본법인 행 존재 — run_seed_opr_company_org_dev.py 권장(124-81-50000)
  - opr_workplaces.product_id·business_reg_no 반영(Alembic)

동작:
  - 제품 code prodA 없으면 name/code prodA 로 INSERT(공급망 시드와 동일 식별자)
  - (법인 id, 제품 id, 종사업장번호) 로 기존 행이 있으면 UPDATE(원청 FK 포함 재확정), 없으면 INSERT
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

PRODUCT_CODE = "prodA"
PRODUCT_NAME = "prodA"

# 원청 법인 마스터(opr_company_orgs) 조회에만 사용. 사업장별 business_reg_no와 매칭하지 않는다.
PARENT_ORG_BUSINESS_REG_NO = "124-81-50000"

# business_reg_no: 종사업장 표시용. opr_company_org_id 결정에는 사용하지 않음(전부 PARENT_ORG 한 법인).
WORKPLACES: list[dict[str, Any]] = [
    {
        "workplace_no": "0004",
        "workplace_name": "원청사 구미공장",
        "business_reg_no": "124-85-44444",
        "country": "대한민국",
        "address": "경상북도 구미시 1공단로 244",
        "rep_name": "강소재",
        "rep_email": "gumi.factory@samsung.com",
        "rep_contact": "054-460-1114",
    },
    {
        "workplace_no": "0003",
        "workplace_name": "원청사 청주공장",
        "business_reg_no": "124-85-33333",
        "country": "대한민국",
        "address": "충청북도 청주시 흥덕구 산단로 150",
        "rep_name": "최믹싱",
        "rep_email": "cheongju.factory@samsung.com",
        "rep_contact": "043-261-7114",
    },
    {
        "workplace_no": "0001",
        "workplace_name": "원청사 울산공장",
        "business_reg_no": "124-85-11111",
        "country": "대한민국",
        "address": "울산광역시 울주군 삼남면 반구대로 163",
        "rep_name": "임극판",
        "rep_email": "ulsan.factory@samsung.com",
        "rep_contact": "052-209-7000",
    },
    {
        "workplace_no": "0002",
        "workplace_name": "원청사 천안공장",
        "business_reg_no": "124-85-22222",
        "country": "대한민국",
        "address": "충청남도 천안시 서북구 번영로 467",
        "rep_name": "박조립",
        "rep_email": "cheonan.factory@samsung.com",
        "rep_contact": "041-560-3114",
    },
    {
        "workplace_no": "0005",
        "workplace_name": "원청사 수원본사",
        "business_reg_no": "124-81-50000",
        "country": "대한민국",
        "address": "경기도 용인시 기흥구 공세로 150-20",
        "rep_name": "정검사",
        "rep_email": "suwon.center@samsung.com",
        "rep_contact": "031-210-7114",
    },
]


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def _resolve_parent_org_id(cur: Any) -> int:
    """원청 법인 마스터 id. 사업장 행의 business_reg_no와 무관하게 본법인만 조회."""
    cur.execute(
        """
        SELECT id FROM opr_company_orgs
        WHERE regexp_replace(coalesce(business_reg_no, ''), '[^0-9]', '', 'g')
              = regexp_replace(%s, '[^0-9]', '', 'g')
        ORDER BY id
        LIMIT 1
        """,
        (PARENT_ORG_BUSINESS_REG_NO,),
    )
    row = cur.fetchone()
    if row is None:
        raise RuntimeError(
            "opr_company_orgs 에 원청 법인(본법인) 마스터를 찾을 수 없습니다. "
            "먼저 run_seed_opr_company_org_dev.py 로 법인을 넣으세요. "
            f"(조회 BRN: {PARENT_ORG_BUSINESS_REG_NO} — 사업장별 번호와 무관)"
        )
    return int(row[0])


def _ensure_product_id(cur: Any) -> int:
    cur.execute(
        "SELECT id FROM opr_products WHERE code = %s ORDER BY id LIMIT 1",
        (PRODUCT_CODE,),
    )
    row = cur.fetchone()
    if row is not None:
        return int(row[0])
    cur.execute(
        """
        INSERT INTO opr_products (name, code) VALUES (%s, %s) RETURNING id
        """,
        (PRODUCT_NAME, PRODUCT_CODE),
    )
    return int(cur.fetchone()[0])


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

    select_wp = """
        SELECT id FROM opr_workplaces
        WHERE opr_company_org_id = %s AND product_id = %s AND workplace_no = %s
        LIMIT 1
    """
    insert_wp = """
        INSERT INTO opr_workplaces (
            opr_company_org_id, product_id, business_reg_no, workplace_no, workplace_name,
            country, address, rep_name, rep_email, rep_contact
        ) VALUES (
            %(opr_company_org_id)s, %(product_id)s, %(business_reg_no)s, %(workplace_no)s, %(workplace_name)s,
            %(country)s, %(address)s, %(rep_name)s, %(rep_email)s, %(rep_contact)s
        )
    """
    update_wp = """
        UPDATE opr_workplaces SET
            opr_company_org_id = %(opr_company_org_id)s,
            business_reg_no = %(business_reg_no)s,
            workplace_name = %(workplace_name)s,
            country = %(country)s,
            address = %(address)s,
            rep_name = %(rep_name)s,
            rep_email = %(rep_email)s,
            rep_contact = %(rep_contact)s
        WHERE id = %(id)s
    """

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                org_id = _resolve_parent_org_id(cur)
                product_id = _ensure_product_id(cur)
                for wp in WORKPLACES:
                    cur.execute(select_wp, (org_id, product_id, wp["workplace_no"]))
                    existing = cur.fetchone()
                    params = {
                        "opr_company_org_id": org_id,
                        "product_id": product_id,
                        **wp,
                    }
                    if existing is None:
                        cur.execute(insert_wp, params)
                        print(f"[insert] {wp['workplace_name']} ({wp['workplace_no']})")
                    else:
                        wid = int(existing[0])
                        cur.execute(
                            update_wp,
                            {**params, "id": wid},
                        )
                        print(f"[update] {wp['workplace_name']} ({wp['workplace_no']}) id={wid}")
            conn.commit()
    except Exception as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1

    print("완료.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
