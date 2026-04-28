"""
원청 설비(opr_equipments) 개발용 시드 — prodA 사업장 5곳에 연결된 설비 5건.

  cd kj
  python aifixr/apps/data_mgmt/data/run_seed_opr_equipments_product_a_dev.py

전제:
  - Alembic 베이스라인으로 opr_equipments 스키마 존재 (opr_workplace_id·equipment_* 만, 보고 연월 컬럼 없음)
  - run_seed_opr_workplaces_product_a_dev.py (또는 seed_opr_workplaces_product_a_dev.sql) 로 사업장·제품(prodA) 존재

SQL로 동일 데이터: seed_opr_equipments_product_a_dev.sql

동작:
  - (opr_workplace_id, equipment_no) 일치 행이 있으면 유형·공정명·설비명 동기화
  - 없으면 INSERT
  - 사업장은 workplace_name(btrim 일치) + product_id + 원청 법인(124-81-50000)으로 opr_workplaces.id 조회
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

PRODUCT_CODE = "prodA"
PARENT_ORG_BUSINESS_REG_NO = "124-81-50000"

EQUIPMENTS: list[dict[str, Any]] = [
    {
        "workplace_name": "원청사 구미공장",
        "equipment_type": "원료 처리 설비",
        "process_name": "소성가공",
        "equipment_name": "파우더 피딩 시스템",
        "equipment_no": "OPR-GM-PP-001",
    },
    {
        "workplace_name": "원청사 청주공장",
        "equipment_type": "슬러리 제조 설비",
        "process_name": "믹싱(Mixing)",
        "equipment_name": "고점도 행성식 믹서 02호기",
        "equipment_no": "OPR-CJ-MX-002",
    },
    {
        "workplace_name": "원청사 울산공장",
        "equipment_type": "전극 도포 설비",
        "process_name": "극판(Electrode)",
        "equipment_name": "고속 롤투롤 코팅기 01호기",
        "equipment_no": "OPR-UL-EL-001",
    },
    {
        "workplace_name": "원청사 천안공장",
        "equipment_type": "셀 조립 설비",
        "process_name": "조립(Assembly)",
        "equipment_name": "원통형 자동 와인딩 머신 05호기",
        "equipment_no": "OPR-CH-AS-005",
    },
    {
        "workplace_name": "원청사 수원본사",
        "equipment_type": "성능 테스트 설비",
        "process_name": "최종검사",
        "equipment_name": "배터리 셀 에이징 챔버",
        "equipment_no": "OPR-SW-QA-010",
    },
]


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def _resolve_parent_org_id(cur: Any) -> int:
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
            "opr_company_orgs 에 본법인(124-81-50000) 행이 없습니다. "
            "run_seed_opr_company_org_dev.py 를 먼저 실행하세요."
        )
    return int(row[0])


def _ensure_product_id(cur: Any) -> int:
    cur.execute(
        "SELECT id FROM opr_products WHERE code = %s ORDER BY id LIMIT 1",
        (PRODUCT_CODE,),
    )
    row = cur.fetchone()
    if row is None:
        raise RuntimeError(
            f"opr_products 에 code={PRODUCT_CODE!r} 가 없습니다. "
            "run_seed_opr_workplaces_product_a_dev.py 를 먼저 실행하세요."
        )
    return int(row[0])


def _resolve_workplace_id(
    cur: Any, org_id: int, product_id: int, workplace_name: str
) -> int:
    cur.execute(
        """
        SELECT id FROM opr_workplaces
        WHERE opr_company_org_id = %s
          AND product_id = %s
          AND btrim(workplace_name) = btrim(%s)
        ORDER BY id
        LIMIT 1
        """,
        (org_id, product_id, workplace_name),
    )
    row = cur.fetchone()
    if row is None:
        raise RuntimeError(
            f"사업장을 찾을 수 없습니다: {workplace_name!r} (product_id={product_id}). "
            "run_seed_opr_workplaces_product_a_dev.py 로 사업장을 넣었는지 확인하세요."
        )
    return int(row[0])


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

    sync_eq_by_workplace_and_no = """
        UPDATE opr_equipments SET
            equipment_type = %(equipment_type)s,
            process_name = %(process_name)s,
            equipment_name = %(equipment_name)s,
            updated_at = now()
        WHERE opr_workplace_id = %(opr_workplace_id)s
          AND equipment_no = %(equipment_no)s
    """
    insert_eq = """
        INSERT INTO opr_equipments (
            opr_workplace_id,
            equipment_type, process_name, equipment_no, equipment_name
        ) VALUES (
            %(opr_workplace_id)s,
            %(equipment_type)s, %(process_name)s, %(equipment_no)s, %(equipment_name)s
        )
    """

    try:
        with psycopg.connect(conninfo) as conn:
            with conn.cursor() as cur:
                org_id = _resolve_parent_org_id(cur)
                product_id = _ensure_product_id(cur)

                for row in EQUIPMENTS:
                    wp_id = _resolve_workplace_id(
                        cur, org_id, product_id, row["workplace_name"]
                    )
                    params = {
                        "opr_workplace_id": wp_id,
                        "equipment_type": row["equipment_type"],
                        "process_name": row["process_name"],
                        "equipment_no": row["equipment_no"],
                        "equipment_name": row["equipment_name"],
                    }
                    cur.execute(sync_eq_by_workplace_and_no, params)
                    synced = cur.rowcount
                    if synced > 0:
                        print(
                            f"[sync {synced} row(s)] {row['equipment_no']} "
                            f"workplace_id={wp_id}"
                        )
                    else:
                        cur.execute(insert_eq, params)
                        print(
                            f"[insert] {row['equipment_no']} → workplace_id={wp_id}"
                        )
            conn.commit()
    except Exception as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1

    print("완료.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
