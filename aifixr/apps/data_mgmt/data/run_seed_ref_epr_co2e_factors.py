"""
ref_epr_co2e_factors 시드 — CSV(utf-8-sig)를 dataset_key 단위로 삭제 후 재적재.

  cd kj
  python aifixr/apps/data_mgmt/data/run_seed_ref_epr_co2e_factors.py

CSV 위치(기본):
  aifixr/apps/data_mgmt/data/ref_epr_co2e_factors/epr_20210802.csv

컬럼: dataset_key, major_category, sub_category, item_name, activity_unit, co2e_factor

전제: Alembic 마이그레이션 `d4e5f6a7b8c9_ref_epr_co2e_factors` 적용 후 실행.
"""

from __future__ import annotations

import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def main() -> int:
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("python-dotenv 가 필요합니다.", file=sys.stderr)
        return 1
    try:
        import psycopg
    except ImportError:
        print("psycopg 가 필요합니다: pip install psycopg[binary]", file=sys.stderr)
        return 1

    root = _kj_root()
    load_dotenv(root / ".env")
    import os

    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        print("DATABASE_URL 없음", file=sys.stderr)
        return 1

    csv_path = root / "aifixr/apps/data_mgmt/data/ref_epr_co2e_factors/epr_20210802.csv"
    if not csv_path.is_file():
        print(f"CSV 없음: {csv_path}", file=sys.stderr)
        return 1

    rows_out: list[tuple[Any, ...]] = []
    dataset_keys: set[str] = set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            dk = (row.get("dataset_key") or "").strip()
            if not dk:
                continue
            dataset_keys.add(dk)
            try:
                fac = Decimal(str(row.get("co2e_factor", "")).strip().replace(",", ""))
            except (InvalidOperation, ValueError):
                continue
            rows_out.append(
                (
                    dk,
                    (row.get("major_category") or "").strip(),
                    (row.get("sub_category") or "").strip(),
                    (row.get("item_name") or "").strip(),
                    (row.get("activity_unit") or "").strip(),
                    fac,
                )
            )

    if not rows_out:
        print("적재할 유효 행이 없습니다.", file=sys.stderr)
        return 1

    url = _normalize_database_url(raw_url)
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = current_schema() AND table_name = 'ref_epr_co2e_factors'
                """
            )
            if cur.fetchone() is None:
                print("ref_epr_co2e_factors 테이블이 없습니다. alembic upgrade head 를 실행하세요.", file=sys.stderr)
                return 1

            for dk in dataset_keys:
                cur.execute("DELETE FROM ref_epr_co2e_factors WHERE dataset_key = %s", (dk,))

            cur.executemany(
                """
                INSERT INTO ref_epr_co2e_factors
                  (dataset_key, major_category, sub_category, item_name, activity_unit, co2e_factor)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                rows_out,
            )
        conn.commit()

    print(f"적재 완료: {len(rows_out)}행, dataset_key={sorted(dataset_keys)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
