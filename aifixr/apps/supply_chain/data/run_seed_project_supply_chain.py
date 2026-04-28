"""
공급망 마스터 시드 실행 (psql 사용).

  cd kj
  python aifixr/apps/supply_chain/data/run_seed_project_supply_chain.py

전제: PostgreSQL 클라이언트 psql 설치(또는 PATH / Program Files\\PostgreSQL\\*\\bin).
.env 의 DATABASE_URL 사용 (postgresql+asyncpg:// 는 자동으로 postgresql:// 로 치환).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _kj_root() -> Path:
    # .../kj/aifixr/apps/supply_chain/data/this_file.py → 5단계 상위가 kj
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _find_psql() -> str | None:
    w = shutil.which("psql")
    if w:
        return w
    for ver in ("17", "16", "15", "14", "13"):
        cand = Path(rf"C:\Program Files\PostgreSQL\{ver}\bin\psql.exe")
        if cand.is_file():
            return str(cand)
    return None


def main() -> int:
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("python-dotenv 가 필요합니다: pip install python-dotenv", file=sys.stderr)
        return 1

    root = _kj_root()
    load_dotenv(root / ".env")

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("DATABASE_URL 이 비어 있습니다. kj/.env 를 확인하세요.", file=sys.stderr)
        return 1

    url = url.replace("postgresql+asyncpg://", "postgresql://", 1)

    sql_path = Path(__file__).resolve().parent / "seed_project_supply_chain.sql"
    if not sql_path.is_file():
        print(f"시드 파일 없음: {sql_path}", file=sys.stderr)
        return 1

    psql = _find_psql()
    if not psql:
        print(
            "psql 을 찾을 수 없습니다.\n"
            "  - PostgreSQL 설치 후 PATH 에 ...\\PostgreSQL\\<버전>\\bin 추가, 또는\n"
            "  - Neon 등 웹 콘솔 SQL 에서 해당 .sql 내용 실행",
            file=sys.stderr,
        )
        return 1

    cmd = [psql, url, "-v", "ON_ERROR_STOP=1", "-f", str(sql_path)]
    print("실행:", psql, "<DATABASE_URL>", "-f", sql_path.name)
    r = subprocess.run(cmd, cwd=str(root))
    if r.returncode != 0:
        return int(r.returncode)

    # opr_products TRUNCATE CASCADE 가 opr_workplaces 를 비움 → Tier0 사업장 탭이 빈 목록이 됨.
    wp = (
        root
        / "aifixr"
        / "apps"
        / "data_mgmt"
        / "data"
        / "run_seed_opr_workplaces_product_a_dev.py"
    )
    if wp.is_file():
        print(
            "\n[후속] 원청 사업장 시드 실행:",
            wp.relative_to(root),
            "(공급망 시드로 비워진 opr_workplaces 복구)",
        )
        r2 = subprocess.run([sys.executable, str(wp)], cwd=str(root))
        if r2.returncode != 0:
            return int(r2.returncode)
    else:
        print(
            "\n[건너뜀] 원청 사업장 시드 스크립트 없음:",
            wp,
            file=sys.stderr,
        )

    eq = (
        root
        / "aifixr"
        / "apps"
        / "data_mgmt"
        / "data"
        / "run_seed_opr_equipments_product_a_dev.py"
    )
    if eq.is_file():
        print(
            "\n[후속] 원청 설비 시드 실행:",
            eq.relative_to(root),
            "(Tier0 설비 탭 — opr_workplaces 복구 후 설비 행 적재)",
        )
        r3 = subprocess.run([sys.executable, str(eq)], cwd=str(root))
        return int(r3.returncode)
    print(
        "\n[건너뜀] 원청 설비 시드 스크립트 없음:",
        eq,
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
