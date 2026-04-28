"""
정책 설명용 컨텍스트 리트리버 (스텁 → 향후 RAG/임베딩 검색 연동).

라우터/에이전트에서 아직 사용하지 않는다. 인터페이스만 고정해 두고,
필요 시 `AnomalyNarrativeService` 등에서 주입해 호출하면 된다.
"""
from __future__ import annotations

from typing import Protocol


class PolicyContextRetriever(Protocol):
    """이상치 행에 대해 정책·근거 문맥을 모은 문자열을 돌려준다."""

    async def fetch(self, *, anomaly_id: int) -> str:
        ...


async def retrieve_policy_context_stub(*, anomaly_id: int) -> str:
    """플레이스홀더: 항상 빈 문자열. 실제 구현 시 anomaly_id 로 DB/벡터 검색."""
    _ = anomaly_id
    return ""
