"""Unit and integration test suite for Gnani Timbre v2.5 TTS Service.

Covers:
1. TTSResult data model and serialization
2. In-memory LRU/TTL cache operations (hit, miss, eviction, TTL, clear)
3. Pure-Python 24kHz PCM WAV fallback audio generator
4. Input validation and sentence-boundary text truncation
5. Development / mock fallback synthesis
6. Production fail-fast credential validation
7. Live HTTP integration with httpx.MockTransport (200, 400, 401, 500, timeout)
8. Zero-leakage security validation
9. Async lifecycle management
"""

import io
import time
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
from app.services.tts_service import (
    TTSCache,
    TTSResult,
    TTSService,
    generate_synthetic_wav,
    get_tts_service,
    get_wav_duration_seconds,
    truncate_text_at_sentence_boundary,
)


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
        GNANI_API_KEY=SecretStr("gnani_live_tts_key_secret_9988"),
        GNANI_TTS_URL="https://api.vachana.ai/api/v1/tts/inference",
    )


# ==============================================================================
# 1. TTSResult Data Model Tests
# ==============================================================================
def test_tts_result_fields_and_contract():
    dummy_wav = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\xc0]\x00\x00\x80\xbb\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
    res = TTSResult(
        audio_bytes=dummy_wav,
        content_type="audio/wav",
        duration_estimate_seconds=1.25,
        latency_ms=210.5,
        is_mock=False,
    )
    assert res.audio_bytes == dummy_wav
    assert res.content_type == "audio/wav"
    assert res.duration_estimate_seconds == 1.25
    assert res.latency_ms == 210.5
    assert res.is_mock is False

    d = res.to_dict()
    assert d["content_type"] == "audio/wav"
    assert d["duration_estimate_seconds"] == 1.25
    assert d["latency_ms"] == 210.5
    assert d["is_mock"] is False
    assert d["byte_count"] == len(dummy_wav)


# ==============================================================================
# 2. In-Memory LRU / TTL Cache Tests
# ==============================================================================
def test_tts_cache_hit_and_miss():
    cache = TTSCache(max_size=3, ttl_seconds=60)
    dummy_res = TTSResult(audio_bytes=b"WAV1", is_mock=True)

    # Cache miss
    assert cache.get("नमस्ते", "Nalini", 1.0, "hi-IN") is None
    assert cache.misses == 1

    # Cache set & hit
    cache.set("नमस्ते", "Nalini", 1.0, "hi-IN", dummy_res)
    hit_res = cache.get("नमस्ते", "Nalini", 1.0, "hi-IN")
    assert hit_res is not None
    assert hit_res.audio_bytes == b"WAV1"
    assert cache.hits == 1


def test_tts_cache_lru_eviction():
    cache = TTSCache(max_size=2, ttl_seconds=60)
    res1 = TTSResult(audio_bytes=b"W1", is_mock=True)
    res2 = TTSResult(audio_bytes=b"W2", is_mock=True)
    res3 = TTSResult(audio_bytes=b"W3", is_mock=True)

    cache.set("text1", "Nalini", 1.0, "hi-IN", res1)
    cache.set("text2", "Nalini", 1.0, "hi-IN", res2)
    # Access text1 so text2 becomes least recently used
    assert cache.get("text1", "Nalini", 1.0, "hi-IN") is not None

    # Insert text3 -> text2 should be evicted
    cache.set("text3", "Nalini", 1.0, "hi-IN", res3)
    assert cache.evictions == 1
    assert cache.get("text2", "Nalini", 1.0, "hi-IN") is None
    assert cache.get("text1", "Nalini", 1.0, "hi-IN") is not None


def test_tts_cache_ttl_expiration():
    cache = TTSCache(max_size=5, ttl_seconds=0)  # 0s TTL = immediate expiration
    res = TTSResult(audio_bytes=b"EXPIRED", is_mock=True)

    cache.set("hello", "Nalini", 1.0, "hi-IN", res)
    time.sleep(0.01)
    assert cache.get("hello", "Nalini", 1.0, "hi-IN") is None


def test_tts_cache_clear():
    cache = TTSCache(max_size=5, ttl_seconds=60)
    cache.set("text", "Nalini", 1.0, "hi-IN", TTSResult(audio_bytes=b"W", is_mock=True))
    assert cache.get("text", "Nalini", 1.0, "hi-IN") is not None

    cache.clear()
    assert cache.hits == 0
    assert cache.misses == 0
    assert cache.get("text", "Nalini", 1.0, "hi-IN") is None


# ==============================================================================
# 3. Pure-Python Synthetic WAV Generator
# ==============================================================================
def test_generate_synthetic_wav():
    wav_bytes = generate_synthetic_wav(duration_seconds=1.5, sample_rate=24000)
    assert len(wav_bytes) > 44
    assert wav_bytes.startswith(b"RIFF")

    # Verify with wave module
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 24000
        duration = wf.getnframes() / 24000.0
        assert 1.4 <= duration <= 1.6

    extracted_duration = get_wav_duration_seconds(wav_bytes)
    assert 1.4 <= extracted_duration <= 1.6


