"""
정책기반(Gemini): 임베딩 REST·화면 서술.
- 임베딩: generativelanguage REST embedContent (httpx). 배치는 run_embed_anomaly_reasons.py.
- 화면용 서술: google.generativeai GenerativeModel.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_MAX_EMBED_CHARS = 8000
_MAX_REASON_CHARS = 6000
# 임베딩 벡터 미리보기에 넣을 앞쪽 차원 수 (프롬프트 길이 제한)
_EMBED_PREVIEW_DIMS = 32
# generativelanguage REST embedContent — 공식 문서 기준 현행 모델
_DEFAULT_EMBED_MODEL = "gemini-embedding-001"
_EMBED_REST_FALLBACKS = (
    "gemini-embedding-001",
    "text-embedding-004",
    "embedding-001",
)


def _short_embedding_model_id(model_name: str) -> str:
    m = (model_name or "").strip()
    if m.startswith("models/"):
        m = m[len("models/") :]
    return m or _DEFAULT_EMBED_MODEL


def _parse_embed_content_response(data: dict[str, Any]) -> list[float] | None:
    emb = data.get("embedding")
    if isinstance(emb, dict):
        vals = emb.get("values")
        if isinstance(vals, list) and vals and all(isinstance(x, (int, float)) for x in vals):
            return [float(x) for x in vals]
    embs = data.get("embeddings")
    if isinstance(embs, list) and embs:
        e0 = embs[0]
        if isinstance(e0, dict):
            vals = e0.get("values")
            if isinstance(vals, list) and vals and all(isinstance(x, (int, float)) for x in vals):
                return [float(x) for x in vals]
    return None


def _embed_content_rest(*, api_key: str, model_short: str, text: str) -> list[float] | None:
    """POST v1beta/models/{id}:embedContent (공식 REST)."""
    try:
        import httpx
    except ImportError:
        logger.warning("httpx 미설치 — requirements.txt 의 httpx 확인")
        return None

    mid = _short_embedding_model_id(model_short)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{mid}:embedContent"
    payload = {
        "model": f"models/{mid}",
        "content": {"parts": [{"text": text}]},
    }
    try:
        with httpx.Client(timeout=120.0) as client:
            r = client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.RequestError as e:
        logger.warning("임베딩 REST 연결 실패 model=%s: %s", mid, e)
        return None
    if r.status_code != 200:
        logger.debug(
            "embedContent REST model=%s HTTP %s: %s",
            mid,
            r.status_code,
            (r.text or "")[:400],
        )
        return None
    try:
        data = r.json()
    except ValueError:
        return None
    return _parse_embed_content_response(data)


def embed_text(*, api_key: str, model_name: str, text: str) -> tuple[list[float], str] | None:
    """
    generativelanguage.googleapis.com v1beta embedContent (REST).
    레거시 google.generativeai gRPC 는 일부 키/버전에서 구 모델만 노출되어 404가 나는 경우가 있어 REST를 사용한다.
    성공 시 (벡터, 실제 사용한 짧은 모델 id). 실패 시 None.
    """
    raw = (text or "").strip()
    if not raw:
        return None
    if len(raw) > _MAX_EMBED_CHARS:
        raw = raw[:_MAX_EMBED_CHARS]

    primary = _short_embedding_model_id(model_name)
    ordered: list[str] = []
    seen: set[str] = set()
    for m in (primary, *_EMBED_REST_FALLBACKS):
        if m not in seen:
            seen.add(m)
            ordered.append(m)

    for mid in ordered:
        vec = _embed_content_rest(api_key=api_key, model_short=mid, text=raw)
        if vec:
            return vec, mid

    logger.warning(
        "Gemini embedContent(REST) 실패: 요청=%r, 시도=%s. "
        "GOOGLE_API_KEY(AI Studio)·Generative Language API 사용 가능 여부를 확인하세요.",
        model_name,
        ordered,
    )
    return None


def format_embedding_preview(vector: list[float] | None, max_dims: int = _EMBED_PREVIEW_DIMS) -> tuple[int | None, str | None]:
    """(차원, 앞부분 벡터를 콤마 구분 문자열). 벡터 없으면 (None, None)."""
    if not vector:
        return None, None
    n = len(vector)
    head = vector[: max_dims]
    s = ", ".join(f"{x:.6f}" for x in head)
    return n, s


def generate_display_narrative(
    *,
    api_key: str,
    model_name: str,
    workplace_name: str,
    reporting_year: int,
    reporting_month: int,
    final_status: str,
    rule_score: float,
    final_score: float,
    metrics_summary: str,
    rule_engine_reason: str,
    rule_evaluations_text: str,
    embedding_model: str | None,
    embedding_dimension: int | None,
    embedding_vector_preview: str | None,
    embedded_source_text: str | None,
    score_physical: float | None = None,
    score_timeseries: float | None = None,
    score_relation: float | None = None,
    final_threshold: float | None = None,
) -> str | None:
    """
    DB에 저장된 규칙 결과 + 임베딩(차원·앞쪽 값·임베딩 입력문)을 근거로 화면용 한국어 서술 생성.
    임베딩이 없으면 프롬프트에 그 사실을 명시한다.
    출력 형식: 도입 + 규칙 2개(물리·시계열) + 관계분석 에이전트 + 최종 점수 설명을 **5문단**으로 요청한다.
    """
    try:
        import google.generativeai as genai  # type: ignore[import-untyped]
    except ImportError:
        logger.warning("google-generativeai 미설치")
        return None

    if embedding_dimension is not None and embedding_vector_preview:
        emb_block = f"""임베딩 정보(동일 원인 텍스트를 벡터화한 결과의 일부):
