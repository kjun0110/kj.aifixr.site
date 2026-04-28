import os
from logging.config import fileConfig

from dotenv import load_dotenv
from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# .env 파일 로드 (alembic.ini 기준 프로젝트 루트)
config = context.config
config_file_dir = os.path.dirname(config.config_file_name or "")
if not config_file_dir:
    config_file_dir = os.getcwd()
load_dotenv(os.path.join(config_file_dir, ".env"))

# DATABASE_URL 필수: .env에 없으면 에러
database_url = os.getenv("DATABASE_URL")
if not database_url or not database_url.strip():
    raise ValueError(
        "DATABASE_URL이 .env에 설정되지 않았습니다. "
        "Neon DB 등 연결 정보를 .env의 DATABASE_URL에 넣어주세요."
    )
database_url = database_url.strip()
# postgresql:// 는 기본으로 psycopg2 드라이버를 요구함. 프로젝트는 psycopg3(psycopg[binary]) 사용.
if (
    database_url.startswith("postgresql://")
    and "+psycopg" not in database_url.split("://", 1)[0]
):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
config.set_main_option("sqlalchemy.url", database_url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# autogenerate: 모든 앱 ORM을 import 후 Base.metadata 사용
from aifixr.core.database.base import Base
from aifixr.core.database.alembic_models import import_all_models

import_all_models()
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