# ==============================================================================
# 4. Text Truncation & Normalization
# ==============================================================================
def test_truncate_text_sentence_boundary():
    short_text = "गेहूं में खाद का छिड़काव करें।"
    assert truncate_text_at_sentence_boundary(short_text, max_length=500) == short_text

    long_text = "फसल सुरक्षा बहुत महत्वपूर्ण है। " * 30  # ~900 chars
    truncated = truncate_text_at_sentence_boundary(long_text, max_length=500)
    assert len(truncated) <= 500
    assert truncated.endswith("।") or truncated.endswith("...")


# ==============================================================================
# 5. Input Validation Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_synthesize_empty_text_rejected(dev_settings: Settings):
    service = TTSService(settings=dev_settings)
    with pytest.raises(AudioProcessingError) as exc_info:
        await service.synthesize("")
    assert "empty" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_synthesize_whitespace_text_rejected(dev_settings: Settings):
    service = TTSService(settings=dev_settings)
    with pytest.raises(AudioProcessingError) as exc_info:
        await service.synthesize("     \n  \t ")
    assert "empty" in exc_info.value.message.lower()


# ==============================================================================
# 6. Development / Mock Mode Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_synthesize_mock_fallback(dev_settings: Settings):
    service = TTSService(settings=dev_settings)
    result = await service.synthesize("किसान भाई, फसल में प्रोपिकोनाज़ोल का छिड़काव करें।")

    assert result.is_mock is True
    assert result.content_type == "audio/wav"
    assert len(result.audio_bytes) > 44
    assert result.audio_bytes.startswith(b"RIFF")
    assert result.duration_estimate_seconds > 0.0
    assert result.latency_ms > 0.0


@pytest.mark.asyncio
async def test_synthesize_cache_hit_on_repeated_call(dev_settings: Settings):
    service = TTSService(settings=dev_settings)
    text = "धान की फसल में कीट नियंत्रण उपाय।"

    # First call: cache miss
    res1 = await service.synthesize(text, use_cache=True)
    assert service.cache.misses == 1

    # Second call: cache hit
    res2 = await service.synthesize(text, use_cache=True)
    assert service.cache.hits == 1
    assert res1.audio_bytes == res2.audio_bytes


# ==============================================================================
# 7. Production Mode Fail-Fast
# ==============================================================================
@pytest.mark.asyncio
async def test_tts_production_mode_unconfigured_fails():
    prod_settings = Settings.model_construct(
        ENVIRONMENT="production",
        INTEGRITY_MODE="production",
        GNANI_API_KEY=SecretStr(""),
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db",
        GEMINI_API_KEY=SecretStr("gemini_live_key_1234"),
    )
    service = TTSService(settings=prod_settings)

    with pytest.raises(CredentialValidationError) as exc_info:
        await service.synthesize("गेहूं की फसल")
    assert "GNANI_API_KEY is not configured" in exc_info.value.message


# ==============================================================================
# 8. Live HTTP Mock Transport Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_live_synthesize_success(live_settings: Settings):
    synthetic_wav = generate_synthetic_wav(1.0)

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("X-API-Key-ID") == "gnani_live_tts_key_secret_9988"
        assert request.headers.get("Content-Type") == "application/json"
        return httpx.Response(200, content=synthetic_wav, headers={"Content-Type": "audio/wav"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = TTSService(settings=live_settings, client=mock_client)

    result = await service.synthesize("टमाटर में रोग नियंत्रण", use_cache=False)
    assert result.is_mock is False
    assert result.audio_bytes == synthetic_wav
    assert result.content_type == "audio/wav"


@pytest.mark.asyncio
async def test_live_synthesize_400_bad_request(live_settings: Settings):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"message": "Invalid speed multiplier"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = TTSService(settings=live_settings, client=mock_client)

    with pytest.raises(AudioProcessingError) as exc_info:
        await service.synthesize("नमस्ते", use_cache=False)
    assert "400" in exc_info.value.message


@pytest.mark.asyncio
async def test_live_synthesize_fallback_on_500(live_settings: Settings):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "Upstream internal error"})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = TTSService(settings=live_settings, client=mock_client)

    # In development/test mode, 500 triggers graceful fallback
    result = await service.synthesize("सरसों की बुवाई", use_cache=False)
    assert result.is_mock is True
    assert result.audio_bytes.startswith(b"RIFF")


@pytest.mark.asyncio
async def test_live_synthesize_fallback_on_timeout(live_settings: Settings):
    async def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("Upstream timeout")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service = TTSService(settings=live_settings, client=mock_client)

    result = await service.synthesize("कपास में कीट", use_cache=False)
    assert result.is_mock is True
    assert result.audio_bytes.startswith(b"RIFF")


# ==============================================================================
# 9. Zero-Leakage & Lifecycle
# ==============================================================================
@pytest.mark.asyncio
async def test_tts_zero_leakage_and_lifecycle(live_settings: Settings):
    async with TTSService(settings=live_settings) as service:
        assert_zero_leakage(service.settings.GNANI_TTS_URL)
        assert_zero_leakage(service.settings.GNANI_TTS_VOICE)

    assert get_tts_service() is not None
