"""Adversarial Security and Credential Isolation Test Suite for Milestone M1.

Empirically and adversarially challenges:
1. Dummy API key fail-fast rejection when INTEGRITY_MODE=production (e.g. "YOUR_API_KEY_HERE", "sk-xxx", "").
2. Header injection and sensitive header stripping (X-API-Key-ID, Authorization, x-api-key, etc.).
3. Exception simulation: verify whether custom, domain, or unhandled exceptions leak SecretStr values.
4. Log scrubbing: verify whether sensitive credentials written to logger are masked and never emitted in plaintext.
"""

import io
import logging
from typing import AsyncGenerator
import httpx
from pydantic import SecretStr
import pytest
from starlette.responses import JSONResponse, Response

from app.core.config import Settings, is_dummy_value
from app.core.exceptions import (
    AppException,
    CredentialValidationError,
    ServiceException,
)
from app.core.security import (
    BLOCKED_RESPONSE_HEADERS,
    HeaderSanitizationMiddleware,
    ZeroLeakageLogFilter,
    assert_zero_leakage,
    mask_secret_string,
)
from app.main import create_app


# ==============================================================================
# 1. Dummy API Key Rejection in Production Mode
# ==============================================================================

class TestDummyKeyRejection:
    """Stress-test dummy API key detection in production mode."""

    def test_production_rejects_empty_and_whitespace_keys(self) -> None:
        """Production mode must reject empty strings and whitespace-only credentials."""
        # Empty string
        with pytest.raises(ValueError, match="GNANI_API_KEY must be a valid, live credential"):
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr(""),
                GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )

        # Whitespace string
        with pytest.raises(ValueError, match="GEMINI_API_KEY must be a valid, live credential"):
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr("valid-gnani-api-key-12345"),
                GEMINI_API_KEY=SecretStr("   "),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )

    def test_production_rejects_known_placeholder_patterns(self) -> None:
        """Production mode must reject canonical placeholders (YOUR_API_KEY_HERE, PLACEHOLDER, etc.)."""
        for dummy in ["YOUR_API_KEY_HERE", "YOUR_GEMINI_KEY_HERE", "PLACEHOLDER", "DUMMY", "TEST", "CHANGEME", "XXX", "TODO"]:
            with pytest.raises(ValueError, match="GNANI_API_KEY must be a valid, live credential"):
                Settings(
                    INTEGRITY_MODE="production",
                    GNANI_API_KEY=SecretStr(dummy),
                    GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
                    DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
                )

    def test_production_rejects_sk_xxx_dummy_key(self) -> None:
        """Adversarial Test: 'sk-xxx' dummy key format MUST be rejected when INTEGRITY_MODE=production."""
        with pytest.raises(ValueError, match="GNANI_API_KEY must be a valid, live credential"):
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr("sk-xxx"),
                GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKey33CharsLong1234"),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )

    def test_production_rejects_sk_xxx_gemini_dummy_key(self) -> None:
        """Adversarial Test: 'sk-xxx' dummy key for Gemini MUST be rejected when INTEGRITY_MODE=production."""
        with pytest.raises(ValueError, match="GEMINI_API_KEY must be a valid, live credential"):
            Settings(
                INTEGRITY_MODE="production",
                GNANI_API_KEY=SecretStr("valid-gnani-key-12345678"),
                GEMINI_API_KEY=SecretStr("sk-xxx"),
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
            )

    def test_production_rejects_common_dummy_variants(self) -> None:
        """Adversarial Test: Common placeholder variants like 'sk-dummy', 'dummy-key', 'none', 'null'."""
        variants = ["sk-dummy", "dummy-key", "none", "null", "sk-test-1234"]
        for variant in variants:
            assert is_dummy_value(variant) is True, f"Placeholder variant '{variant}' was NOT detected as a dummy value!"


# ==============================================================================
# 2. Header Injection and Prohibited Header Stripping
# ==============================================================================

