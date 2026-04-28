"""
ref_rmi_smelters 시드 — RMI Export CSV(utf-8-sig)를 report_type별로 삭제 후 재적재.

  cd kj
  python aifixr/apps/data_mgmt/data/run_seed_ref_rmi_smelters.py
  python aifixr/apps/data_mgmt/data/run_seed_ref_rmi_smelters.py --only CMRT

CSV 위치(기본):
  aifixr/apps/data_mgmt/data/rmi_smelter_list/CMRT_Export.csv
  aifixr/apps/data_mgmt/data/rmi_smelter_list/AMRT_Export.csv
  aifixr/apps/data_mgmt/data/rmi_smelter_list/EMRT_Export.csv

헤더(각 파일 동일):
  Metal, Smelter Reference, Standard Smelter Name, Country, Smelter ID, City, State Province

전제: Alembic 마이그레이션 `k8l9m0n1o2p3_ref_rmi_smelters` 적용 후 실행.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Any, Iterable


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _normalize_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1).strip()


def _csv_files(root: Path) -> dict[str, Path]:
    base = root / "aifixr/apps/data_mgmt/data/rmi_smelter_list"
    return {
        "CMRT": base / "CMRT_Export.csv",
        "AMRT": base / "AMRT_Export.csv",
        "EMRT": base / "EMRT_Export.csv",
    }


def _read_rows(path: Path, report_type: str) -> list[tuple[Any, ...]]:
    if not path.is_file():
        return []
    seen: set[tuple[str, ...]] = set()
    out: list[tuple[Any, ...]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            metal = (row.get("Metal") or "").strip()
            ref = (row.get("Smelter Reference") or "").strip()
            std = (row.get("Standard Smelter Name") or "").strip()
            country = (row.get("Country") or "").strip()
            sid = (row.get("Smelter ID") or "").strip()
            city = (row.get("City") or "").strip()
            state = (row.get("State Province") or "").strip()
            if not sid and not ref and not metal:
                continue
            key = (report_type, metal, ref, std, country, sid, city, state)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                (
                    report_type,
                    metal,
                    ref,
                    std,
                    country,
                    sid,
                    city,
                    state,
                )
            )
    return out


def main(argv: Iterable[str] | None = None) -> int:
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

    parser = argparse.ArgumentParser(description="RMI 스멜터 CSV → ref_rmi_smelters 적재")
    parser.add_argument(
        "--only",
        choices=("CMRT", "AMRT", "EMRT"),
        help="해당 report_type만 재적재(미지정 시 전체)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = _kj_root()
    load_dotenv(root / ".env")
    import os

    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        print("DATABASE_URL 없음", file=sys.stderr)
        return 1

    files = _csv_files(root)
    to_run = [args.only] if args.only else list(files.keys())

    url = _normalize_database_url(raw_url)
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = current_schema() AND table_name = 'ref_rmi_smelters'
                """
            )
            if cur.fetchone() is None:
                print(
                    "ref_rmi_smelters 테이블이 없습니다. alembic upgrade head 를 실행하세요.",
                    file=sys.stderr,
                )
                return 1

            total = 0
            for rt in to_run:
                p = files[rt]
                rows = _read_rows(p, rt)
                cur.execute("DELETE FROM ref_rmi_smelters WHERE report_type = %s", (rt,))
                if rows:
                    cur.executemany(
                        """
                        INSERT INTO ref_rmi_smelters
                          (report_type, metal, smelter_reference, standard_smelter_name,
                           country, smelter_id, city, state_province)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        rows,
                    )
                total += len(rows)
                print(f"  {rt}: {len(rows)}행 ({p.name})")

        conn.commit()

    print(f"적재 완료: 총 {total}행")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
