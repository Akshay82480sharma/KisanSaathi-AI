"""Unit and integration test suite for Gnani Prisma v2.5 STT Service.

Covers:
1. STTResult data model and latency_ms property alias
2. Audio pre-validation (empty, oversized, corrupted, duration <= 30s)
3. Offline development/test mock fallback transcription
4. Production fail-fast credential validation
5. Live HTTP mock transport integration (200, 400, 401, 429, 500, timeout, connect error)
6. Zero-leakage security validation
7. Async lifecycle management
"""

import io
import struct
import wave
import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import (
    AudioProcessingError,
    CredentialValidationError,
    ServiceException,
)
from app.core.security import assert_zero_leakage
from app.services.stt_service import (
    STTResult,
    STTService,
    get_stt_service,
    validate_audio_payload,
)


def make_pcm_wav(
    duration_seconds: float = 1.0,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    """Generate in-memory valid PCM WAV audio."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        num_frames = int(duration_seconds * sample_rate)
        wf.writeframes(struct.pack(f"<{num_frames * channels}h", *([0] * (num_frames * channels))))
    return buf.getvalue()


@pytest.fixture
def wav_1s() -> bytes:
    return make_pcm_wav(1.0)


@pytest.fixture
def wav_30s() -> bytes:
    return make_pcm_wav(30.0)


@pytest.fixture
def wav_35s() -> bytes:
    return make_pcm_wav(35.0)


@pytest.fixture
def dev_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr(""),
    )


@pytest.fixture
def live_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr("gnani_live_test_key_secret_12345"),
        GNANI_STT_URL="https://api.vachana.ai/stt/v3",
    )


# ==============================================================================
# 1. STTResult Data Model Tests
# ==============================================================================
def test_stt_result_fields_and_contract():
    res = STTResult(
        transcript="मेरी गेहूं की फसल में पीले धब्बे हैं",
        language="hi-IN",
        confidence=0.975,
        processing_time_ms=350.25,
        is_mock=False,
    )
    assert res.transcript == "मेरी गेहूं की फसल में पीले धब्बे हैं"
    assert res.language == "hi-IN"
    assert res.confidence == 0.975
    assert res.processing_time_ms == 350.25
    assert res.latency_ms == 350.25  # PROJECT.md contract alias
    assert res.is_mock is False

    d = res.to_dict()
    assert d["transcript"] == "मेरी गेहूं की फसल में पीले धब्बे हैं"
    assert d["confidence"] == 0.975
    assert d["processing_time_ms"] == 350.25
    assert d["latency_ms"] == 350.25
    assert d["is_mock"] is False


# ==============================================================================
# 2. Audio Validation Tests
# ==============================================================================
def test_validate_audio_empty_payload():
    with pytest.raises(AudioProcessingError) as exc_info:
        validate_audio_payload(b"")
    assert "empty" in exc_info.value.message.lower()
    assert exc_info.value.status_code == 400


def test_validate_audio_oversized_payload():
    oversized = b"\x00" * (10 * 1024 * 1024 + 10)
    with pytest.raises(AudioProcessingError) as exc_info:
        validate_audio_payload(oversized)
    assert "exceeds limit" in exc_info.value.message.lower()
    assert exc_info.value.status_code == 400


def test_validate_audio_corrupted_wav_header():
    corrupt = b"RIFF\x10\x00\x00\x00WAVEcorrupted_data_not_pcm"
    with pytest.raises(AudioProcessingError) as exc_info:
        validate_audio_payload(corrupt, filename="audio.wav")
    assert "corrupted or invalid" in exc_info.value.message.lower()
    assert exc_info.value.status_code == 400


def test_validate_audio_non_audio_garbage():
    garbage = b"JUST_SOME_ARBITRARY_TEXT_BYTES_NOT_AUDIO"
    with pytest.raises(AudioProcessingError) as exc_info:
        validate_audio_payload(garbage, filename="audio.wav")
    assert exc_info.value.status_code == 400


def test_validate_audio_duration_30s_allowed(wav_30s: bytes):
    fmt, duration = validate_audio_payload(wav_30s)
    assert fmt == "wav"
    assert duration is not None
    assert 29.9 <= duration <= 30.1


def test_validate_audio_duration_exceeded(wav_35s: bytes):
    with pytest.raises(AudioProcessingError) as exc_info:
        validate_audio_payload(wav_35s)
    assert "exceeds maximum allowed limit of 30.0 seconds" in exc_info.value.message
    assert exc_info.value.status_code == 400


def test_validate_audio_webm_format():
    webm_dummy = b"\x1a\x45\xdf\xa3" + b"\x00" * 100
    fmt, duration = validate_audio_payload(webm_dummy, filename="input.webm")
    assert fmt == "webm"


# ==============================================================================
# 3. Development / Mock Mode Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_stt_mock_transcribe_default(dev_settings: Settings, wav_1s: bytes):
    service = STTService(settings=dev_settings)
    res = await service.transcribe(wav_1s)

    assert res.is_mock is True
    assert isinstance(res.transcript, str)
    assert len(res.transcript) > 0
    assert res.language == "hi-IN"
    assert res.confidence >= 0.9
    assert res.latency_ms > 0


@pytest.mark.asyncio
async def test_stt_mock_transcribe_custom_language(dev_settings: Settings, wav_1s: bytes):
    service = STTService(settings=dev_settings)
    res = await service.transcribe(wav_1s, language_code="hi-IN,en-IN")

    assert res.is_mock is True
    assert res.language == "hi-IN,en-IN"


@pytest.mark.asyncio
async def test_stt_mock_transcribe_banned_substance_tag(dev_settings: Settings, wav_1s: bytes):
    service = STTService(settings=dev_settings)
    audio_with_banned = wav_1s + b"ENDOSULFAN_TAG"
    res = await service.transcribe(audio_with_banned)

    assert res.is_mock is True
    assert "एंडोसल्फान" in res.transcript or "Endosulfan" in res.transcript


# ==============================================================================
# 4. Production Fail-Fast Credential Verification
# ==============================================================================
@pytest.mark.asyncio
async def test_stt_production_mode_unconfigured_fails(wav_1s: bytes):
    prod_settings = Settings.model_construct(
        ENVIRONMENT="production",
        INTEGRITY_MODE="production",
        GNANI_API_KEY=SecretStr(""),
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
        GEMINI_API_KEY=SecretStr("gemini_live_key_9988"),
    )
    service = STTService(settings=prod_settings)

    with pytest.raises(CredentialValidationError) as exc_info:
        await service.transcribe(wav_1s)
    assert "GNANI_API_KEY is not configured" in exc_info.value.message


# ==============================================================================
# 5. Live HTTP Integration Tests (httpx.MockTransport)
# ==============================================================================
@pytest.mark.asyncio
async def test_live_transcribe_success(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("X-API-Key-ID") == "gnani_live_test_key_secret_12345"
        assert "multipart/form-data" in request.headers.get("content-type", "")
        return httpx.Response(
            200,
            json={
                "success": True,
                "transcript": "गेहूं में यूरिया कब डालें?",
                "detected_language_code": "hi-IN",
                "confidence": 0.985,
                "processing_time": 0.42,
            },
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    result = await service.transcribe(wav_1s)
    assert result.is_mock is False
    assert result.transcript == "गेहूं में यूरिया कब डालें?"
    assert result.language == "hi-IN"
    assert result.confidence == 0.985
    assert result.processing_time_ms == 420.0


@pytest.mark.asyncio
async def test_live_transcribe_401_unauthorized(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "Unauthorized key"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 502
    assert exc_info.value.details["retryable"] is False


@pytest.mark.asyncio
async def test_live_transcribe_400_bad_request(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="Invalid language code parameter")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_live_transcribe_429_rate_limited(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "Rate limit exceeded"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 503
    assert exc_info.value.details["retryable"] is True


@pytest.mark.asyncio
async def test_live_transcribe_500_server_error(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "Internal upstream error"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 502
    assert exc_info.value.details["retryable"] is True


@pytest.mark.asyncio
async def test_live_transcribe_timeout_handling(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("Upstream timeout")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 504
    assert exc_info.value.details["retryable"] is True


@pytest.mark.asyncio
async def test_live_transcribe_connect_error(live_settings: Settings, wav_1s: bytes):
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("DNS lookup failed")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = STTService(settings=live_settings, http_client=mock_client)

    with pytest.raises(ServiceException) as exc_info:
        await service.transcribe(wav_1s)
    assert exc_info.value.status_code == 502
    assert exc_info.value.details["retryable"] is True


# ==============================================================================
# 6. Zero-Leakage & Lifecycle
# ==============================================================================
@pytest.mark.asyncio
async def test_stt_zero_leakage_and_lifecycle(live_settings: Settings, wav_1s: bytes):
    async with STTService(settings=live_settings) as service:
        # Check that settings key does not leak in any string representation
        assert_zero_leakage(service.settings.GNANI_STT_URL)
        assert_zero_leakage(service.settings.GNANI_STT_MODEL)

    assert get_stt_service() is not None