class TestHeaderSanitizationAndInjection:
    """Stress-test header stripping, header injection, and casing resistance."""

    @pytest.mark.asyncio
    async def test_endpoint_returning_blocked_headers_are_stripped(self) -> None:
        """Verify that HeaderSanitizationMiddleware strips all prohibited headers."""
        app = create_app()

        @app.get("/_test/leak-headers")
        async def _leak_headers() -> Response:
            res = JSONResponse(content={"status": "ok"})
            res.headers["X-API-Key-ID"] = "stolen-gnani-key-123"
            res.headers["x-api-key"] = "stolen-key-456"
            res.headers["X-Goog-Api-Key"] = "AIzaSyStolenGeminiKey123"
            res.headers["Authorization"] = "Bearer stolen-bearer-token"
            res.headers["Server"] = "Exposed-Server/1.0"
            res.headers["X-Powered-By"] = "Python-FastAPI"
            res.headers["Proxy-Authorization"] = "Basic dXNlcjpwYXNz"
            res.headers["Set-Cookie"] = "session=stolen_session_cookie"
            # And an allowed header:
            res.headers["X-Transcript"] = "safe-transcript"
            return res

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_test/leak-headers")
            assert res.status_code == 200

            # Prohibited headers must be completely stripped
            for header in BLOCKED_RESPONSE_HEADERS:
                assert header not in res.headers, f"Prohibited header '{header}' leaked in response headers!"

            # Case variations of prohibited headers must also not be present
            assert "X-API-Key-ID" not in res.headers
            assert "Authorization" not in res.headers
            assert "Server" not in res.headers

            # Permitted headers must survive
            assert "x-transcript" in res.headers
            assert res.headers["x-transcript"] == "safe-transcript"

            # OWASP defensive headers must be injected
            assert res.headers.get("x-content-type-options") == "nosniff"
            assert res.headers.get("x-frame-options") == "DENY"
            assert res.headers.get("x-xss-protection") == "1; mode=block"

    @pytest.mark.asyncio
    async def test_header_injection_attempt_from_client_request(self) -> None:
        """Verify that client cannot inject X-API-Key-ID or Authorization to echo in responses."""
        app = create_app()

        transport = httpx.ASGITransport(app=app)
        client_headers = {
            "X-API-Key-ID": "injected-client-key-id",
            "Authorization": "Bearer injected-token",
            "X-Goog-Api-Key": "AIzaSyInjectedKey",
            "Custom-Attacker-Header": "attacker-value",
        }
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/health", headers=client_headers)
            assert res.status_code == 200

            # Verify response headers do NOT echo prohibited headers
            assert "x-api-key-id" not in res.headers
            assert "authorization" not in res.headers
            assert "x-goog-api-key" not in res.headers

            # Verify response body does not reflect injected secrets
            res_text = res.text
            assert "injected-client-key-id" not in res_text
            assert "injected-token" not in res_text
            assert "AIzaSyInjectedKey" not in res_text

    @pytest.mark.asyncio
    async def test_header_value_secret_leakage_adversarial_check(self) -> None:
        """Adversarial Test: What if a secret is attached as the value of an unblocked custom header?"""
        app = create_app()
        secret_token = "secret_active_gnani_token_9999"

        @app.get("/_test/leak-in-custom-header")
        async def _leak_custom() -> Response:
            res = JSONResponse(content={"status": "ok"})
            # Attempt to leak secret inside an unblocked header name
            res.headers["X-Custom-Auth"] = secret_token
            return res

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_test/leak-in-custom-header")
            # The secret was attached to an unblocked header name.
            # Does the middleware check header values for secrets?
            header_val = res.headers.get("x-custom-auth", "")
            # We document whether unblocked header values leak secrets
            assert secret_token not in header_val, (
                "VULNERABILITY: HeaderSanitizationMiddleware only checks header names, "
                f"allowing raw secret leakage in unblocked header values: '{header_val}'"
            )


# ==============================================================================
# 3. Exception Simulation and SecretStr Leakage
# ==============================================================================