- 임베딩 모델: {embedding_model or "미상"}
- 벡터 차원: {embedding_dimension}
- 벡터 앞부분 값(참고용, 직역하지 말 것): {embedding_vector_preview}
- 임베딩에 사용된 원문: {embedded_source_text or "(없음)"}
"""
    else:
        emb_block = """임베딩 정보: 아직 없음(배치로 anomaly_reason_embedding 을 채우면 반영됨).
위 규칙 엔진 결과만을 근거로 작성하세요."""

    axis_line = ""
    if (
        score_physical is not None
        and score_timeseries is not None
        and score_relation is not None
        and final_threshold is not None
    ):
        axis_line = (
            f"물리(s1)={score_physical:.0f}, 시계열 전력(s2)={score_timeseries:.0f}, "
            f"관계 s3(FT 모델·미로드 시 0)={score_relation:.0f}, 임계 θ={final_threshold:.4f}, "
            f"가중합=0.2·s1+0.1·s2+0.7·s3={final_score:.4f}\n"
        )

    structure_note = (
        "서술 구조: **규칙**으로 다루는 것은 **물리(s1)·시계열(s2) 두 가지**뿐. "
        "**관계분석(FT)** 는 넷째 문단에서 다룬다. 가중합의 **s3는 FT 모델(이상=1·정상=0)만** 쓰이며 REL_RATIO 규칙은 없다. "
        "다섯째 문단에서 가중합·임계·최종 판정을 정리한다.\n"
    )

    prompt = f"""당신은 제조·에너지 데이터 이상치 분석 보조(에이전트)입니다.
운영 화면에 보여 줄 한국어 **종합 의견**만 작성합니다. 아래 규칙 엔진 수치·로그와 모순되면 안 됩니다.

사업장: {workplace_name}
기간: {reporting_year}년 {reporting_month}월
최종 상태(시스템): {final_status}
rule_score(물리 s1)={rule_score:.4f}, final_score={final_score:.4f}
{axis_line}{structure_note}지표 요약: {metrics_summary}

규칙 엔진 요약(원문): {rule_engine_reason}

규칙별 평가(원문):
{rule_evaluations_text}

{emb_block}

반드시 **다섯 문단** 작성하세요(각 항목은 한 문장 이상, 문단 사이 빈 줄 하나).

1) 첫 문단: "{reporting_year}년 {reporting_month}월 {workplace_name}에 대해 **규칙 두 가지**(물리·시계열)와 **관계분석 에이전트**를 검토했다." 를 변형한 도입 한 문장.

2) 둘째 문단: 물리적 분석(s1) 규칙 결과가 어떻게 보였는지(이상/정상, 한두 문장).

3) 셋째 문단: 시계열 분석(s2) 규칙 결과가 어떻게 보였는지(한두 문장).

4) 넷째 문단: **관계분석**(요약 원문에 [관계분석]으로 첨부된 FT 예측·P(이상), 또는 FT 미로드 안내)을 한두 문장으로.

5) 다섯째 문단: 가중합 0.2·s1+0.1·s2+0.7·s3={final_score:.4f} (s3는 **FT 모델만**, 미로드 시 0) 와 임계 θ={(final_threshold if final_threshold is not None else 0.0):.4f} 를 어떻게 적용하는지 설명하고, "따라서 최종적으로는 {'이상치' if final_status == 'anomaly' else '정상'}으로 판단한다"로 끝낼 것(최종 상태는 반드시 시스템 값 {final_status} 와 일치).

- 마크다운·번호 목록 기호(-, 1.)) 없이 평문만.
- 임베딩 숫자는 억지 해석 금지, 필요 시 "유사 사례 벡터 공간 참고" 정도만 언급하거나 생략.
"""
    def _text_from_response(resp: Any) -> str | None:
        # 차단·후보 없음일 때 .text 프로퍼티가 ValueError 등을 던질 수 있음
        try:
            tx = resp.text
            if isinstance(tx, str) and tx.strip():
                return tx.strip()
        except Exception:
            pass
        cands = getattr(resp, "candidates", None) or []
        for c in cands:
            content = getattr(c, "content", None)
            parts = getattr(content, "parts", None) if content is not None else None
            if not parts:
                continue
            chunks: list[str] = []
            for p in parts:
                ptx = getattr(p, "text", None)
                if isinstance(ptx, str) and ptx.strip():
                    chunks.append(ptx.strip())
            if chunks:
                return "\n".join(chunks).strip()
        return None

    def _log_empty_response(resp: Any) -> None:
        pf = getattr(resp, "prompt_feedback", None)
        block = getattr(pf, "block_reason", None) if pf is not None else None
        cands = getattr(resp, "candidates", None) or []
        reasons: list[str] = []
        for i, c in enumerate(cands):
            reasons.append(
                f"[{i}]finish_reason={getattr(c, 'finish_reason', None)!r}"
                f", safety={getattr(c, 'safety_ratings', None)!r}"
            )
        logger.warning(
            "Gemini 응답에 본문 텍스트 없음 model=%s block_reason=%s candidates=%s %s",
            model_name,
            block,
            len(cands),
            " ".join(reasons) if reasons else "(candidates 비어 있음)",
        )

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(model_name.strip())
        response = model.generate_content(
            prompt,
            generation_config={"temperature": 0.25, "max_output_tokens": 4096},
        )
        out = _text_from_response(response)
        if out:
            return out[:_MAX_REASON_CHARS] if len(out) > _MAX_REASON_CHARS else out
        _log_empty_response(response)
    except Exception:
        logger.exception("Gemini generate_display_narrative 실패 model=%s", model_name)
    return None
