"""导入和 API 启动时不连接数据库、不自动建表。"""

from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings


def sync_database_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1).replace(
        "postgres+asyncpg://", "postgresql+psycopg://", 1
    )


@lru_cache
def get_sync_engine():
    url = sync_database_url(get_settings().database_url.get_secret_value())
    engine = create_engine(url, pool_pre_ping=True)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(dbapi_connection, _):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


@lru_cache
def get_session_factory():
    return sessionmaker(bind=get_sync_engine(), expire_on_commit=False, autoflush=False)


def reset_engine_cache():
    get_session_factory.cache_clear()
    get_sync_engine.cache_clear()
