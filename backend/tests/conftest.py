"""Pytest configuration and shared fixtures for KisanSaathi-AI backend tests."""

import os
from pathlib import Path
import sys
from typing import AsyncGenerator

import httpx
from httpx import ASGITransport
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# Ensure backend directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Configure test environment variables before importing app
os.environ["APP_ENV"] = "test"
os.environ["INTEGRITY_MODE"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["GNANI_API_KEY"] = ""

from app.core.config import Settings, get_settings
from app.db.models import Base
from app.main import app


@pytest.fixture
def test_settings() -> Settings:
    """Fixture providing test settings with mock mode enabled."""
    return Settings(
        ENVIRONMENT="test",
        INTEGRITY_MODE="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
    )


@pytest_asyncio.fixture
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Fixture creating an isolated in-memory SQLite async engine for tests."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def async_db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Fixture yielding a clean database session bound to the in-memory engine."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Fixture providing an async HTTP client connected to the FastAPI app via ASGI."""
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
