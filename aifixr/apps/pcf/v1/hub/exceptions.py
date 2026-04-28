"""PCF 허브 유스케이스 예외 (라우터에서 HTTP으로 매핑)."""


class PcfLogisticsIntegrationError(Exception):
    """Climatiq 등 운송 외부 API 실패 시 — 트랜잭션 롤백 유도."""

    pass
