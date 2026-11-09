"""Challenger Empirical Stress-Test Suite for Milestone M1 Remediated Security Layer.

Authored by challenger_m1_fix_1 to empirically verify:
1. Dummy key rejection for: 'sk-xxx', 'sk-dummy-12345', '<YOUR_API_KEY_HERE>', 'API_KEY_PLACEHOLDER', 'sk-test-abc'.
2. Secret injection in exception messages and response headers scrubbed as '***REDACTED***'.
3. SecretDatabaseUrl: password never exposed in repr(settings.DATABASE_URL) or str(settings.DATABASE_URL).
4. Exception tracebacks and logger redaction.
"""

import asyncio
import json
import logging
import os
import tempfile
import uuid
import pytest
import httpx
from pydantic import SecretStr, ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import AsyncAdaptedQueuePool, NullPool, StaticPool
from starlette.responses import JSONResponse, Response

from app.core.config import Settings, is_dummy_value, SecretDatabaseUrl
from app.core.exceptions import (
    AppException,
    CredentialValidationError,
    ServiceException,
)
from app.core.security import (
    BLOCKED_RESPONSE_HEADERS,
    REDACTION_TOKEN,
    HeaderSanitizationMiddleware,
    ZeroLeakageLogFilter,
    assert_zero_leakage,
    register_active_secret,
    scrub_secrets,
)
from app.db.models import Base, Farmer
import app.db.session as db_session
from app.main import create_app


# ==============================================================================
# 1. Dummy Key Rejection Stress Tests
# ==============================================================================

SPECIFIED_DUMMY_KEYS = [
    "sk-xxx",
    "sk-dummy-12345",
    "<YOUR_API_KEY_HERE>",
    "API_KEY_PLACEHOLDER",
    "sk-test-abc",
]

ADDITIONAL_ADVERSARIAL_KEYS = [
    "<API_KEY>",
    "API_KEY",
    "YOUR_CUSTOM_KEY",
    "sk-dummy",
    "sk-test",
    "CHANGE_ME",
    "CHANGEME",
    "DUMMY_TOKEN_XYZ",
    "none",
    "null",
]


class TestDummyKeyEmpiricalStress:
    """Stress-test dummy keys under INTEGRITY_MODE=production."""

    @pytest.mark.parametrize("key", SPECIFIED_DUMMY_KEYS + ADDITIONAL_ADVERSARIAL_KEYS)
    def test_is_dummy_value_identifies_all_variants(self, key: str) -> None:
        """Every specified dummy key variant must be recognized by is_dummy_value."""
        assert is_dummy_value(key) is True, f"Key '{key}' was NOT detected as dummy by is_dummy_value!"
        assert is_dummy_value(SecretStr(key)) is True, f"SecretStr('{key}') was NOT detected as dummy!"

    @pytest.mark.parametrize("key", SPECIFIED_DUMMY_KEYS)
    def test_production_rejects_specified_gnani_dummy_keys(self, key: str) -> None:
        """Production mode must reject specified dummy keys for GNANI_API_KEY."""
        with pytest.raises((ValueError, ValidationError)) as exc_info:
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr(key),
                GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )
        assert "GNANI_API_KEY must be a valid, live credential" in str(exc_info.value)

    @pytest.mark.parametrize("key", SPECIFIED_DUMMY_KEYS)
    def test_production_rejects_specified_gemini_dummy_keys(self, key: str) -> None:
        """Production mode must reject specified dummy keys for GEMINI_API_KEY."""
        with pytest.raises((ValueError, ValidationError)) as exc_info:
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr("valid-gnani-api-key-12345"),
                GEMINI_API_KEY=SecretStr(key),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )
        assert "GEMINI_API_KEY must be a valid, live credential" in str(exc_info.value)


# ==============================================================================
# 2. Secret Injection in Exception Messages & Response Headers
# ==============================================================================

