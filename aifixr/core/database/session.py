"""
데이터베이스 세션 관리
FastAPI 의존성 주입을 위한 세션 팩토리 및 get_db 함수
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker  # type: ignore[import-untyped]
from sqlalchemy.pool import StaticPool  # type: ignore[import-untyped]

from aifixr.core.config import get_settings  # type: ignore[import-untyped]

settings = get_settings()


def create_database_engine():
    """데이터베이스 엔진 생성 (config의 connection_string 사용)"""
    database_url = settings.connection_string

    if not database_url:
        raise ValueError("DATABASE_URL이 설정되지 않았습니다. .env 파일에 DATABASE_URL을 설정하세요.")

    # URL에서 sslmode 파라미터 제거 (asyncpg는 지원하지 않음)
    from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
    parsed = urlparse(database_url)
    query_params = parse_qs(parsed.query)
    
    # sslmode와 channel_binding 파라미터 제거
    query_params.pop('sslmode', None)
    query_params.pop('channel_binding', None)
    
    # 쿼리 파라미터 재구성
    new_query = urlencode(query_params, doseq=True)
    clean_url = urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        parsed.fragment
    ))

    # PostgreSQL URL을 asyncpg로 변환
    if clean_url.startswith("postgresql://"):
        clean_url = clean_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    # 엔진 설정
    debug_mode = settings.debug
    engine_kwargs = {
        "echo": debug_mode,
        "future": True,
        "pool_pre_ping": True,
        "pool_size": 20,  # connection pool 크기 증가
        "max_overflow": 40,  # 추가 연결 허용
        "pool_recycle": 3600,  # 1시간마다 연결 재생성
        "pool_timeout": 60,  # 연결 대기 타임아웃 60초
    }

    # PostgreSQL의 경우 SSL 설정 추가 (Neon DB는 SSL 필수)
    if "postgresql" in clean_url and "sqlite" not in clean_url:
        engine_kwargs["connect_args"] = {
            "ssl": True,  # asyncpg는 ssl=True로 SSL 연결
            "command_timeout": 600,  # SQL 명령 타임아웃 600초 (10분)
            "timeout": 600,  # 연결 타임아웃 600초
            "server_settings": {
                "statement_timeout": "0",  # PostgreSQL statement timeout 무제한 (임베딩 모델 로딩 대응)
                "idle_in_transaction_session_timeout": "0",  # 트랜잭션 내 idle timeout 무제한
            },
        }

    # SQLite의 경우 특별 설정 (테스트 환경)
    if "sqlite" in clean_url:
        engine_kwargs.update({
            "poolclass": StaticPool,
            "connect_args": {
                "check_same_thread": False,
            },
        })

    return create_async_engine(clean_url, **engine_kwargs)

# 전역 엔진 인스턴스
engine = create_database_engine()

# 비동기 세션 팩토리
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    데이터베이스 세션 의존성
    FastAPI Depends와 함께 사용

    사용 예:
        @router.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

async def init_database():
    """
    데이터베이스 연결 확인 및 마이그레이션 상태 체크
    ❌ DDL 자동 생성 금지 - Alembic 우선 전략
    ✅ 연결 테스트 및 마이그레이션 상태만 확인
    """
    from sqlalchemy import text  # type: ignore[import-untyped]

    try:
        async with engine.begin() as conn:
            # 데이터베이스 연결 테스트
            await conn.execute(text("SELECT 1"))

            # alembic_version 테이블 존재 확인 (마이그레이션 적용 여부)
            result = await conn.execute(
                text("SELECT 1 FROM information_schema.tables WHERE table_name = 'alembic_version'")
            )
            alembic_exists = result.fetchone() is not None

            if not alembic_exists:
                # 마이그레이션 미적용 경고 (앱 종료하지 않고 경고만)
                import logging
                logger = logging.getLogger(__name__)
                logger.warning("⚠️ alembic_version 테이블이 없습니다. 마이그레이션을 적용하세요: alembic upgrade head")

    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"데이터베이스 초기화 실패: {e}")
        raise

async def check_migration_status() -> bool:
    """
    마이그레이션 적용 여부 확인 (fail-fast)
    앱 시작 시 가볍게 체크하여 마이그레이션 미적용 시 명확한 에러
    """
    from sqlalchemy import text  # type: ignore[import-untyped]
    import logging

    logger = logging.getLogger(__name__)

    # 커스텀 예외 정의
    class MigrationNotAppliedError(Exception):
        """마이그레이션이 적용되지 않았을 때 발생하는 예외"""
        pass

    try:
        async with AsyncSessionLocal() as session:
            # alembic_version 테이블 존재 여부 확인
            result = await session.execute(
                text("SELECT 1 FROM information_schema.tables WHERE table_name = 'alembic_version'")
            )
            exists = result.fetchone() is not None

            if not exists:
                logger.error("alembic_version 테이블이 존재하지 않습니다. 'alembic upgrade head'를 실행하세요.")
                raise MigrationNotAppliedError()

            logger.info("데이터베이스 마이그레이션 상태 확인 완료")
            return True

    except MigrationNotAppliedError:
        raise
    except Exception as e:
        logger.warning(f"마이그레이션 상태 확인 실패 (무시하고 진행): {e}")
        return False

async def close_database():
    """
    데이터베이스 연결 종료
    애플리케이션 종료 시 호출
    """
    await engine.dispose()
