"""
Anomaly v1 hub — 도메인 경계(오케스트레이션·저장소·리트리버)를 두기 위한 패키지.

**현재 상태**
- 이 폴더의 `orchestrators` / `repositories` 는 **비어 있으며**, 앱 전역에서 **import 되지 않음**(플레이스홀더만 있음).
- 실제 **규칙·정책 분기**는 전부 `spokes/` 아래에서 동작한다.

**규칙기반 분기가 있는 위치 (참고)**
- `spokes/services/anomaly_three_axis_service.py` — 물리(s1)·시계열(s2)·관계(s3) 이진 판정
- `spokes/services/anomaly_rule_engine.py` — 온톨로지·사업장명 정규화
- `spokes/services/anomaly_evaluate_service.py` — 적재 + 3축 + (에이전트) ML 부록

**정책기반**
- `spokes/agents/` — ML 아티팩트, Gemini 임베딩·서술, `/narrative`

**향후**
- evaluate 진입을 `hub/orchestrators` 로 모을지,
- DB 접근을 `hub/repositories` 로 모을지,
- RAG·임베딩 조회를 `hub/retriever` 에 둘지는 팀 합의 후 연결하면 됨.
"""
