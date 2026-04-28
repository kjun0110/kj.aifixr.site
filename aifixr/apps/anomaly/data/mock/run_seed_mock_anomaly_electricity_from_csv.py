"""
목 CSV → anomaly_electricity_monthly 적재 (지표만, 규칙 평가 미실행).

  cd kj   (또는 kj_work 어디서든 아래처럼 실행 가능)
  python aifixr/apps/anomaly/data/mock/run_seed_mock_anomaly_electricity_from_csv.py
  python aifixr/apps/anomaly/data/mock/run_seed_mock_anomaly_electricity_from_csv.py --csv path/to.csv --dry-run
  # DB를 CSV 내용만 남기고 “원래 시드 상태”로 맞추려면(다른 월·사업장 행 삭제):
  python aifixr/apps/anomaly/data/mock/run_seed_mock_anomaly_electricity_from_csv.py --reset-table

전제:
  - .env 의 DATABASE_URL (asyncpg)
  - Alembic 적용 완료 (electricity_mwh, contract_power_mwh, facility_capacity_mwh 컬럼)
  - CSV는 UTF-8 또는 UTF-8 BOM (Excel 저장 호환). 사업장명은 opr_workplaces.workplace_name 과
    앞뒤 공백 제거(btrim) 기준으로 최소 1건 존재해야 함 (원청 마스터 시드 후 실행 권장).

동작:
  - workplace_name_norm 은 anomaly_rule_engine.normalize_workplace_name 과 동일 규칙
  - 전력·계약·설비 값은 CSV 숫자를 그대로 NUMERIC 에 저장 (단위 MWh, 추가 환산 없음)
  - rule_score / timeseries_score / ai_score / final_score = 0, final_status = normal, scoring_version = v1
  - anomaly_reason / ai_model 은 NULL
  - OPR에서 이상치 탐지 시 CSV 시드가 덮어써지지 않게 하려면, DB에서 지표를 불러온 화면에서
    탐지( preserve_existing_metrics=true )하거나, CSV를 다시 시드한 뒤 사용하세요.
  - --reset-table: anomaly_electricity_monthly 전체 삭제 후 CSV만 INSERT(자식 로그·임베딩은 CASCADE).
    기본 실행은 upsert만 하므로 CSV에 없는 행은 그대로 남습니다.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import sys
from decimal import Decimal
from pathlib import Path

# `python path/to/run_seed_....py` 로 어디서 실행해도 패키지 루트(kj)를 path 에 넣음
_KJ_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly
from aifixr.apps.anomaly.v1.models.enums import AnomalyStatus
from aifixr.apps.data_mgmt.v1.models.bases.opr_workplace import OprWorkplace
from aifixr.apps.anomaly.v1.spokes.services.anomaly_rule_engine import normalize_workplace_name
from aifixr.core.database.session import AsyncSessionLocal


def _kj_root() -> Path:
    """kj/ (aifixr 패키지의 부모). mock/ 깊이 반영해 6단계 상위."""
    return Path(__file__).resolve().parent.parent.parent.parent.parent.parent


def _default_csv() -> Path:
    return Path(__file__).resolve().parent / "input_mock.csv"


def _parse_decimal(s: str) -> Decimal:
    return Decimal(str(s).strip())


async def _workplace_exists(db: AsyncSession, workplace_name: str) -> bool:
    wn = workplace_name.strip()
    q = select(OprWorkplace.id).where(func.btrim(OprWorkplace.workplace_name) == wn).limit(1)
    return (await db.execute(q)).scalar_one_or_none() is not None


async def _peek_action(
    db: AsyncSession,
    *,
    workplace_name: str,
    reporting_year: int,
    reporting_month: int,
) -> str:
    norm = normalize_workplace_name(workplace_name)
    q = select(AnomalyElectricityMonthly.id).where(
        AnomalyElectricityMonthly.workplace_name_norm == norm,
        AnomalyElectricityMonthly.reporting_year == reporting_year,
        AnomalyElectricityMonthly.reporting_month == reporting_month,
    )
    return "update" if (await db.execute(q)).scalar_one_or_none() is not None else "insert"


async def _upsert_row(
    db: AsyncSession,
    *,
    workplace_name: str,
    reporting_year: int,
    reporting_month: int,
    electricity_mwh: Decimal,
    waste_ton: Decimal | None,
    production_qty: Decimal | None,
    temperature_c: Decimal | None,
    contract_power_mwh: Decimal | None,
    facility_capacity_mwh: Decimal | None,
) -> None:
    norm = normalize_workplace_name(workplace_name)
    q = select(AnomalyElectricityMonthly).where(
        AnomalyElectricityMonthly.workplace_name_norm == norm,
        AnomalyElectricityMonthly.reporting_year == reporting_year,
        AnomalyElectricityMonthly.reporting_month == reporting_month,
    )
    row = (await db.execute(q)).scalar_one_or_none()
    if row is None:
        row = AnomalyElectricityMonthly(
            workplace_name=workplace_name.strip(),
            workplace_name_norm=norm,
            reporting_year=reporting_year,
            reporting_month=reporting_month,
        )
        db.add(row)
    else:
        row.workplace_name = workplace_name.strip()

    row.electricity_mwh = electricity_mwh
    row.waste_ton = waste_ton
    row.production_qty = production_qty
    row.temperature_c = temperature_c
    row.contract_power_mwh = contract_power_mwh
    row.facility_capacity_mwh = facility_capacity_mwh

    row.rule_score = Decimal("0")
    row.timeseries_score = Decimal("0")
    row.ai_score = Decimal("0")
    row.final_score = Decimal("0")
    row.final_status = AnomalyStatus.NORMAL.value
    row.scoring_version = "v1"
    row.anomaly_reason = None
    row.ai_model = None


async def _count_monthly_rows(db: AsyncSession) -> int:
    q = select(func.count()).select_from(AnomalyElectricityMonthly)
    return int((await db.execute(q)).scalar_one())


async def _run(
    csv_path: Path,
    *,
    dry_run: bool,
    skip_workplace_check: bool,
    reset_table: bool,
) -> int:
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("python-dotenv 필요: pip install python-dotenv", file=sys.stderr)
        return 1

    load_dotenv(_kj_root() / ".env")

    if not csv_path.is_file():
        print(f"CSV 없음: {csv_path}", file=sys.stderr)
        return 1

    # utf-8-sig: BOM 있으면 제거 후 디코드
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {
            "workplace_name",
            "reporting_year",
            "reporting_month",
            "electricity_mwh",
            "waste_ton",
            "production_qty",
            "temperature_c",
            "contract_power_mwh",
            "facility_capacity_mwh",
        }
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            print(f"CSV 헤더가 기대와 다릅니다. 필요: {sorted(required)}", file=sys.stderr)
            return 1
        rows = list(reader)

    if not rows:
        print("CSV에 데이터 행이 없습니다.", file=sys.stderr)
        return 1

    async with AsyncSessionLocal() as db:
        if reset_table and dry_run:
            n_before = await _count_monthly_rows(db)
            print(f"[dry-run] --reset-table: 커밋 시 anomaly_electricity_monthly {n_before}행 삭제 후 CSV {len(rows)}행 적재")
        elif reset_table and not dry_run:
            n_before = await _count_monthly_rows(db)
            await db.execute(delete(AnomalyElectricityMonthly))
            await db.flush()
            print(f"OK 테이블 초기화: anomaly_electricity_monthly {n_before}행 삭제 (자식 테이블 CASCADE)")

        workplaces_seen: set[str] = set()
        for i, r in enumerate(rows, start=2):
            wn = (r.get("workplace_name") or "").strip()
            if not wn:
                print(f"행 {i}: workplace_name 비어 있음", file=sys.stderr)
                return 1
            if wn not in workplaces_seen:
                workplaces_seen.add(wn)
                if not skip_workplace_check and not await _workplace_exists(db, wn):
                    print(
                        f"행 {i}: opr_workplaces 에 사업장명(btrim 일치) 없음: {wn!r}\n"
                        "  원청 사업장 시드 후 실행하거나 --skip-workplace-check 로 검증 생략",
                        file=sys.stderr,
                    )
                    return 1

            try:
                y = int(r["reporting_year"])
                m = int(r["reporting_month"])
            except (KeyError, ValueError) as e:
                print(f"행 {i}: 연/월 파싱 실패: {e}", file=sys.stderr)
                return 1

            elec = _parse_decimal(r["electricity_mwh"])
            waste = _parse_decimal(r["waste_ton"]) if (r.get("waste_ton") or "").strip() else None
            prod = _parse_decimal(r["production_qty"]) if (r.get("production_qty") or "").strip() else None
            temp = _parse_decimal(r["temperature_c"]) if (r.get("temperature_c") or "").strip() else None
            cpm = _parse_decimal(r["contract_power_mwh"]) if (r.get("contract_power_mwh") or "").strip() else None
            fcm = _parse_decimal(r["facility_capacity_mwh"]) if (r.get("facility_capacity_mwh") or "").strip() else None

            if dry_run:
                act = (
                    "insert"
                    if reset_table
                    else await _peek_action(db, workplace_name=wn, reporting_year=y, reporting_month=m)
                )
                print(f"[dry-run] {act} {y}-{m:02d} {wn} elec={elec}")
            else:
                await _upsert_row(
                    db,
                    workplace_name=wn,
                    reporting_year=y,
                    reporting_month=m,
                    electricity_mwh=elec,
                    waste_ton=waste,
                    production_qty=prod,
                    temperature_c=temp,
                    contract_power_mwh=cpm,
                    facility_capacity_mwh=fcm,
                )

        if dry_run:
            print(f"[dry-run] 총 {len(rows)}행 (커밋 없음)")
            return 0

        await db.commit()
        print(f"OK 적재(또는 갱신) {len(rows)}행")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="목 CSV → anomaly_electricity_monthly")
    parser.add_argument("--csv", type=Path, default=None, help="CSV 경로 (기본: mock 폴더 동명)")
    parser.add_argument("--dry-run", action="store_true", help="DB 커밋 없이 시뮬")
    parser.add_argument(
        "--skip-workplace-check",
        action="store_true",
        help="opr_workplaces 존재 검증 생략 (비권장)",
    )
    parser.add_argument(
        "--reset-table",
        action="store_true",
        help="anomaly_electricity_monthly 전체 삭제 후 CSV만 적재 (CSV와 DB를 동일하게 맞출 때)",
    )
    args = parser.parse_args(argv)
    csv_path = args.csv or _default_csv()
    return asyncio.run(
        _run(
            csv_path,
            dry_run=args.dry_run,
            skip_workplace_check=args.skip_workplace_check,
            reset_table=args.reset_table,
        ),
    )


if __name__ == "__main__":
    raise SystemExit(main())
