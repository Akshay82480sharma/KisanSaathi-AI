"""Unit tests for KisanSaathi-AI Core Config, Security, Exceptions, and DB Session."""

import logging
from typing import AsyncGenerator
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import (
    AppException,
    AudioProcessingError,
    CredentialValidationError,
    ResourceNotFoundError,
    SafetyViolationException,
    ServiceException,
)
from app.core.security import (
    ZeroLeakageLogFilter,
    assert_zero_leakage,
    mask_secret_string,
)
from app.db.session import build_engine_kwargs, check_db_health


# ==============================================================================
# 1. Config & Credential Validation Tests
# ==============================================================================

def test_production_rejects_dummy_gnani_key() -> None:
    """Production mode must reject dummy Gnani API keys."""
    with pytest.raises(ValueError, match="GNANI_API_KEY must be a valid, live credential"):
        Settings(
            INTEGRITY_MODE="production",
            GNANI_API_KEY=SecretStr("YOUR_API_KEY_HERE"),
            GEMINI_API_KEY=SecretStr("valid_gemini_key_12345"),
            DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
        )


def test_production_rejects_dummy_gemini_key() -> None:
    """Production mode must reject dummy Gemini API keys."""
    with pytest.raises(ValueError, match="GEMINI_API_KEY must be a valid, live credential"):
        Settings(
            INTEGRITY_MODE="production",
            GNANI_API_KEY=SecretStr("valid_gnani_key_12345"),
            GEMINI_API_KEY=SecretStr("PLACEHOLDER"),
            DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
        )


def test_production_rejects_sqlite_database() -> None:
    """Production mode must forbid SQLite and enforce PostgreSQL."""
    with pytest.raises(ValueError, match="DATABASE_URL must be a PostgreSQL connection"):
        Settings(
            INTEGRITY_MODE="production",
            GNANI_API_KEY=SecretStr("valid_gnani_key_12345"),
            GEMINI_API_KEY=SecretStr("valid_gemini_key_12345"),
            DATABASE_URL="sqlite+aiosqlite:///./test.db",
        )


def test_development_allows_mock_fallback() -> None:
    """Development mode must permit mock fallback when credentials are empty."""
    settings = Settings(
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr(""),
        GEMINI_API_KEY=SecretStr(""),
    )
    assert settings.is_mock_allowed is True
    assert settings.is_gnani_configured is False
    assert settings.is_gemini_configured is False
    assert settings.is_production is False


def test_secret_str_repr_never_leaks() -> None:
    """SecretStr fields must never expose the raw secret in repr() or str()."""
    secret_val = "super_secret_gnani_token_9999"
    settings = Settings(
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr(secret_val),
    )
    assert secret_val not in repr(settings.GNANI_API_KEY)
    assert secret_val not in str(settings.GNANI_API_KEY)
    assert settings.GNANI_API_KEY.get_secret_value() == secret_val


def test_cors_origins_parsing() -> None:
    """CORS origins should parse comma-delimited strings and JSON arrays properly."""
    # Comma-separated string
    s1 = Settings(CORS_ORIGINS="http://foo.com, http://bar.com")
    assert s1.CORS_ORIGINS == ["http://foo.com", "http://bar.com"]

    # JSON array string
    s2 = Settings(CORS_ORIGINS='["http://alpha.com", "http://beta.com"]')
    assert s2.CORS_ORIGINS == ["http://alpha.com", "http://beta.com"]


def test_database_url_normalization() -> None:
    """Standard postgresql:// scheme should be automatically normalized to asyncpg."""
    s = Settings(
        DATABASE_URL="postgresql://user:pass@localhost:5432/kisan",
        INTEGRITY_MODE="development",
    )
    assert s.DATABASE_URL == "postgresql+asyncpg://user:pass@localhost:5432/kisan"


def test_get_masked_secret() -> None:
    """Masked secret helper returns partial redacted strings safely."""
    s = Settings(
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr("gn_1234567890abcdef"),
    )
    masked = s.get_masked_secret("GNANI_API_KEY")
    assert masked.startswith("gn_1")
    assert masked.endswith("cdef")
    assert "1234567890" not in masked

    empty_s = Settings(INTEGRITY_MODE="development", GNANI_API_KEY=SecretStr(""))
    assert "NOT CONFIGURED" in empty_s.get_masked_secret("GNANI_API_KEY")


# ==============================================================================
# 2. Security Layer Tests
# ==============================================================================

def test_mask_secret_string() -> None:
    """Test string masking utility function."""
    assert mask_secret_string("") == "[EMPTY]"
    assert mask_secret_string("short") == "********"
    assert mask_secret_string("abcdefghijklmn", 3, 3) == "abc****lmn"