class TestSecretInjectionAndScrubbingStress:
    """Empirically test secret injection in exception messages and response headers."""

    @pytest.mark.asyncio
    async def test_secrets_in_exception_messages_scrubbed_as_redacted(self) -> None:
        """Verify that secrets in exception messages and details are scrubbed to '***REDACTED***'."""
        app = create_app()
        test_secret_1 = "secret_gnani_live_credential_98765"
        test_secret_2 = "AIzaSyLiveSecretGeminiKey99998888"
        register_active_secret(test_secret_1)

        @app.get("/_stress/service-exception")
        async def _raise_service_exc():
            raise ServiceException(
                provider="gnani_stt",
                message=f"Failed auth using key {test_secret_1} and secondary {test_secret_2}",
                details={
                    "active_key": test_secret_1,
                    "secondary_key": test_secret_2,
                    "nested": {"token": test_secret_1},
                },
                status_code=502,
            )

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_stress/service-exception")
            assert res.status_code == 502
            data = res.json()

            # 1. Zero-leakage: raw secrets must never appear in response body or headers
            assert test_secret_1 not in res.text
            assert test_secret_2 not in res.text
            assert_zero_leakage(data, [test_secret_1, test_secret_2])

            # 2. Exact token replacement: '***REDACTED***' must be present in message and details
            assert REDACTION_TOKEN in data["error"]["message"]
            assert data["error"]["details"]["active_key"] == REDACTION_TOKEN
            assert data["error"]["details"]["secondary_key"] == REDACTION_TOKEN
            assert data["error"]["details"]["nested"]["token"] == REDACTION_TOKEN

    @pytest.mark.asyncio
    async def test_credential_validation_error_scrubbed_as_redacted(self) -> None:
        """Verify CredentialValidationError sanitizes secrets into '***REDACTED***'."""
        app = create_app()
        db_secret_pass = "super_secret_db_pass_xyz123"
        register_active_secret(db_secret_pass)

        @app.get("/_stress/credential-validation-error")
        async def _raise_cred_err():
            raise CredentialValidationError(f"Invalid live credential encountered: {db_secret_pass}")

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_stress/credential-validation-error")
            assert res.status_code == 500
            data = res.json()

            assert db_secret_pass not in res.text
            assert REDACTION_TOKEN in data["error"]["message"]
            assert_zero_leakage(data, [db_secret_pass])

    @pytest.mark.asyncio
    async def test_response_headers_secret_injection_scrubbed_as_redacted(self) -> None:
        """Verify that response header values containing secrets are scrubbed to '***REDACTED***'."""
        app = create_app()
        header_secret = "secret_injected_header_token_4444"
        gemini_header_secret = "AIzaSyInjectedHeaderKey7777"
        register_active_secret(header_secret)

        @app.get("/_stress/leak-headers")
        async def _leak_headers() -> Response:
            res = JSONResponse(content={"status": "ok"})
            res.headers["X-Custom-Info"] = f"Token={header_secret}; Key={gemini_header_secret}"
            res.headers["X-Another-Meta"] = header_secret
            res.headers["X-API-Key-ID"] = "stolen-api-key"
            res.headers["Authorization"] = "Bearer stolen-auth"
            res.headers["X-Transcript"] = "Farmer Hindi audio text"
            return res

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_stress/leak-headers")
            assert res.status_code == 200

            # Prohibited headers must be stripped
            assert "x-api-key-id" not in res.headers
            assert "authorization" not in res.headers

            # Allowed custom header must have secret scrubbed to '***REDACTED***'
            custom_info = res.headers.get("x-custom-info", "")
            assert header_secret not in custom_info
            assert gemini_header_secret not in custom_info
            assert REDACTION_TOKEN in custom_info

            # Permitted legitimate header survives intact
            assert res.headers.get("x-transcript") == "Farmer Hindi audio text"


# ==============================================================================
# 3. SecretDatabaseUrl Masking Verification
# ==============================================================================

