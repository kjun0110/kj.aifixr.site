"""
`document_storage_key` → 브라우저에서 열 수 있는 URL.

운영: S3/CloudFront presigned URL 생성기로 교체 가능.
개발: `DATA_CONTRACT_PUBLIC_BASE_URL` 에 스토리지 공개 베이스를 두고 경로 결합.
"""
from __future__ import annotations

import os


def build_document_url(document_storage_key: str) -> str | None:
    """
    미리보기/다운로드용 절대 URL.
    환경변수 없으면 None → API는 JSON에서 null, 문서 리다이렉트는 404.
    """
    base = os.getenv("DATA_CONTRACT_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not base:
        return None
    key = (document_storage_key or "").lstrip("/")
    if not key:
        return None
    return f"{base}/{key}"