def test_zero_leakage_log_filter() -> None:
    """Log filter must redact known active secrets and sensitive regex patterns."""
    raw_secret = "secret_gnani_key_xyz987"
    log_filter = ZeroLeakageLogFilter(secrets_to_redact=[raw_secret])

    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg=f"Attempting connection with {raw_secret} on host",
        args=(),
        exc_info=None,
    )
    log_filter.filter(record)
    assert raw_secret not in record.msg
    assert ("***REDACTED***" in record.msg or "[REDACTED_SECRET]" in record.msg)


def test_assert_zero_leakage_clean() -> None:
    """assert_zero_leakage should pass when no secrets or blocked headers exist."""
    data = {
        "status": "success",
        "response": "यह एक सुरक्षित संदेश है",
        "nested": {"items": [1, 2, 3]},
    }
    assert_zero_leakage(data, registered_secrets=["secret_token_123456"])


def test_assert_zero_leakage_detects_secret() -> None:
    """assert_zero_leakage should raise AssertionError if secret is present in data."""
    secret = "leak_token_abcdef123"
    data = {"result": f"Error: {secret} was invalid"}
    with pytest.raises(AssertionError, match="CRITICAL ZERO-LEAKAGE FAILURE"):
        assert_zero_leakage(data, registered_secrets=[secret])


def test_assert_zero_leakage_detects_blocked_header() -> None:
    """assert_zero_leakage should raise AssertionError if blocked header key is present."""
    headers = {"Content-Type": "application/json", "Authorization": "Bearer token"}
    with pytest.raises(AssertionError, match="Prohibited header key 'Authorization'"):
        assert_zero_leakage(headers, registered_secrets=[])


# ==============================================================================
# 3. Exceptions Tests
# ==============================================================================

def test_app_exception_defaults() -> None:
    """AppException should maintain status_code, error_code, and details."""
    exc = AppException("Bad request input", status_code=400, error_code="INVALID_INPUT")
    assert exc.message == "Bad request input"
    assert exc.status_code == 400
    assert exc.error_code == "INVALID_INPUT"
    assert exc.details == {}


def test_service_exception() -> None:
    """ServiceException constructs standardized error code and provider details."""
    exc = ServiceException(provider="gnani_stt", message="STT timeout", status_code=504, retryable=True)
    assert exc.status_code == 504
    assert exc.error_code == "GNANI_STT_SERVICE_ERROR"
    assert exc.details["provider"] == "gnani_stt"
    assert exc.details["retryable"] is True


def test_safety_violation_exception() -> None:
    """SafetyViolationException records blocked chemicals and emergency helpline."""
    exc = SafetyViolationException(
        message="Banned substance detected",
        blocked_chemicals=["Endosulfan"],
        escalated=True,
    )
    assert exc.status_code == 400
    assert exc.error_code == "SAFETY_VIOLATION"
    assert "Endosulfan" in exc.details["blocked_chemicals"]
    assert exc.details["escalated"] is True
    assert "1800-180-1551" in exc.details["emergency_contact"]


def test_resource_not_found_error() -> None:
    """ResourceNotFoundError records resource type and missing identifier."""
    exc = ResourceNotFoundError(resource_type="Farmer", resource_id="uuid-1234")
    assert exc.status_code == 404
    assert exc.error_code == "RESOURCE_NOT_FOUND"
    assert exc.details["resource_type"] == "Farmer"
    assert exc.details["resource_id"] == "uuid-1234"


# ==============================================================================
# 4. DB Engine & Helper Tests
# ==============================================================================

def test_build_engine_kwargs_sqlite() -> None:
    """SQLite engine kwargs should disable check_same_thread."""
    kwargs = build_engine_kwargs("sqlite+aiosqlite:///./test.db")
    assert kwargs["connect_args"]["check_same_thread"] is False


@pytest.mark.asyncio
async def test_check_db_health(test_engine) -> None:
    """check_db_health should return True on active test engine."""
    healthy = await check_db_health(test_engine)
    assert healthy is True


@pytest.mark.asyncio
async def test_get_db_commit_and_rollback(monkeypatch, test_engine) -> None:
    """get_db dependency commits on normal exit and rolls back on exception."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
    import app.db.session as db_session
    from app.db.models import Farmer

    custom_session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(db_session, "async_session_factory", custom_session_factory)

    # 1. Successful commit
    async for session in db_session.get_db():
        f = Farmer(phone_number="+918888888888", name="कमिट किसान")
        session.add(f)

    # Verify committed
    async with custom_session_factory() as session:
        res = await session.execute(select(Farmer).where(Farmer.phone_number == "+918888888888"))
        assert res.scalar_one_or_none() is not None

    # 2. Rollback on exception
    with pytest.raises(RuntimeError, match="Forced error"):
        async for session in db_session.get_db():
            f = Farmer(phone_number="+917777777777", name="रोलबैक किसान")
            session.add(f)
            raise RuntimeError("Forced error")

    # Verify rolled back
    async with custom_session_factory() as session:
        res = await session.execute(select(Farmer).where(Farmer.phone_number == "+917777777777"))
        assert res.scalar_one_or_none() is None