class TestExceptionSimulationAndSecretLeakage:
    """Stress-test exception handling to ensure SecretStr values are never returned to clients."""

    @pytest.mark.asyncio
    async def test_unhandled_500_exception_never_leaks_secret(self) -> None:
        """Unhandled exceptions must return generic 500 without leaking secret strings."""
        app = create_app()
        secret_key = "secret_gemini_api_key_sensitive_999"

        @app.get("/_test/unhandled-crash")
        async def _unhandled_crash():
            raise RuntimeError(f"Connection failed using credentials: {secret_key}")

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_test/unhandled-crash")
            assert res.status_code == 500
            data = res.json()
            assert data["error"]["code"] == "INTERNAL_SERVER_ERROR"
            assert secret_key not in res.text
            assert_zero_leakage(data, [secret_key])

    @pytest.mark.asyncio
    async def test_app_exception_message_must_not_leak_secret(self) -> None:
        """Adversarial Test: If an AppException or ServiceException contains a secret, does it leak?"""
        app = create_app()
        secret_key = "secret_gnani_stt_token_xyz888"

        @app.get("/_test/service-error-with-secret")
        async def _service_error():
            # Developer inadvertently puts secret into exception message or details
            raise ServiceException(
                provider="gnani_stt",
                message=f"STT upstream rejected authentication key: {secret_key}",
                details={"provided_key": secret_key, "retryable": False},
                status_code=502,
            )

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_test/service-error-with-secret")
            assert res.status_code == 502
            data = res.json()
            # Check if secret leaked to client in error message or details
            assert secret_key not in res.text, (
                f"CRITICAL VULNERABILITY: AppException leaked raw secret in response body: {res.text}"
            )
            assert_zero_leakage(data, [secret_key])

    @pytest.mark.asyncio
    async def test_credential_validation_error_must_not_leak_secret(self) -> None:
        """Adversarial Test: CredentialValidationError must sanitize secret in response."""
        app = create_app()
        raw_key = "AIzaSyLeakedSecretKey1234567890123456"

        @app.get("/_test/credential-error")
        async def _credential_error():
            raise CredentialValidationError(f"Invalid live key provided: {raw_key}")

        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/_test/credential-error")
            assert res.status_code == 500
            assert raw_key not in res.text, (
                f"CRITICAL VULNERABILITY: CredentialValidationError leaked raw key: {res.text}"
            )

    @pytest.mark.asyncio
    async def test_validation_error_does_not_leak_sensitive_payload_data(self) -> None:
        """RequestValidationError on endpoint should not echo sensitive input fields in clean_errors."""
        app = create_app()
        secret_value = "secret_password_token_value_777"

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # Send invalid latitude with secret in query
            res = await client.post(
                "/api/v1/chat",
                json={
                    "query": f"Farmer query with {secret_value}",
                    "latitude": "not-a-number",  # Trigger 422
                },
            )
            assert res.status_code == 422
            data = res.json()
            assert data["error"]["code"] == "VALIDATION_ERROR"
            # Verify clean_errors structure does not leak input
            errors_str = str(data["error"]["details"])
            assert secret_value not in errors_str


# ==============================================================================
# 4. Log Scrubbing Verification
# ==============================================================================

