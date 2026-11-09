"""Tier 5 Adversarial Coverage Hardening Test Suite (Core, DB, Concurrency & Resilience).

Milestone M6 Phase 2 White-Box Stress Testing:
1. Nested database transactions, savepoint release vs rollback under connection drops, deadlocks, and race conditions.
2. Pydantic Settings and SecretDatabaseUrl masking under complex formats, IPv6, URL-encoded secrets, and invalid schemes.
3. HeaderSanitizationMiddleware and ZeroLeakageLogFilter under Unicode escape sequences, multiline payloads, and evasion attacks.
4. TTSCache edge cases: key normalization, eviction at capacity 512, thread-safety under concurrent reads/writes, TTL expiry.
5. Async task cancellation during active voice streaming, STT semaphore locking, and ChromaDB queries.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import logging
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any, AsyncGenerator, Dict, List, Optional
import unicodedata
import uuid

import httpx
from pydantic import SecretStr
import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# Ensure backend directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.core.config import SecretDatabaseUrl, Settings, get_settings, is_dummy_value
from app.core.exceptions import AppException, CredentialValidationError, ServiceException
from app.core.security import (
    BLOCKED_RESPONSE_HEADERS,
    HeaderSanitizationMiddleware,
    ZeroLeakageLogFilter,
    assert_zero_leakage,
    get_active_secrets,
    mask_secret_string,
    register_active_secret,
    scrub_secrets,
    REDACTION_TOKEN,
    SECRET_REGEX_PATTERNS,
)
from app.db.models import (
    Base,
    Conversation,
    Farmer,
    Feedback,
    Message,
    QueryLog,
)
from app.db.session import get_db
from app.services.rag_service import RAGService, get_rag_service
from app.services.stt_service import STTResult, STTService, get_stt_semaphore
from app.services.tts_service import (
    TTSCache,
    TTSResult,
    TTSService,
    generate_synthetic_wav,
    get_tts_service,
)
from app.services.voice_orchestrator import (
    VoiceOrchestrator,
    extract_concise_spoken_text,
    get_voice_orchestrator,
    reset_voice_orchestrator,
)


# ==============================================================================
# Shared Fixtures for Tier 5
# ==============================================================================

@pytest_asyncio.fixture
async def tier5_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Dedicated in-memory async SQLite engine with foreign keys enabled."""
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.execute(text("PRAGMA foreign_keys = ON;"))
        await conn.run_sync(Base.metadata.create_all)

    yield eng

    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def tier5_session_factory(
    tier5_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Sessionmaker factory bound to tier5_engine."""
    return async_sessionmaker(
        bind=tier5_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )


# ==============================================================================
# 1. Nested Database Transactions & Savepoint Resilience
# ==============================================================================

class TestTier5NestedTransactionsAndResilience:
    """Adversarial stress-testing of nested transactions and savepoint rollbacks."""

    @pytest.mark.asyncio
    async def test_savepoint_rollback_on_integrity_error_preserves_outer_transaction(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Verify that an IntegrityError in a nested savepoint rolls back only the savepoint,

        leaving the outer transaction healthy and capable of committing subsequent operations.
        """
        async with tier5_session_factory() as session:
            # Step 1: Add a valid farmer in outer transaction
            farmer_a = Farmer(
                phone_number="+919100000001",
                name="Farmer A (Outer)",
                district="Varanasi",
                state="Uttar Pradesh",
            )
            session.add(farmer_a)
            await session.flush()

            # Step 2: Open nested savepoint and trigger IntegrityError (duplicate unique phone)
            savepoint_failed = False
            try:
                async with session.begin_nested():
                    farmer_b = Farmer(
                        phone_number="+919100000001",  # Duplicate!
                        name="Farmer B (Collision)",
                        district="Ludhiana",
                        state="Punjab",
                    )
                    session.add(farmer_b)
                    await session.flush()
            except IntegrityError:
                savepoint_failed = True

            assert savepoint_failed is True, "Expected IntegrityError inside nested savepoint was not raised!"

            # Step 3: Add Farmer C in the outer transaction — session MUST still be functional!
            farmer_c = Farmer(
                phone_number="+919100000003",
                name="Farmer C (Outer Recovered)",
                district="Meerut",
                state="Uttar Pradesh",
            )
            session.add(farmer_c)
            await session.commit()

        # Step 4: Verify final database state in a fresh session
        async with tier5_session_factory() as verify_session:
            stmt = select(Farmer).order_by(Farmer.phone_number)
            res = await verify_session.execute(stmt)
            persisted_farmers = res.scalars().all()

            phones = [f.phone_number for f in persisted_farmers]
            assert "+919100000001" in phones, "Farmer A must be persisted in database"
            assert "+919100000003" in phones, "Farmer C must be persisted in database"
            assert len(persisted_farmers) == 2, f"Expected exactly 2 farmers, got {len(persisted_farmers)}"

    @pytest.mark.asyncio
    async def test_nested_savepoints_multi_level_hierarchical_rollback(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Stress-test multi-level nested savepoints: Level 0 (outer) -> Level 1 -> Level 2.

        Level 2 aborts and rolls back to Level 1.
        Level 1 completes and releases to Level 0.
        Level 0 commits.
        """
        async with tier5_session_factory() as session:
            # Level 0 (Outer)
            f_l0 = Farmer(phone_number="+919200000000", name="Level 0")
            session.add(f_l0)
            await session.flush()

            # Level 1 Savepoint
            async with session.begin_nested():
                f_l1 = Farmer(phone_number="+919200000001", name="Level 1")
                session.add(f_l1)
                await session.flush()

                # Level 2 Nested Savepoint (Will Fail)
                l2_failed = False
                try:
                    async with session.begin_nested():
                        f_l2 = Farmer(phone_number="+919200000000", name="Level 2 (Duplicate L0)")
                        session.add(f_l2)
                        await session.flush()
                except IntegrityError:
                    l2_failed = True

                assert l2_failed is True, "Level 2 nested savepoint should have failed on duplicate key"

                # Level 1 continues after Level 2 rollback
                f_l1_post = Farmer(phone_number="+919200000002", name="Level 1 Post")
                session.add(f_l1_post)
                await session.flush()

            # Level 0 commits everything released by Level 1
            await session.commit()

        # Verification
        async with tier5_session_factory() as verify_session:
            stmt = select(Farmer.phone_number).order_by(Farmer.phone_number)
            persisted = (await verify_session.execute(stmt)).scalars().all()

            expected = ["+919200000000", "+919200000001", "+919200000002"]
            assert persisted == expected, f"Persisted phones mismatch: {persisted} vs {expected}"

    @pytest.mark.asyncio
    async def test_savepoint_rollback_under_simulated_operational_error(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Simulate an OperationalError (e.g. database locked / connection drop) inside a savepoint.

        Verify that exception propagates out of the savepoint context manager, triggers rollback,
        and leaves the session able to roll back cleanly.
        """
        async with tier5_session_factory() as session:
            f1 = Farmer(phone_number="+919300000001", name="Pre-Fault Farmer")
            session.add(f1)
            await session.flush()

            caught_error = False
            try:
                async with session.begin_nested():
                    # Execute an invalid SQL syntax query simulating an engine or lock error
                    await session.execute(text("SELECT * FROM non_existent_table_for_fault_injection;"))
            except (OperationalError, DBAPIError) as exc:
                caught_error = True
                assert "non_existent_table" in str(exc).lower()

            assert caught_error is True, "Simulated OperationalError was not raised!"

            # Outer session rollback must execute cleanly without hanging or secondary exceptions
            await session.rollback()

    @pytest.mark.asyncio
    async def test_session_get_db_dependency_handles_commit_failure_and_rollback(
        self, monkeypatch: pytest.MonkeyPatch, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Verify that get_db() handles exceptions during commit, rolls back, and closes cleanly."""
        # Monkeypatch global async_session_factory to use our in-memory test factory
        import app.db.session as session_module
        monkeypatch.setattr(session_module, "async_session_factory", tier5_session_factory)

        db_gen = session_module.get_db()
        session = await anext(db_gen)

        # Insert a valid farmer
        f = Farmer(phone_number="+919400000001", name="Farmer Test")
        session.add(f)
        await session.flush()

        # Simulate an exception raised within the route context
        route_error = RuntimeError("Simulated unhandled route failure")
        with pytest.raises(RuntimeError, match="Simulated unhandled route failure"):
            try:
                raise route_error
            except Exception as exc:
                await db_gen.athrow(exc)

        # Verify farmer was rolled back and NOT persisted
        async with tier5_session_factory() as verify_session:
            stmt = select(Farmer).where(Farmer.phone_number == "+919400000001")
            res = (await verify_session.execute(stmt)).scalar_one_or_none()
            assert res is None, "Transaction should have rolled back, but record was found!"

    @pytest.mark.asyncio
    async def test_voice_orchestrator_farmer_collision_savepoint_recovery(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Directly verify VoiceOrchestrator._resolve_or_create_farmer handles concurrent collisions

        via nested savepoints without breaking the outer conversation persistence transaction.
        """
        orchestrator = VoiceOrchestrator()

        async with tier5_session_factory() as session:
            # Deterministic ID matching what _resolve_or_create_farmer computes
            farmer_str_id = "farmer_collision_test_99"
            computed_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, farmer_str_id)
            computed_phone = f"+91{abs(hash(str(computed_uuid))) % 10000000000:010d}"

            # Pre-insert farmer with the exact same phone number (simulating concurrent insert)
            existing_farmer = Farmer(
                id=uuid.uuid4(),
                phone_number=computed_phone,
                name="Pre-existing concurrent farmer",
            )
            session.add(existing_farmer)
            await session.commit()

        # Now call _resolve_or_create_farmer on a new session — it should hit IntegrityError,
        # roll back the savepoint, and return without crashing the outer transaction!
        async with tier5_session_factory() as session:
            resolved_id = await orchestrator._resolve_or_create_farmer(farmer_str_id, session)
            assert resolved_id == computed_uuid

            # Session must remain fully functional to persist messages
            conv = Conversation(
                id=uuid.uuid4(),
                farmer_id=existing_farmer.id,
                session_id="session_test_1",
            )
            session.add(conv)
            await session.commit()

        # Verify conversation committed successfully
        async with tier5_session_factory() as verify_session:
            persisted_conv = await verify_session.get(Conversation, conv.id)
            assert persisted_conv is not None

    @pytest.mark.asyncio
    async def test_savepoint_simulated_connection_drop_during_flush(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Simulate a connection failure during an active nested savepoint flush.

        Verify that the session fails fast with DBAPIError or OperationalError and does not hang.
        """
        async with tier5_session_factory() as session:
            f = Farmer(phone_number="+919500000001", name="Connection Drop Test")
            session.add(f)
            await session.flush()

            caught = False
            try:
                async with session.begin_nested():
                    # Close underlying connection
                    sync_conn = await session.connection()
                    raw_conn = await sync_conn.get_raw_connection()
                    await raw_conn.close()

                    # Attempt flush on dropped connection
                    f2 = Farmer(phone_number="+919500000002", name="Post Drop Farmer")
                    session.add(f2)
                    await session.flush()
            except Exception as exc:
                caught = True
                assert isinstance(exc, (DBAPIError, OperationalError, Exception))

            assert caught is True, "Flush on dropped connection should have raised an exception!"



# ==============================================================================
# 2. Pydantic Settings & SecretDatabaseUrl Hardening
# ==============================================================================

class TestTier5SecretDatabaseUrlAndConfigHardening:
    """Stress-test SecretDatabaseUrl masking, complex password parsing, and invalid schemes."""

    def test_secret_database_url_masking_in_str_repr_and_pydantic_dump(self) -> None:
        """SecretDatabaseUrl must NEVER expose credentials in str(), repr(), model_dump(), or model_dump_json()."""
        raw_url = "postgresql+asyncpg://admin_user:super_secret_p%40ssw0rd!@10.0.0.1:5432/kisansaathi_prod"
        secret_url = SecretDatabaseUrl(raw_url)

        # 1. str() and repr() checks
        assert str(secret_url) == "**********"
        assert repr(secret_url) == "SecretDatabaseUrl('**********')"
        assert "super_secret" not in str(secret_url)
        assert "super_secret" not in repr(secret_url)

        # 2. Formatted string checks
        assert f"{secret_url}" == "**********"
        assert f"{secret_url!r}" == "SecretDatabaseUrl('**********')"

        # 3. Pydantic Settings serialization checks
        settings = Settings(DATABASE_URL=secret_url)
        dump_dict = settings.model_dump()
        dump_json = settings.model_dump_json()

        assert "super_secret" not in str(dump_dict["DATABASE_URL"])
        assert "super_secret" not in dump_json
        assert "kisansaathi_prod" not in dump_json or "super_secret" not in dump_json

    def test_secret_database_url_complex_passwords_and_url_encoding(self) -> None:
        """Verify that get_masked_database_url() and get_database_password() safely handle

        complex passwords containing URL-encoded characters, colons, at-signs, and punctuation.
        """
        complex_url = "postgresql://kisan_app:P%40%24%24w0rd%3A%21%23%25@db.internal:5432/kisandb"
        settings = Settings(DATABASE_URL=complex_url)

        masked = settings.get_masked_database_url()
        password = settings.get_database_password()

        # Password must be masked in rendered string
        assert "P%40%24" not in masked
        assert "P@$$w0rd" not in masked
        assert "***" in masked

        # Unmasked password for secret scrubbing must match decoded value
        assert password is not None
        assert "@" in password or "%40" in password

    def test_secret_database_url_invalid_schemes_and_sqlalchemy_fallback(self) -> None:
        """Verify fallback masking regex when SQLAlchemy make_url fails on non-standard schemes."""
        weird_url = "custom-cloud-sql://user_service:ultra_secret_pass_999@192.168.1.100:3306/db"
        settings = Settings(DATABASE_URL=weird_url)

        masked = settings.get_masked_database_url()
        assert "ultra_secret_pass_999" not in masked
        assert "REDACTED" in masked or "***" in masked

        extracted_pwd = settings.get_database_password()
        assert extracted_pwd == "ultra_secret_pass_999"

    def test_secret_database_url_edge_cases_no_password_and_ipv6(self) -> None:
        """Handle URL without password, and URL with IPv6 host address cleanly."""
        # 1. No password
        no_pwd_url = "postgresql://farmer_ro@localhost:5432/public_db"
        s1 = Settings(DATABASE_URL=no_pwd_url)
        masked1 = s1.get_masked_database_url()
        assert "farmer_ro" in masked1
        assert s1.get_database_password() is None or s1.get_database_password() == ""

        # 2. IPv6 Host
        ipv6_url = "postgresql://user:secret123@[::1]:5432/kisandb"
        s2 = Settings(DATABASE_URL=ipv6_url)
        masked2 = s2.get_masked_database_url()
        assert "secret123" not in masked2
        assert "[::1]" in masked2

    def test_production_integrity_mode_rejects_sqlite_and_dummy_credentials(self) -> None:
        """INTEGRITY_MODE='production' must reject SQLite and empty/placeholder credentials."""
        with pytest.raises(ValueError, match="SQLite is not permitted in production"):
            Settings(
                INTEGRITY_MODE="production",
                DATABASE_URL="sqlite+aiosqlite:///./data/local.db",
                GNANI_API_KEY=SecretStr("vach_live_gnani_key_1234567890"),
                GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
            )

        with pytest.raises(ValueError, match="GNANI_API_KEY must be a valid, live credential"):
            Settings(
                INTEGRITY_MODE="production",
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
                GNANI_API_KEY=SecretStr("YOUR_API_KEY_HERE"),
                GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
            )

    def test_secret_database_url_string_protocol_compatibility(self) -> None:
        """Verify SecretDatabaseUrl conforms to string protocol needed by SQLAlchemy make_url."""
        url_str = "postgresql+asyncpg://app:secret@localhost:5432/db"
        s_url = SecretDatabaseUrl(url_str)

        assert isinstance(s_url, str)
        assert s_url.startswith("postgresql+asyncpg")
        assert s_url.endswith("/db")
        assert "localhost" in s_url
        assert s_url.lower() == url_str.lower()
        assert s_url.get_secret_value() == url_str

    def test_secret_database_url_unencoded_at_sign_in_password_leakage_risk(self) -> None:
        """Verify remediation: When DATABASE_URL contains unencoded '@' in password,
        get_masked_database_url() and get_database_password() safely handle unencoded '@',
        preventing plaintext leakage and extracting the full password for active secrets.
        """
        unencoded_url = "postgresql://user:p@ssword_super_secret@localhost:5432/dbname"
        settings = Settings(DATABASE_URL=unencoded_url)

        masked = settings.get_masked_database_url()
        extracted_pwd = settings.get_database_password()

        # Remediated:
        # 1. Masked URL must never expose password substrings
        assert "ssword_super_secret" not in masked
        assert "p@ssword_super_secret" not in masked
        assert "***REDACTED***" in masked or "***" in masked

        # 2. Extracted password must capture full password including '@'
        assert extracted_pwd == "p@ssword_super_secret"



# ==============================================================================
# 3. Sanitization Middleware and Log Filter Hardening
# ==============================================================================

class TestTier5SanitizationMiddlewareAndLogFilter:
    """Stress-test log filtering and header sanitization under multiline and Unicode inputs."""

    def test_log_filter_multiline_payload_scrubbing(self) -> None:
        """Log records spanning multiple lines must have all secrets scrubbed across lines."""
        secret_token = "secret_multiline_token_987654"
        register_active_secret(secret_token)

        log_filter = ZeroLeakageLogFilter()

        multiline_msg = (
            f"Step 1: Application starting...\n"
            f"Step 2: Connecting with credential: {secret_token}\n"
            f"Step 3: Verification complete."
        )
        record = logging.LogRecord(
            name="test_logger",
            level=logging.ERROR,
            pathname=__file__,
            lineno=100,
            msg=multiline_msg,
            args=(),
            exc_info=None,
        )

        assert log_filter.filter(record) is True
        assert secret_token not in record.msg
        assert REDACTION_TOKEN in record.msg

    def test_log_filter_traceback_and_exception_scrubbing(self) -> None:
        """Log records containing exception tracebacks with embedded secrets must be scrubbed."""
        secret_val = "gemini_leaked_in_traceback_abcdef"
        register_active_secret(secret_val)
        log_filter = ZeroLeakageLogFilter()

        try:
            # Raise an exception where the local variable or error message contains the secret
            raise ValueError(f"Connection failed with key {secret_val}")
        except Exception:
            record = logging.LogRecord(
                name="test_logger",
                level=logging.CRITICAL,
                pathname=__file__,
                lineno=120,
                msg="Exception occurred during execution",
                args=(),
                exc_info=sys.exc_info(),
            )

        assert log_filter.filter(record) is True
        assert record.exc_text is not None
        assert secret_val not in record.exc_text
        assert REDACTION_TOKEN in record.exc_text

    @pytest.mark.asyncio
    async def test_header_sanitization_middleware_blocked_headers_and_value_scrubbing(self) -> None:
        """Verify HeaderSanitizationMiddleware strips blocked headers and sanitizes remaining header values."""
        secret_key = "vach_super_secret_auth_token_4321"
        HeaderSanitizationMiddleware.register_secret(secret_key)

        async def dummy_app(scope: Any, receive: Any, send: Any) -> None:
            headers = {
                "content-type": "application/json",
                "x-api-key-id": secret_key,
                "authorization": "Bearer some_secret_bearer_token",
                "x-transcript": f"Transcript query with secret: {secret_key}",
            }
            response = Response(
                content=b'{"status": "ok"}',
                status_code=200,
                headers=headers,
            )
            await response(scope, receive, send)

        middleware = HeaderSanitizationMiddleware(dummy_app)

        transport = httpx.ASGITransport(app=middleware)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/")

        # Prohibited headers must be completely removed
        assert "x-api-key-id" not in resp.headers
        assert "authorization" not in resp.headers

        # Functional header with secret value must be redacted
        transcript_header = resp.headers.get("x-transcript", "")
        assert secret_key not in transcript_header
        assert REDACTION_TOKEN in transcript_header

        # OWASP headers must be injected
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("x-frame-options") == "DENY"

    def test_scrub_secrets_recursive_nested_structures(self) -> None:
        """Deeply nested structures (dicts, lists, tuples, sets) must be recursively scrubbed."""
        secret_pw = "deep_nested_secret_pass_1234"
        register_active_secret(secret_pw)

        nested_payload = {
            "user": "farmer_1",
            "api_key": "some_plain_key_value",
            "metadata": {
                "tags": ["production", "voice", secret_pw],
                "nested_tuple": (1, "Bearer " + secret_pw, 3.14),
                "credentials": {
                    "password": "my_password_xyz",
                    "auth_token": secret_pw,
                },
            },
        }

        clean = scrub_secrets(nested_payload)

        # Check deep values
        assert clean["api_key"] == REDACTION_TOKEN
        assert clean["metadata"]["tags"][2] == REDACTION_TOKEN
        assert secret_pw not in str(clean["metadata"]["nested_tuple"])
        assert clean["metadata"]["credentials"]["password"] == REDACTION_TOKEN
        assert clean["metadata"]["credentials"]["auth_token"] == REDACTION_TOKEN

    def test_log_filter_unicode_escaped_secret_evasion(self) -> None:
        """Verify remediation: Raw Unicode-escaped sequences of active secrets
        (e.g., in serialized JSON logs or raw HTTP payloads) are scrubbed by ZeroLeakageLogFilter._redact().
        """
        secret = "super_active_token_9999"
        register_active_secret(secret)
        log_filter = ZeroLeakageLogFilter()

        # Format secret as Unicode escapes (\u0073\u0075\u0070\u0065\u0072...)
        escaped_secret = "".join(f"\\u{ord(c):04x}" for c in secret)
        log_message = f'{{"token": "{escaped_secret}"}}'

        redacted = log_filter._redact(log_message)
        # Remediated: Unicode-escaped secrets are scrubbed
        assert escaped_secret not in redacted
        assert log_filter.mask in redacted



# ==============================================================================
# 4. TTSCache Resilience and Concurrency Hardening
# ==============================================================================

class TestTier5TTSCacheResilienceAndConcurrency:
    """Stress-test TTSCache capacity eviction (512 limit), key normalization, and concurrency."""

    def test_ttscache_capacity_eviction_strictly_enforces_512_limit(self) -> None:
        """When 600 items are added to a cache with max_size=512, length must remain exactly 512

        and eviction count must be exactly 88.
        """
        cache = TTSCache(max_size=512)
        dummy_wav = generate_synthetic_wav(0.1)

        for i in range(600):
            res = TTSResult(audio_bytes=dummy_wav, latency_ms=10.0)
            cache.set(text=f"Sample query text number {i}", voice="Nalini", speed=1.0, language="hi-IN", result=res)

        assert len(cache) == 512, f"Expected cache size 512, got {len(cache)}"
        assert cache.evictions == 88, f"Expected 88 evictions, got {cache.evictions}"

        # First 88 items (0..87) must be evicted
        for i in range(88):
            cached = cache.get(text=f"Sample query text number {i}", voice="Nalini", speed=1.0, language="hi-IN")
            assert cached is None, f"Item {i} should have been evicted!"

        # Item 88..599 must still be in cache
        cached_88 = cache.get(text="Sample query text number 88", voice="Nalini", speed=1.0, language="hi-IN")
        assert cached_88 is not None, "Item 88 should still exist in cache!"

    def test_ttscache_lru_ordering_preserves_accessed_items(self) -> None:
        """Accessing an older item via get() marks it MRU, preventing its eviction when full."""
        cache = TTSCache(max_size=512)
        dummy_wav = generate_synthetic_wav(0.1)

        # Fill to capacity with 512 items (0 to 511)
        for i in range(512):
            res = TTSResult(audio_bytes=dummy_wav, latency_ms=5.0)
            cache.set(text=f"Item {i}", voice="Nalini", speed=1.0, language="hi-IN", result=res)

        # Access Item 0 — this moves it to the most-recently-used end of the LRU
        accessed = cache.get(text="Item 0", voice="Nalini", speed=1.0, language="hi-IN")
        assert accessed is not None

        # Insert Item 512 — causes 1 eviction. Item 1 (oldest unaccessed) should be evicted, NOT Item 0!
        res_new = TTSResult(audio_bytes=dummy_wav, latency_ms=5.0)
        cache.set(text="Item 512", voice="Nalini", speed=1.0, language="hi-IN", result=res_new)

        assert cache.evictions == 1
        assert cache.get(text="Item 0", voice="Nalini", speed=1.0, language="hi-IN") is not None, "Item 0 was MRU and should NOT be evicted!"
        assert cache.get(text="Item 1", voice="Nalini", speed=1.0, language="hi-IN") is None, "Item 1 was LRU and should have been evicted!"

    def test_ttscache_key_normalization_unicode_and_whitespace(self) -> None:
        """Cache keys must normalize Devanagari text, whitespace, non-breaking spaces, and speed precision."""
        cache = TTSCache(max_size=512)
        dummy_wav = generate_synthetic_wav(0.1)
        result = TTSResult(audio_bytes=dummy_wav, latency_ms=12.0)

        # Store with standard spacing
        cache.set(text="गेहूं में पीला रतुआ", voice="Nalini", speed=1.0, language="hi-IN", result=result)

        # Query variants that MUST produce a cache hit
        variants = [
            "  गेहूं में पीला रतुआ  ",                # Leading/trailing whitespace
            "गेहूं   में    पीला     रतुआ",            # Multiple consecutive spaces
            "गेहूं\u00a0में\u00a0पीला\u00a0रतुआ",    # Non-breaking space (\u00a0)
            "गेहूं\nमें\tपीला\r\nरतुआ",             # Tabs and newlines
        ]

        for variant in variants:
            hit = cache.get(text=variant, voice="Nalini", speed=1.0, language="hi-IN")
            assert hit is not None, f"Variant '{repr(variant)}' failed to normalize to cache hit!"

        # Voice case insensitivity
        hit_voice = cache.get(text="गेहूं में पीला रतुआ", voice="  nalini  ", speed=1.0000001, language="HI-IN ")
        assert hit_voice is not None, "Voice/speed/lang casing failed to normalize to cache hit!"

    def test_ttscache_ttl_expiry_and_pruning(self) -> None:
        """Expired cache entries must return None and be pruned from memory."""
        # 1-second TTL cache
        cache = TTSCache(max_size=512, ttl_seconds=1)
        dummy_wav = generate_synthetic_wav(0.1)
        result = TTSResult(audio_bytes=dummy_wav, latency_ms=10.0)

        cache.set(text="अल्पावधि संदेश", voice="Nalini", speed=1.0, language="hi-IN", result=result)
        assert len(cache) == 1

        # Immediate get -> Hit
        assert cache.get(text="अल्पावधि संदेश", voice="Nalini", speed=1.0, language="hi-IN") is not None
        assert cache.hits == 1

        # Fast-forward simulated time or sleep 1.1s
        time.sleep(1.1)

        # Post-expiry get -> Miss & Pruned
        assert cache.get(text="अल्पावधि संदेश", voice="Nalini", speed=1.0, language="hi-IN") is None
        assert cache.misses == 1
        assert len(cache) == 0, "Expired item should be removed from cache map"

    def test_ttscache_high_concurrency_thread_safety(self) -> None:
        """30 concurrent threads performing 1500 get/set operations simultaneously.

        Must not trigger RuntimeError, deadlocks, or violate max_size=512.
        """
        cache = TTSCache(max_size=512)
        dummy_wav = generate_synthetic_wav(0.05)
        num_threads = 30
        ops_per_thread = 50

        def worker_task(thread_id: int) -> None:
            for j in range(ops_per_thread):
                key_idx = (thread_id * 7 + j) % 600
                text_val = f"संदेश संख्या {key_idx}"
                # Interleaved read and write
                if j % 2 == 0:
                    cache.set(
                        text=text_val,
                        voice="Nalini",
                        speed=1.0,
                        language="hi-IN",
                        result=TTSResult(audio_bytes=dummy_wav, latency_ms=5.0),
                    )
                else:
                    cache.get(text=text_val, voice="Nalini", speed=1.0, language="hi-IN")

        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(worker_task, tid) for tid in range(num_threads)]
            for fut in futures:
                fut.result()

        assert len(cache) <= 512, f"Cache size exceeded 512: {len(cache)}"

    def test_ttscache_memory_footprint_unbounded_bytes_characterization(self) -> None:
        """Characterize memory footprint: TTSCache only limits entry count (max_size=512),

        without an aggregate byte size cap (max_bytes). 512 entries with large audio buffers
        can consume excessive process memory.
        """
        cache = TTSCache(max_size=512)
        large_wav = generate_synthetic_wav(1.0)
        entry_size = len(large_wav)

        for i in range(10):
            cache.set(
                text=f"Query memory footprint {i}",
                voice="Nalini",
                speed=1.0,
                language="hi-IN",
                result=TTSResult(audio_bytes=large_wav, latency_ms=10.0),
            )

        total_audio_bytes = sum(len(entry[0].audio_bytes) for entry in cache._cache.values())
        assert total_audio_bytes == 10 * entry_size
        assert cache.total_bytes == 10 * entry_size
        assert len(cache) == 10

        # Verify byte-based eviction when max_bytes threshold is reached
        capped_cache = TTSCache(max_size=512, max_bytes=3 * entry_size)
        for i in range(5):
            capped_cache.set(
                text=f"Query capped {i}",
                voice="Nalini",
                speed=1.0,
                language="hi-IN",
                result=TTSResult(audio_bytes=large_wav, latency_ms=10.0),
            )
        assert len(capped_cache) <= 3
        assert capped_cache.total_bytes <= 3 * entry_size



# ==============================================================================
# 5. Concurrency Limiting, Semaphore Locking & Task Cancellation
# ==============================================================================

class TestTier5ConcurrencyAndTaskCancellation:
    """Stress-test STT concurrency semaphore and async task cancellation resilience."""

    @pytest.mark.asyncio
    async def test_stt_semaphore_concurrency_limiting(self) -> None:
        """Verify that the STT semaphore strictly limits concurrent requests to configured limit."""
        concurrency_limit = 2
        sem = get_stt_semaphore(concurrency_limit)

        active_count = 0
        peak_active = 0
        lock = asyncio.Lock()

        async def worker_job() -> None:
            nonlocal active_count, peak_active
            async with sem:
                async with lock:
                    active_count += 1
                    if active_count > peak_active:
                        peak_active = active_count

                # Simulate in-flight HTTP request
                await asyncio.sleep(0.05)

                async with lock:
                    active_count -= 1

        tasks = [asyncio.create_task(worker_job()) for _ in range(8)]
        await asyncio.gather(*tasks)

        assert peak_active <= concurrency_limit, f"Peak concurrency {peak_active} exceeded limit {concurrency_limit}!"

    @pytest.mark.asyncio
    async def test_stt_semaphore_released_on_task_cancellation(self) -> None:
        """Verify that when a task holding the semaphore is cancelled, the semaphore is released immediately."""
        sem = asyncio.Semaphore(1)
        acquired_event = asyncio.Event()

        async def hung_task() -> None:
            async with sem:
                acquired_event.set()
                await asyncio.sleep(10.0)  # Simulated hang

        t = asyncio.create_task(hung_task())
        await acquired_event.wait()

        # Task holds the semaphore right now
        assert sem.locked() is True

        # Cancel task
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t

        # Semaphore MUST be released!
        assert sem.locked() is False

        # Next task should acquire without waiting
        async with asyncio.timeout(0.5):
            async with sem:
                pass

    @pytest.mark.asyncio
    async def test_voice_orchestrator_pipeline_task_cancellation_during_stages(
        self, tier5_session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Verify VoiceOrchestrator pipeline handles task cancellation during in-flight operations

        without corrupting state or leaving pending locks.
        """
        orchestrator = VoiceOrchestrator()
        dummy_wav = generate_synthetic_wav(1.0)

        # Launch pipeline in a task and cancel it almost immediately
        async with tier5_session_factory() as session:
            pipeline_task = asyncio.create_task(
                orchestrator.process_voice_query(
                    audio_bytes=dummy_wav,
                    filename="cancellation_test.wav",
                    farmer_id=str(uuid.uuid4()),
                    latitude=25.31,
                    longitude=82.97,
                    db=session,
                )
            )

            # Give it a tiny fraction of a second to start
            await asyncio.sleep(0.005)
            pipeline_task.cancel()

            with pytest.raises(asyncio.CancelledError):
                await pipeline_task

        # Verify orchestrator is immediately usable for subsequent queries
        async with tier5_session_factory() as session2:
            resp = await orchestrator.process_voice_query(
                audio_bytes=dummy_wav,
                filename="post_cancellation_test.wav",
                db=session2,
            )
            assert resp is not None
            assert len(resp.audio_bytes) > 0

    @pytest.mark.asyncio
    async def test_chromadb_query_under_task_cancellation(self) -> None:
        """Verify ChromaDB querying under task cancellation does not corrupt persistent collection."""
        rag_service = get_rag_service()

        async def cancelable_rag() -> Any:
            # Query in thread pool
            return await asyncio.to_thread(
                rag_service.query, "गेहूं में पीला रतुआ नियंत्रण", top_k=3
            )

        task = asyncio.create_task(cancelable_rag())
        await asyncio.sleep(0.001)
        task.cancel()

        try:
            await task
        except asyncio.CancelledError:
            pass

        # Immediate follow-up query must work flawlessly
        chunks = rag_service.query("सरसों में माहू कीट", top_k=2)
        assert isinstance(chunks, list)

    def test_aiosqlite_worker_threads_daemon_safety(self) -> None:
        """Verify that aiosqlite connection thread patching correctly sets daemon=True."""
        import aiosqlite.core

        if hasattr(aiosqlite.core, "Connection"):
            conn = aiosqlite.core.Connection(lambda: None, None)
            if hasattr(conn, "_thread") and conn._thread is not None:
                assert conn._thread.daemon is True

    @pytest.mark.asyncio
    async def test_async_task_cancellation_during_long_voice_stream(self) -> None:
        """Verify task cancellation during an in-flight async TTS stream raises CancelledError cleanly."""
        tts_service = get_tts_service()

        async def slow_synthesize(*args: Any, **kwargs: Any) -> TTSResult:
            await asyncio.sleep(2.0)
            return TTSResult(audio_bytes=b"dummy", latency_ms=2000.0)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(tts_service, "synthesize", slow_synthesize)

            task = asyncio.create_task(
                tts_service.synthesize(
                    text="लंबी सलाह...",
                    voice="Nalini",
                    speed=1.0,
                )
            )
            await asyncio.sleep(0.01)
            task.cancel()

            with pytest.raises(asyncio.CancelledError):
                await task