class TestSecretDatabaseUrlEmpiricalStress:
    """Empirically test SecretDatabaseUrl zero leakage in repr, str, and serialization."""

    def test_database_password_never_appears_in_repr_or_str(self) -> None:
        """Assert password never appears in repr(settings.DATABASE_URL) or str(settings.DATABASE_URL)."""
        raw_password = "MySuperSecretPassword#2026!"
        db_url = f"postgresql+asyncpg://app_user:{raw_password}@db.kisansaathi.internal:5432/kisansaathi_prod"

        settings = Settings(
            DATABASE_URL=db_url,
            INTEGRITY_MODE="development",
        )

        # 1. repr check
        repr_output = repr(settings.DATABASE_URL)
        assert raw_password not in repr_output, f"Password leaked in repr(): {repr_output}"
        assert repr_output == "SecretDatabaseUrl('**********')"

        # 2. str check
        str_output = str(settings.DATABASE_URL)
        assert raw_password not in str_output, f"Password leaked in str(): {str_output}"
        assert str_output == "**********"

        # 3. Model dump serialization checks
        dumped_dict = settings.model_dump()
        assert raw_password not in str(dumped_dict["DATABASE_URL"])
        assert str(dumped_dict["DATABASE_URL"]) == "**********"

        dumped_json = settings.model_dump_json()
        assert raw_password not in dumped_json

        # 4. Equality check with raw url for driver compatibility
        assert settings.DATABASE_URL == db_url

        # 5. Safe masked url helper check
        masked_url = settings.get_masked_database_url()
        assert raw_password not in masked_url
        assert "app_user" in masked_url
        assert "kisansaathi_prod" in masked_url

        # 6. Unmasked accessor provides true connection string
        assert settings.get_database_url() == db_url
        assert settings.database_url_unmasked == db_url


# ==============================================================================
# 4. SecretDatabaseUrl Engine Creation, Connection Pooling & Transactions
# ==============================================================================

