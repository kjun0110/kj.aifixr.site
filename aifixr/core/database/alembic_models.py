"""
Alembic autogenerate용: 모든 ORM 테이블을 Base.metadata에 등록하기 위해
각 앱의 models.bases 패키지를 import한다.

env.py에서만 사용 (앱 런타임 필수 아님).
"""


def import_all_models() -> None:
    # noqa: F401 — 사이드 이펙트(메타데이터 등록)만 필요
    import aifixr.apps.anomaly.v1.models.bases  # noqa: F401
    import aifixr.apps.data_contract.v1.models.bases  # noqa: F401
    import aifixr.apps.data_mgmt.v1.models.bases  # noqa: F401
    import aifixr.apps.iam.v1.models.bases  # noqa: F401
    import aifixr.apps.invitation.v1.models.bases  # noqa: F401
    import aifixr.apps.notification.v1.models.bases  # noqa: F401
    import aifixr.apps.pcf.v1.models.bases  # noqa: F401
    import aifixr.apps.supply_chain.v1.models.bases  # noqa: F401
