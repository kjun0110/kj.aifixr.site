"""
aifixr 설정 모듈
.env 기반 설정 로드 및 get_settings() 제공
"""
from .config import Settings, get_settings

__all__ = ["get_settings", "Settings"]