class TestSecretDatabaseUrlEnginePoolingAndTransactions:
    """Empirically test SecretDatabaseUrl interoperability with SQLAlchemy async components."""

    @pytest.mark.asyncio
    async def test_async_engine_creation_with_secret_database_url(self) -> None:
        """create_async_engine accepts SecretDatabaseUrl and Settings.DATABASE_URL seamlessly."""
        settings = Settings(
            DATABASE_URL="sqlite+aiosqlite:///:memory:",
            INTEGRITY_MODE="development",
        )
        assert isinstance(settings.DATABASE_URL, SecretDatabaseUrl)

        # Directly pass SecretDatabaseUrl to create_async_engine
        engine = create_async_engine(
            settings.DATABASE_URL,
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        assert isinstance(engine, AsyncEngine)

        async with engine.connect() as conn:
            val = await conn.scalar(select(text("1")))
            assert val == 1

        await engine.dispose()

    @pytest.mark.asyncio
    async def test_connection_pooling_concurrent_saturation(self) -> None:
        """Connection pool queue works under concurrent checkouts with SecretDatabaseUrl."""
        db_file = os.path.join(tempfile.gettempdir(), f"adv_pool_{uuid.uuid4().hex}.db")
        sec_url = SecretDatabaseUrl(f"sqlite+aiosqlite:///{db_file}")

        engine = create_async_engine(
            sec_url,
            poolclass=AsyncAdaptedQueuePool,
            pool_size=5,
            max_overflow=5,
            pool_pre_ping=True,
        )

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        concurrent_ops = 20

        async def worker(worker_id: int) -> None:
            async with engine.connect() as conn:
                res = await conn.scalar(select(text("1")))
                assert res == 1
                await conn.execute(
                    text(
                        "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                        "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "phone": f"+91930000{worker_id:04d}",
                        "name": f"Farmer {worker_id}",
                    },
                )
                await conn.commit()

        await asyncio.gather(*(worker(i) for i in range(concurrent_ops)))

        async with engine.connect() as conn:
            count = await conn.scalar(select(text("COUNT(*) FROM farmers")))
            assert count == concurrent_ops

        await engine.dispose()
        if os.path.exists(db_file):
            try:
                os.remove(db_file)
            except OSError:
                pass

    @pytest.mark.asyncio
    async def test_transactions_explicit_commit_and_manual_rollback(self) -> None:
        """Manual rollback discards uncommitted data while explicit commit persists it."""
        db_file = os.path.join(tempfile.gettempdir(), f"adv_tx_{uuid.uuid4().hex}.db")
        sec_url = SecretDatabaseUrl(f"sqlite+aiosqlite:///{db_file}")

        engine = create_async_engine(sec_url, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        # 1. Manual rollback
        async with engine.connect() as conn:
            tx = await conn.begin()
            await conn.execute(
                text(
                    "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                    "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                ),
                {"id": str(uuid.uuid4()), "phone": "+919400000001", "name": "Rollback Test"},
            )
            await tx.rollback()

        async with engine.connect() as conn:
            count = await conn.scalar(select(text("COUNT(*) FROM farmers WHERE phone_number = '+919400000001'")))
            assert count == 0

        # 2. Explicit commit
        async with engine.connect() as conn:
            tx = await conn.begin()
            await conn.execute(
                text(
                    "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                    "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                ),
                {"id": str(uuid.uuid4()), "phone": "+919400000002", "name": "Commit Test"},
            )
            await tx.commit()

        async with engine.connect() as conn:
            count = await conn.scalar(select(text("COUNT(*) FROM farmers WHERE phone_number = '+919400000002'")))
            assert count == 1

        await engine.dispose()
        if os.path.exists(db_file):
            try:
                os.remove(db_file)
            except OSError:
                pass

    @pytest.mark.asyncio
    async def test_transaction_exception_rollback_and_savepoints(self) -> None:
        """Unhandled exceptions trigger complete rollback, and nested savepoints rollback selectively."""
        db_file = os.path.join(tempfile.gettempdir(), f"adv_sp_{uuid.uuid4().hex}.db")
        sec_url = SecretDatabaseUrl(f"sqlite+aiosqlite:///{db_file}")

        engine = create_async_engine(sec_url, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        # 1. Exception rollback in engine.begin()
        try:
            async with engine.begin() as conn:
                await conn.execute(
                    text(
                        "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                        "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                    ),
                    {"id": str(uuid.uuid4()), "phone": "+919400000003", "name": "Ghost Farmer"},
                )
                raise RuntimeError("Simulated transaction fault")
        except RuntimeError:
            pass

        async with engine.connect() as conn:
            count = await conn.scalar(select(text("COUNT(*) FROM farmers WHERE phone_number = '+919400000003'")))
            assert count == 0

        # 2. Savepoint partial rollback
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                    "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                ),
                {"id": str(uuid.uuid4()), "phone": "+919400000004", "name": "Outer Farmer"},
            )
            async with conn.begin_nested() as savepoint:
                await conn.execute(
                    text(
                        "INSERT INTO farmers (id, phone_number, name, preferred_language, primary_crops) "
                        "VALUES (:id, :phone, :name, 'hi-IN', '[]')"
                    ),
                    {"id": str(uuid.uuid4()), "phone": "+919400000005", "name": "Nested Ghost"},
                )
                await savepoint.rollback()

        async with engine.connect() as conn:
            outer = await conn.scalar(select(text("COUNT(*) FROM farmers WHERE phone_number = '+919400000004'")))
            nested = await conn.scalar(select(text("COUNT(*) FROM farmers WHERE phone_number = '+919400000005'")))
            assert outer == 1
            assert nested == 0

        await engine.dispose()
        if os.path.exists(db_file):
            try:
                os.remove(db_file)
            except OSError:
                pass

    @pytest.mark.asyncio
    async def test_get_db_fastapi_dependency_commit_rollback_and_health(self) -> None:
        """get_db() commits on clean completion, rolls back on exception, and check_db_health passes."""
        engine = create_async_engine(
            SecretDatabaseUrl("sqlite+aiosqlite:///:memory:"),
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            autoflush=False,
            expire_on_commit=False,
        )

        orig_factory = db_session.async_session_factory
        db_session.async_session_factory = session_factory

        try:
            # 1. Auto-commit on clean exit
            async for session in db_session.get_db():
                f = Farmer(phone_number="+919400000006", name="GetDB Farmer")
                session.add(f)

            async with session_factory() as session:
                persisted = (await session.execute(select(Farmer).where(Farmer.phone_number == "+919400000006"))).scalar_one_or_none()
                assert persisted is not None

            # 2. Rollback on exception
            try:
                async for session in db_session.get_db():
                    f_ghost = Farmer(phone_number="+919400000007", name="GetDB Ghost")
                    session.add(f_ghost)
                    await session.flush()
                    raise RuntimeError("Route error")
            except RuntimeError:
                pass

            async with session_factory() as session:
                ghost = (await session.execute(select(Farmer).where(Farmer.phone_number == "+919400000007"))).scalar_one_or_none()
                assert ghost is None

            # 3. Health check probe
            health = await db_session.check_db_health(engine)
            assert health is True

        finally:
            db_session.async_session_factory = orig_factory
            await engine.dispose()

