"""
.env 기반 설정
프로젝트 루트(kj) 기준 .env 로드 후 환경변수 노출
"""
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv  # type: ignore[import-untyped]

# aifixr.core 패키지 기준으로 프로젝트 루트(kj) 찾아 .env 로드
_this_dir = Path(__file__).resolve().parent
# aifixr/core/config -> kj
_project_root = _this_dir.parent.parent.parent
_env_path = _project_root / ".env"
load_dotenv(_env_path)


class Settings:
    """애플리케이션 설정 (.env 값 읽기)"""

    @property
    def connection_string(self) -> Optional[str]:
        """DB 연결 문자열 (DATABASE_URL)."""
        v = os.getenv("DATABASE_URL", "").strip()
        return v or None

    @property
    def debug(self) -> bool:
        """DEBUG 모드 여부."""
        return os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

    @property
    def upstash_redis_rest_url(self) -> Optional[str]:
        """Upstash Redis REST URL."""
        return os.getenv("UPSTASH_REDIS_REST_URL", "").strip() or None

    @property
    def upstash_redis_rest_token(self) -> Optional[str]:
        """Upstash Redis REST Token."""
        return os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip() or None

    @property
    def ec2_host(self) -> Optional[str]:
        """EC2 호스트."""
        return os.getenv("EC2_HOST", "").strip() or None

    @property
    def ec2_ssh_key(self) -> Optional[str]:
        """EC2 SSH 키 경로."""
        return os.getenv("EC2_SSH_KEY", "").strip() or None

    @property
    def ec2_username(self) -> Optional[str]:
        """EC2 사용자명."""
        return os.getenv("EC2_USERNAME", "").strip() or None

    @property
    def climatiq_api_key(self) -> Optional[str]:
        """Climatiq API 키 (Freight intermodal 등)."""
        v = os.getenv("CLIMATIQ_API_KEY", "").strip()
        return v or None

    @property
    def google_api_key(self) -> Optional[str]:
        """
        Google Generative Language (Gemini) API 키.
        AI Studio(https://aistudio.google.com/apikey) 발급 — Gmail OAuth GOOGLE_CLIENT_* 와 무관.
        """
        v = os.getenv("GOOGLE_API_KEY", "").strip()
        return v or None

    @property
    def gemini_model(self) -> str:
        """텍스트 생성·에이전트 추론용 Gemini 모델 id. 환경 미설정 시 2.5 Flash 권장."""
        v = os.getenv("GEMINI_MODEL", "").strip()
        return v or "gemini-2.5-flash"

    @property
    def gemini_embedding_model(self) -> str:
        """
        임베딩 API 모델 id (generativelanguage v1beta embedContent).
        공식 권장: gemini-embedding-001. 레거시 embedding-001/text-embedding-004 는 환경에 따라 미노출될 수 있음.
        """
        v = os.getenv("GEMINI_EMBEDDING_MODEL", "").strip()
        return v or "gemini-embedding-001"

    @property
    def anomaly_ai_enabled(self) -> bool:
        """
        이상치 화면용 Gemini 서술(/narrative) 사용.
        임베딩 배치(run_embed_anomaly_reasons.py)는 GOOGLE_API_KEY 만 있으면 됨.
        """
        return os.getenv("ANOMALY_AI_ENABLED", "false").lower() in ("true", "1", "yes")

    @property
    def anomaly_final_threshold(self) -> float:
        """
        최종 이상 판정: 0.2*s1 + 0.1*s2 + 0.7*s3 >= θ (s1~s3는 0 또는 1).
        """
        raw = os.getenv("ANOMALY_FINAL_THRESHOLD", "0.5").strip()
        try:
            v = float(raw)
        except ValueError:
            return 0.5
        return max(0.0, min(1.0, v))

    @property
    def anomaly_ml_artifacts_inference_enabled(self) -> bool:
        """evaluate 시 artifacts/dladapter·FT-transformer 체크포인트 추론(있으면 실행)."""
        return os.getenv("ANOMALY_ML_ARTIFACTS_ENABLED", "true").lower() in ("true", "1", "yes")


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """설정 싱글톤 반환."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
