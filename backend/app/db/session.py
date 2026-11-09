"""Database session and engine management for KisanSaathi-AI.

Provides:
- Asynchronous SQLAlchemy 2.0 engine configuration.
- Support for PostgreSQL (asyncpg) and SQLite (aiosqlite).
- FastAPI async dependency `get_db` with transaction commit/rollback scoping.
- Database bootstrap (`init_db`), health probe (`check_db_health`), and teardown (`close_db`).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import get_settings
from app.db.models import Base

logger = logging.getLogger("kisansaathi.db")


def build_engine_kwargs(database_url: str) -> Dict[str, Any]:
    """Generate engine configuration arguments tailored to dialect."""
    kwargs: Dict[str, Any] = {}

    if "sqlite" in database_url:
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in database_url:
            kwargs["poolclass"] = StaticPool
        else:
            kwargs["poolclass"] = NullPool
    else:
        # PostgreSQL / asyncpg configuration
        settings = get_settings()
        kwargs["pool_size"] = settings.DB_POOL_SIZE
        kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW
        kwargs["pool_pre_ping"] = settings.DB_POOL_PRE_PING
        kwargs["pool_recycle"] = 3600

    return kwargs


def create_app_engine(database_url: Optional[str] = None) -> AsyncEngine:
    """Factory to create an AsyncEngine instance."""
    settings = get_settings()
    url = database_url or settings.DATABASE_URL

    # If SQLite file path, ensure directory exists
    if "sqlite" in url and ":memory:" not in url:
        try:
            file_part = url.split("sqlite+aiosqlite:///")[-1]
            if file_part:
                parent_dir = Path(file_part).parent
                parent_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    kwargs = build_engine_kwargs(url)
    return create_async_engine(url, **kwargs)


# Global application engine and sessionmaker
engine: AsyncEngine = create_app_engine()

async_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


async def init_db(target_engine: Optional[AsyncEngine] = None) -> None:
    """Create all database tables defined in declarative Base metadata."""
    eng = target_engine or engine
    logger.info("Initializing database tables...")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Check SQLite schema for conversations.title and feedback.conversation_id
        if "sqlite" in str(eng.url):
            def _migrate_sqlite_schema(sync_conn: Any) -> None:
                # Inspect conversations table
                cols_res = sync_conn.execute(text("PRAGMA table_info(conversations)"))
                cols = [r[1] for r in cols_res.fetchall()]
                if cols and "title" not in cols:
                    logger.info("Migrating SQLite conversations table: adding 'title' column")
                    sync_conn.execute(text("ALTER TABLE conversations ADD COLUMN title VARCHAR(200) DEFAULT 'कृषि परामर्श सत्र'"))

                # Inspect feedback table
                fb_cols_res = sync_conn.execute(text("PRAGMA table_info(feedback)"))
                fb_cols = [r[1] for r in fb_cols_res.fetchall()]
                if fb_cols and "conversation_id" not in fb_cols:
                    logger.info("Migrating SQLite feedback table: recreating table with conversation_id")
                    sync_conn.execute(text("DROP TABLE IF EXISTS feedback"))
                    Base.metadata.tables["feedback"].create(sync_conn)

            await conn.run_sync(_migrate_sqlite_schema)

    logger.info("Database tables initialized successfully.")


async def close_db(target_engine: Optional[AsyncEngine] = None) -> None:
    """Dispose the async engine connection pool."""
    eng = target_engine or engine
    logger.info("Disposing database connection pool...")
    await eng.dispose()
    logger.info("Database connection pool disposed.")


async def check_db_health(target_engine: Optional[AsyncEngine] = None) -> bool:
    """Execute a simple query to verify database connectivity."""
    eng = target_engine or engine
    try:
        async with eng.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("Database connectivity check failed: %s", exc)
        return False


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an AsyncSession with transaction scoping.

    - Commits automatically if the request executes without uncaught exceptions.
    - Rolls back automatically on any exception.
    - Guarantees the session is closed upon completion.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as exc:
            logger.error("Database transaction rolled back due to error: %s", exc)
            await session.rollback()
            raise
        finally:
            await session.close()
