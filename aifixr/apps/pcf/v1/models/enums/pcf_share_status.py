"""하위→상위 PCF/데이터 공유 상태 (pcf_upstream_shares.status)."""
from enum import StrEnum


class PcfShareStatus(StrEnum):
    NOT_SHARED = "not_shared"
    SHARED = "shared"
    REVOKED = "revoked"
