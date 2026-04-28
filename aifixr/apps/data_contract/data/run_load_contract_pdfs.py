"""
데이터 컨트랙트 PDF 파일을 Neon DB에 업로드

실행:
  cd kj
  python aifixr/apps/data_contract/data/run_load_contract_pdfs.py

전제:
  - .env 의 DATABASE_URL 설정
  - Alembic 베이스라인으로 dc_contract_revisions 테이블 존재
  - data/ 폴더에 PDF 파일 3개 존재

동작:
  - DC-2026-02 / 03 / 04 행이 없으면 개발용 메타데이터를 INSERT 한 뒤 PDF(BYTEA)를 채움
  - 행은 있는데 document_content 만 비어 있으면 PDF만 채움
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _kj_root() -> Path:
    """kj 프로젝트 루트 경로 반환"""
    # .../kj/aifixr/apps/data_contract/data/this_file.py → 5단계 상위가 kj
    return Path(__file__).resolve().parent.parent.parent.parent.parent


def _revision_seed_rows() -> list[dict[str, Any]]:
    from aifixr.apps.data_contract.v1.models.enums import DcRevisionStatus

    return [
        {
            "version_code": "DC-2026-02",
            "title": "데이터컨트랙트 초기본",
            "document_storage_key": "contracts/DC-2026-02/data-consent-v1.pdf",
            "summary": "최초 버전",
            "effective_from": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "is_current": False,
            "status": DcRevisionStatus.RETIRED.value,
            "approver_label": "Legal Team | Seed",
        },
        {
            "version_code": "DC-2026-03",
            "title": "데이터컨트랙트 (GDPR 조항 반영)",
            "document_storage_key": "contracts/DC-2026-03/data-consent-v2.pdf",
            "summary": "GDPR 준수 조항 추가, 제3자 제공 범위 명확화",
            "effective_from": datetime(2026, 3, 1, tzinfo=timezone.utc),
            "is_current": False,
            "status": DcRevisionStatus.RETIRED.value,
            "approver_label": "Legal Team | Kim Beom-mu (seed)",
        },
        {
            "version_code": "DC-2026-04",
            "title": "데이터컨트랙트 (2026-04)",
            "document_storage_key": "contracts/DC-2026-04/data-consent-v3.pdf",
            "summary": "개발용 시드 — PDF는 본 스크립트로 적재",
            "effective_from": datetime(2026, 4, 1, tzinfo=timezone.utc),
            "is_current": True,
            "status": DcRevisionStatus.ACTIVE.value,
            "approver_label": "Legal Team | Seed",
        },
    ]


async def _ensure_revision_rows(session: Any) -> int:
    """없는 version_code 만 INSERT. 반환: 새로 넣은 행 수."""
    from sqlalchemy import select, update

    from aifixr.apps.data_contract.v1.models.bases import DcContractRevision
    from aifixr.apps.data_contract.v1.models.enums import DcRevisionStatus

    seed_codes = [r["version_code"] for r in _revision_seed_rows()]

    inserted = 0
    for row in _revision_seed_rows():
        res = await session.execute(
            select(DcContractRevision).where(DcContractRevision.version_code == row["version_code"])
        )
        if res.scalar_one_or_none() is None:
            session.add(DcContractRevision(**row))
            inserted += 1
    if inserted:
        await session.flush()

    # 시드에 쓰는 세 버전 안에서만 current 정리 (다른 개정 행은 건드리지 않음)
    await session.execute(
        update(DcContractRevision)
        .where(DcContractRevision.version_code.in_(seed_codes))
        .values(is_current=False)
    )
    await session.execute(
        update(DcContractRevision)
        .where(DcContractRevision.version_code == "DC-2026-04")
        .values(is_current=True, status=DcRevisionStatus.ACTIVE.value)
    )
    return inserted


async def load_pdfs() -> int:
    """PDF 파일을 DB에 업로드"""
    try:
        from dotenv import load_dotenv
        from sqlalchemy import select, update
        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
        from sqlalchemy.orm import sessionmaker
    except ImportError as e:
        print(f"필요한 패키지가 없습니다: {e}", file=sys.stderr)
        print("pip install python-dotenv sqlalchemy asyncpg", file=sys.stderr)
        return 1

    # .env 로드 및 Python path 설정
    root = _kj_root()
    
    # kj 폴더를 Python path에 추가 (aifixr 모듈 import 가능하도록)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    
    load_dotenv(root / ".env")

    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        print("DATABASE_URL 이 비어 있습니다. kj/.env 를 확인하세요.", file=sys.stderr)
        return 1
    
    # postgresql:// → postgresql+asyncpg:// 자동 변환
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif not url.startswith("postgresql+asyncpg://"):
        print("DATABASE_URL이 postgresql:// 또는 postgresql+asyncpg:// 형식이어야 합니다.", file=sys.stderr)
        return 1
    
    # asyncpg는 sslmode와 channel_binding을 지원하지 않음
    # 간단하게 제거 (Neon은 기본적으로 SSL 사용)
    import re
    url = re.sub(r'[?&]sslmode=[^&]*', '', url)
    url = re.sub(r'[?&]channel_binding=[^&]*', '', url)
    # URL 끝에 남은 & 제거
    url = url.rstrip('&')

    # PDF 파일 경로
    data_dir = Path(__file__).resolve().parent
    pdf_files = [
        ("DC-2026-02", "AIFIX_DATA_CONTRACT_DC-2026-02.pdf"),
        ("DC-2026-03", "AIFIX_DATA_CONTRACT_DC-2026-03.pdf"),
        ("DC-2026-04", "AIFIX_DATA_CONTRACT_DC-2026-04.pdf"),
    ]

    # 파일 존재 확인
    for version_code, filename in pdf_files:
        pdf_path = data_dir / filename
        if not pdf_path.is_file():
            print(f"[ERR] PDF 파일이 없습니다: {pdf_path}", file=sys.stderr)
            print(f"   data/ 폴더에 {filename} 파일을 복사하세요.", file=sys.stderr)
            return 1

    # DB 연결
    engine = create_async_engine(url, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    try:
        async with async_session() as session:
            from aifixr.apps.data_contract.v1.models.bases import DcContractRevision

            n_new = await _ensure_revision_rows(session)
            if n_new:
                print(f"[INFO] dc_contract_revisions 시드 INSERT {n_new}건 (없던 version_code 만).")

            uploaded = 0
            for version_code, filename in pdf_files:
                pdf_path = data_dir / filename
                pdf_content = pdf_path.read_bytes()
                file_size_kb = len(pdf_content) / 1024

                result = await session.execute(
                    select(DcContractRevision).where(
                        DcContractRevision.version_code == version_code
                    )
                )
                revision = result.scalar_one_or_none()

                if not revision:
                    print(
                        f"[ERR] {version_code} 행이 여전히 없습니다. "
                        "version_code·유니크 제약을 확인하세요.",
                        file=sys.stderr,
                    )
                    await session.rollback()
                    return 1

                stmt = (
                    update(DcContractRevision)
                    .where(DcContractRevision.version_code == version_code)
                    .values(document_content=pdf_content)
                )
                await session.execute(stmt)
                uploaded += 1
                print(f"[OK] {version_code} document_content 반영 ({file_size_kb:.2f} KB)")

            await session.commit()
            expected = len(pdf_files)
            if uploaded == expected:
                print(f"\n[DONE] PDF {uploaded}/{expected}건 반영 완료.")
                return 0
            print(
                f"\n[ERR] PDF 반영 {uploaded}/{expected}건만 성공했습니다.",
                file=sys.stderr,
            )
            return 1

    except Exception as e:
        print(f"[ERR] 오류 발생: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1
    finally:
        await engine.dispose()


def main() -> int:
    """메인 함수"""
    return asyncio.run(load_pdfs())


if __name__ == "__main__":
    raise SystemExit(main())
