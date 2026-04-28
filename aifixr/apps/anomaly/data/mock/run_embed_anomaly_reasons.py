"""
anomaly_electricity_monthly 의 요약 텍스트를 Google 임베딩 API로 벡터화하여 anomaly_reason_embedding 에 upsert.

  cd kj
  python aifixr/apps/anomaly/data/mock/run_embed_anomaly_reasons.py
  python aifixr/apps/anomaly/data/mock/run_embed_anomaly_reasons.py --workplace "원청사 구미공장" --limit 24

전제: kj/.env 에 DATABASE_URL, GOOGLE_API_KEY (및 선택 GEMINI_EMBEDDING_MODEL).
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_KJ_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
if str(_KJ_ROOT) not in sys.path:
    sys.path.insert(0, str(_KJ_ROOT))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aifixr.apps.anomaly.v1.models.bases import AnomalyElectricityMonthly, AnomalyReasonEmbedding
from aifixr.apps.anomaly.v1.spokes.agents.anomaly_gemini_client import embed_text
from aifixr.core.config import get_settings
from aifixr.core.database.session import AsyncSessionLocal


def _kj_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent.parent.parent


def _build_source_text(row: AnomalyElectricityMonthly) -> str:
    parts = [
        f"사업장 {row.workplace_name}",
        f"{row.reporting_year}년 {row.reporting_month}월",
        f"전력 {float(row.electricity_mwh or 0)} MWh",
        f"물리s1={float(row.rule_score or 0)} 시계열s2={float(getattr(row, 'timeseries_score', 0) or 0)} 관계s3={float(row.ai_score or 0)}",
        f"최종점수={float(row.final_score or 0)} 상태={row.final_status}",
    ]
    if row.anomaly_reason:
        parts.append(row.anomaly_reason)
    return "\n".join(parts)


async def _upsert_embedding(
    db: AsyncSession,
    *,
    anomaly_id: int,
    model_name: str,
    vector: list[float],
    source_text: str,
) -> None:
    q = select(AnomalyReasonEmbedding).where(AnomalyReasonEmbedding.anomaly_id == anomaly_id)
    existing = (await db.execute(q)).scalar_one_or_none()
    if existing is None:
        db.add(
            AnomalyReasonEmbedding(
                anomaly_id=anomaly_id,
                embedding_model=model_name,
                embedding_vector=vector,
                source_text=source_text[:8000],
            ),
        )
    else:
        existing.embedding_model = model_name
        existing.embedding_vector = vector
        existing.source_text = source_text[:8000]


async def _run(*, workplace: str | None, limit: int | None, dry_run: bool) -> int:
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("python-dotenv 필요: pip install python-dotenv", file=sys.stderr)
        return 1

    load_dotenv(_kj_root() / ".env")
    settings = get_settings()
    api_key = settings.google_api_key
    if not api_key:
        print("GOOGLE_API_KEY 가 비어 있습니다.", file=sys.stderr)
        return 1
    model_name = settings.gemini_embedding_model

    async with AsyncSessionLocal() as db:
        q = select(AnomalyElectricityMonthly).order_by(
            AnomalyElectricityMonthly.workplace_name_norm,
            AnomalyElectricityMonthly.reporting_year,
            AnomalyElectricityMonthly.reporting_month,
        )
        if workplace and workplace.strip():
            from aifixr.apps.anomaly.v1.spokes.services.anomaly_rule_engine import normalize_workplace_name

            norm = normalize_workplace_name(workplace)
            q = q.where(AnomalyElectricityMonthly.workplace_name_norm == norm)
        if limit is not None and limit > 0:
            q = q.limit(limit)
        rows = list((await db.execute(q)).scalars().all())

        if not rows:
            print("대상 행이 없습니다.")
            return 0

        ok = 0
        for row in rows:
            text = _build_source_text(row)
            emb = embed_text(api_key=api_key, model_name=model_name, text=text)
            if emb is None:
                print(f"[skip] id={row.id} 임베딩 실패")
                continue
            vec, used_model = emb
            if dry_run:
                print(f"[dry-run] id={row.id} dim={len(vec)} model={used_model} preview={text[:80]!r}...")
                ok += 1
                continue
            await _upsert_embedding(
                db,
                anomaly_id=row.id,
                model_name=used_model,
                vector=vec,
                source_text=text,
            )
            await db.commit()
            print(f"[ok] anomaly_id={row.id} dim={len(vec)}")
            ok += 1

        print(f"완료: 처리 {ok}/{len(rows)}")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="이상치 요약 텍스트 → anomaly_reason_embedding")
    parser.add_argument("--workplace", type=str, default=None, help="사업장명(부분 아님, 정확히 CSV와 동일 권장)")
    parser.add_argument("--limit", type=int, default=None, help="최대 N건만")
    parser.add_argument("--dry-run", action="store_true", help="DB 미기록, 차원만 확인")
    args = parser.parse_args(argv)
    return asyncio.run(_run(workplace=args.workplace, limit=args.limit, dry_run=args.dry_run))


if __name__ == "__main__":
    raise SystemExit(main())
