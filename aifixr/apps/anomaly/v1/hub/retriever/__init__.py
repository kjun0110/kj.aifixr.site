"""
정책기반 리트리버 — 규칙 결과·임베딩·외부 지식을 **한 문맥**으로 모아
서술/에이전트에 넣기 위한 확장 지점.

현재 파이프라인은 `spokes/agents/anomaly_narrative_service` 가 DB를 직접 읽는다.
RAG·벡터 검색·정책 문서 조회를 붙일 때 이 패키지에서 조합 로직을 구현하면 된다.
"""

from aifixr.apps.anomaly.v1.hub.retriever.policy_context_retriever import (
    PolicyContextRetriever,
    retrieve_policy_context_stub,
)

__all__ = ["PolicyContextRetriever", "retrieve_policy_context_stub"]