class TestLogScrubbing:
    """Stress-test logger redaction for active secrets and regex patterns."""

    def test_log_filter_redacts_active_secret_in_message(self) -> None:
        """Known active secret in log message must be redacted."""
        secret = "super_secret_gnani_credential_12345"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[secret])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"Calling Gnani STT API with key {secret} on endpoint",
            args=(),
            exc_info=None,
        )
        log_filter.filter(record)
        assert secret not in record.msg
        assert ("[REDACTED_SECRET]" in record.msg or "***REDACTED***" in record.msg)

    def test_log_filter_redacts_active_secret_in_args(self) -> None:
        """Active secret passed as logger format argument must be redacted."""
        secret = "super_secret_gemini_credential_67890"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[secret])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Gemini initialization failed with key: %s",
            args=(secret,),
            exc_info=None,
        )
        log_filter.filter(record)
        for arg in record.args:
            assert secret not in str(arg)
            assert ("[REDACTED_SECRET]" in str(arg) or "***REDACTED***" in str(arg))

    def test_log_filter_redacts_gemini_key_regex(self) -> None:
        """Unregistered Google Gemini API key matching regex must be redacted."""
        gemini_key = "AIzaSyD987654321098765432109876543210"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"Gemini client initialized with API key {gemini_key}",
            args=(),
            exc_info=None,
        )
        log_filter.filter(record)
        assert gemini_key not in record.msg
        assert ("[REDACTED_CREDENTIAL]" in record.msg or "***REDACTED***" in record.msg)

    def test_log_filter_redacts_bearer_token_regex(self) -> None:
        """Bearer token in log record must be redacted by pattern."""
        bearer_token = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"HTTP Request Authorization: {bearer_token}",
            args=(),
            exc_info=None,
        )
        log_filter.filter(record)
        assert bearer_token not in record.msg

    def test_log_filter_redacts_database_uri_password(self) -> None:
        """Database connection URI credentials in log must be redacted."""
        db_uri = "postgresql+asyncpg://admin_user:super_secret_db_pass_999@localhost:5432/kisansaathi"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"Connecting to database engine at {db_uri}",
            args=(),
            exc_info=None,
        )
        log_filter.filter(record)
        assert "super_secret_db_pass_999" not in record.msg

    def test_log_scrubbing_redaction_format_adversarial(self) -> None:
        """Adversarial check: Does the log filter mask as '***REDACTED***'?"""
        secret = "secret_token_format_check_123"
        log_filter = ZeroLeakageLogFilter(secrets_to_redact=[secret])

        record = logging.LogRecord(
            name="kisansaathi",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"Checking format with {secret}",
            args=(),
            exc_info=None,
        )
        log_filter.filter(record)
        # Verify secret is not present
        assert secret not in record.msg
        # Check specific masking token
        assert "***REDACTED***" in record.msg, (
            f"Expected '***REDACTED***' masking format, but got: '{record.msg}'"
        )


# ==============================================================================
# 5. Additional Adversarial Vectors (OpenAPI, CORS, Zero-Leakage Edge Cases)
# ==============================================================================

class TestOpenAPISchemaAndCORSSecurity:
    """Stress-test OpenAPI docs and CORS isolation."""

    @pytest.mark.asyncio
    async def test_openapi_schema_does_not_expose_defaults_or_secrets(self) -> None:
        """Verify OpenAPI JSON does not contain live credential values."""
        app = create_app()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/openapi.json")
            assert res.status_code == 200
            data = res.json()
            assert "paths" in data
            # Check zero leakage of sensitive keys in openapi spec
            assert_zero_leakage(data, ["YOUR_API_KEY_HERE"])

    @pytest.mark.asyncio
    async def test_cors_untrusted_origin_rejection(self) -> None:
        """CORS preflight from untrusted origin must NOT be granted access-control-allow-origin."""
        app = create_app()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {
                "Origin": "http://malicious-attacker.com",
                "Access-Control-Request-Method": "POST",
            }
            res = await client.options("/api/v1/voice/chat", headers=headers)
            # Must not reflect untrusted origin
            allowed_origin = res.headers.get("access-control-allow-origin")
            assert allowed_origin != "http://malicious-attacker.com", (
                "VULNERABILITY: CORS wildcard or reflection permitted untrusted origin 'http://malicious-attacker.com'"
            )


class TestAssertZeroLeakageEdgeCases:
    """Adversarial stress-test for the assert_zero_leakage validation helper itself."""

    def test_assert_zero_leakage_case_insensitivity_blindspot(self) -> None:
        """Adversarial Test: Does assert_zero_leakage detect uppercase or case-altered secrets?"""
        secret = "secret_api_key_abc"
        # Secret in uppercase in response payload
        leaked_payload = {"error": "Authentication failed for SECRET_API_KEY_ABC"}
        with pytest.raises(AssertionError, match="CRITICAL ZERO-LEAKAGE FAILURE"):
            # If assert_zero_leakage is case-sensitive, this will fail to raise AssertionError!
            assert_zero_leakage(leaked_payload, [secret])

