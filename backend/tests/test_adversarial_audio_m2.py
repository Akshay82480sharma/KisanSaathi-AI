"""Adversarial Audio Stress-Test Suite for Milestone M2 Voice Pipeline.

Authored by challenger_m2_1 (M2 STT & TTS Audio Challenger) to empirically verify:
1. Zero-byte audio files -> raise AudioProcessingError or return HTTP 400.
2. Audio exceeding 30.0s -> raise AudioProcessingError or return HTTP 400.
3. Non-audio corrupted binary (random bytes, truncated RIFF, invalid WAV tags, disguised formats) -> rejected cleanly without unhandled 500 errors.
4. Text inputs with 5000+ characters to TTS -> properly truncated or chunked without memory crash.
5. TTS audio output header verification: assert RIFF and WAVE signatures, 24kHz sample rate, mono 16-bit PCM.
6. Simulated upstream Gnani API failures (500, 429, timeout, connect error, malformed JSON) -> verify graceful error handling.
"""

from __future__ import annotations

import asyncio
import io
import math
import os
import struct
import time
import urllib.parse
from typing import AsyncGenerator
import wave

import httpx
from pydantic import SecretStr
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import (
    AppException,
    AudioProcessingError,
    CredentialValidationError,
    ServiceException,
)
from app.core.security import assert_zero_leakage
from app.db.session import get_db
from app.main import app
from app.services.stt_service import (
    STTResult,
    STTService,
    get_stt_service,
    validate_audio_payload,
)
from app.services.tts_service import (
    DEFAULT_SAMPLE_RATE,
    MAX_TEXT_LENGTH,
    TTSCache,
    TTSResult,
    TTSService,
    generate_synthetic_wav,
    get_tts_service,
    get_wav_duration_seconds,
    truncate_text_at_sentence_boundary,
)
from app.services.voice_orchestrator import (
    VoiceOrchestrator,
    VoiceResponse,
    get_voice_orchestrator,
)


# ==============================================================================
# Helper Functions & Fixtures
# ==============================================================================

def make_pcm_wav(
    duration_seconds: float = 1.0,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
    framerate_header_override: int | None = None,
    channels_header_override: int | None = None,
) -> bytes:
    """Generate in-memory PCM WAV audio with optional pathological header overrides."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels_header_override if channels_header_override is not None else channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(framerate_header_override if framerate_header_override is not None else sample_rate)
        num_frames = max(0, int(duration_seconds * sample_rate))
        if num_frames > 0:
            wf.writeframes(struct.pack(f"<{num_frames * channels}h", *([0] * (num_frames * channels))))
        else:
            wf.writeframes(b"")
    return buf.getvalue()


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db(async_db_session: AsyncSession) -> AsyncGenerator[None, None]:
    """Wire active in-memory test database session for all voice tests."""
    app.dependency_overrides[get_db] = lambda: async_db_session
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def dev_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr(""),
    )


@pytest.fixture
def live_mock_stt_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        INTEGRITY_MODE="development",
        GNANI_API_KEY=SecretStr("gnani_live_test_key_adversarial_12345"),
        GNANI_STT_URL="https://api.vachana.ai/stt/v3",
        GNANI_TIMEOUT_SECONDS=2.0,
    )


@pytest.fixture
def live_prod_tts_settings() -> Settings:
    return Settings(
        ENVIRONMENT="production",
        INTEGRITY_MODE="production",
        GNANI_API_KEY=SecretStr("gnani_live_test_key_adversarial_67890"),
        GEMINI_API_KEY=SecretStr("AIzaSyValidGeminiKeyAdversarial99999"),
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/kisan_test",
        GNANI_TTS_URL="https://api.vachana.ai/api/v1/tts/inference",
        GNANI_TIMEOUT_SECONDS=2.0,
    )


# ==============================================================================
# 1. Zero-Byte & Micro-Payload Audio Tests
# ==============================================================================

class TestZeroByteAudioAdversarial:
    """Adversarial challenge: verify zero-byte and micro audio payloads are strictly rejected."""

    def test_validate_audio_payload_empty_bytes_raises_audio_processing_error(self):
        """Empty audio bytes must raise AudioProcessingError with HTTP 400 semantics."""
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(b"")
        assert "empty" in str(exc_info.value).lower()
        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_stt_service_transcribe_empty_bytes_raises_audio_processing_error(self, dev_settings: Settings):
        """STTService.transcribe must reject zero-byte audio payload immediately."""
        service = STTService(settings=dev_settings)
        with pytest.raises(AudioProcessingError) as exc_info:
            await service.transcribe(b"", filename="query.wav")
        assert "empty" in str(exc_info.value).lower()
        assert exc_info.value.status_code == 400

    @pytest.mark.parametrize(
        "micro_payload",
        [
            b"\x00",
            b" ",
            b"\x00\x00",
            b"\xff\xff\xff",
        ],
    )
    def test_validate_audio_payload_micro_bytes_rejected(self, micro_payload: bytes):
        """Micro-payloads (1-3 bytes) must be rejected with AudioProcessingError."""
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(micro_payload, filename="audio.wav")
        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_api_transcribe_endpoint_rejects_empty_audio_with_400(self, async_client: httpx.AsyncClient):
        """POST /api/v1/voice/transcribe must return HTTP 400 on 0-byte file."""
        files = {"audio_file": ("empty.wav", b"", "audio/wav")}
        response = await async_client.post("/api/v1/voice/transcribe", files=files)
        assert response.status_code == 400
        data = response.json()
        assert "empty" in str(data).lower()

    @pytest.mark.asyncio
    async def test_api_voice_chat_endpoint_rejects_empty_audio_with_400(self, async_client: httpx.AsyncClient):
        """POST /api/v1/voice/chat must return HTTP 400 on 0-byte file."""
        files = {"audio_file": ("empty.wav", b"", "audio/wav")}
        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 400
        data = response.json()
        assert "empty" in str(data).lower()

    @pytest.mark.asyncio
    async def test_api_voice_chat_endpoint_rejects_single_null_byte_with_400(self, async_client: httpx.AsyncClient):
        """POST /api/v1/voice/chat must return HTTP 400 on single null-byte file."""
        files = {"audio_file": ("micro.wav", b"\x00", "audio/wav")}
        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 400


# ==============================================================================
# 2. Audio Exceeding 30.0s Limit Tests
# ==============================================================================

class TestOversizedAudioDurationAdversarial:
    """Adversarial challenge: verify audio exceeding 30.0s ceiling is strictly blocked."""

    def test_audio_duration_exactly_30s_is_accepted(self):
        """Audio of exactly 30.0 seconds must pass validation."""
        wav_30s = make_pcm_wav(30.0, sample_rate=16000)
        fmt, duration = validate_audio_payload(wav_30s, filename="audio.wav")
        assert fmt == "wav"
        assert duration is not None
        assert 29.99 <= duration <= 30.01

    def test_audio_duration_within_tolerance_accepted(self):
        """Audio of 30.04 seconds (within 0.05s tolerance) must pass validation."""
        wav_30_04s = make_pcm_wav(30.04, sample_rate=16000)
        fmt, duration = validate_audio_payload(wav_30_04s, filename="audio.wav")
        assert fmt == "wav"
        assert duration is not None
        assert duration <= 30.05

    @pytest.mark.parametrize("duration_sec", [30.1, 31.0, 35.0, 45.0, 60.0])
    def test_audio_duration_exceeding_30s_raises_audio_processing_error(self, duration_sec: float):
        """Audio > 30.05s must raise AudioProcessingError with max_duration_seconds details."""
        wav = make_pcm_wav(duration_sec, sample_rate=8000)
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(wav, filename="long_audio.wav")
        assert "exceeds maximum allowed limit" in str(exc_info.value).lower()
        assert exc_info.value.status_code == 400
        assert exc_info.value.details is not None
        assert exc_info.value.details.get("max_duration_seconds") == 30.0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("duration_sec", [30.5, 35.0, 60.0])
    async def test_api_voice_chat_rejects_oversized_audio_duration_with_400(
        self, async_client: httpx.AsyncClient, duration_sec: float
    ):
        """POST /api/v1/voice/chat must return HTTP 400 when audio duration exceeds 30.0s."""
        wav_oversized = make_pcm_wav(duration_sec, sample_rate=8000)
        files = {"audio_file": ("query.wav", wav_oversized, "audio/wav")}
        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 400
        body = response.json()
        assert "30" in str(body)

    @pytest.mark.asyncio
    async def test_api_transcribe_rejects_oversized_audio_duration_with_400(
        self, async_client: httpx.AsyncClient
    ):
        """POST /api/v1/voice/transcribe must return HTTP 400 when audio duration exceeds 30.0s."""
        wav_oversized = make_pcm_wav(35.0, sample_rate=8000)
        files = {"audio_file": ("query.wav", wav_oversized, "audio/wav")}
        response = await async_client.post("/api/v1/voice/transcribe", files=files)
        assert response.status_code == 400
        body = response.json()
        assert "30" in str(body)

    def test_payload_exceeding_10mb_size_limit_raises_audio_processing_error(self):
        """Audio payload exceeding 10MB limit must be rejected on size alone."""
        ten_mb_plus = b"RIFF" + b"\x00" * (10 * 1024 * 1024 + 1024)
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(ten_mb_plus, filename="huge.wav", max_size_bytes=10 * 1024 * 1024)
        assert "exceeds limit" in str(exc_info.value).lower()
        assert exc_info.value.status_code == 400


# ==============================================================================
# 3. Non-Audio Corrupted Binary Stress Tests
# ==============================================================================

class TestCorruptedBinaryAudioAdversarial:
    """Adversarial challenge: verify corrupt, non-audio, and truncated binaries never cause unhandled 500s."""

    @pytest.mark.parametrize(
        "corrupt_payload,desc",
        [
            (b"RIFF", "Truncated 4-byte RIFF"),
            (b"RIFF\x08\x00\x00\x00", "Truncated 8-byte RIFF"),
            (b"RIFF$\x00\x00\x00WAVE", "Truncated 12-byte WAV missing fmt"),
            (b"RIFF$\x00\x00\x00AVI fmt \x10\x00\x00\x00\x01\x00\x01\x00", "RIFF with non-WAVE container (AVI)"),
            (b"RIFF\xff\xff\xff\x7fWAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00", "RIFF with huge fake size overflow"),
            (os.urandom(64), "64 bytes of cryptographically random noise"),
            (os.urandom(1024), "1024 bytes of random binary noise"),
            (b"\x00" * 2048, "2048 bytes of pure zero null bytes"),
            (b"%PDF-1.7\n1 0 obj\n<<>>\nendobj", "PDF document disguised as audio"),
            (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "PNG image disguised as audio"),
            (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01", "JPEG image disguised as audio"),
            (b"PK\x03\x04\x14\x00\x00\x00\x08\x00", "ZIP archive disguised as audio"),
            (b"MZ\x90\x00\x03\x00\x00\x00\x04\x00", "PE Windows executable disguised as audio"),
            (b"'; DROP TABLE farmers; --", "SQL injection string"),
            (b"<html><body><h1>Audio Stream</h1></body></html>", "HTML document"),
            (b'{"audio_base64": "SGVsbG8="}', "JSON text string"),
        ],
    )
    def test_validate_audio_payload_rejects_corrupted_binaries(self, corrupt_payload: bytes, desc: str):
        """Every corrupted binary variation must raise AudioProcessingError (status 400)."""
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(corrupt_payload, filename="audio.wav")
        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "corrupt_payload",
        [
            b"RIFF",
            b"RIFF\x08\x00\x00\x00WAVE",
            os.urandom(256),
            b"%PDF-1.7 disguised as audio",
            b"MZ executable header",
        ],
    )
    async def test_api_voice_chat_rejects_corrupt_binaries_without_500(
        self, async_client: httpx.AsyncClient, corrupt_payload: bytes
    ):
        """POST /api/v1/voice/chat must reject corrupted audio with HTTP 400 and NEVER 500."""
        files = {"audio_file": ("test.wav", corrupt_payload, "audio/wav")}
        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 400, f"Expected HTTP 400 for corrupt payload, got {response.status_code}: {response.text}"
        assert response.status_code != 500

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "corrupt_payload",
        [
            b"RIFF",
            b"RIFF\x08\x00\x00\x00WAVE",
            os.urandom(256),
        ],
    )
    async def test_api_transcribe_rejects_corrupt_binaries_without_500(
        self, async_client: httpx.AsyncClient, corrupt_payload: bytes
    ):
        """POST /api/v1/voice/transcribe must reject corrupted audio with HTTP 400 and NEVER 500."""
        files = {"audio_file": ("test.wav", corrupt_payload, "audio/wav")}
        response = await async_client.post("/api/v1/voice/transcribe", files=files)
        assert response.status_code == 400
        assert response.status_code != 500

    def test_pathological_wav_sample_rate_zero_rejected(self):
        """Pathological WAV header with framerate=0 must be rejected."""
        # Craft WAV with 0 sample rate in header
        bad_wav = bytearray(make_pcm_wav(1.0, sample_rate=16000))
        # Framerate is stored at offset 24 (4 bytes little endian)
        bad_wav[24:28] = struct.pack("<I", 0)
        with pytest.raises(AudioProcessingError) as exc_info:
            validate_audio_payload(bytes(bad_wav), filename="zero_rate.wav")
        assert exc_info.value.status_code == 400


# ==============================================================================
# 4. Text Inputs with 5000+ Characters to TTS Stress Tests
# ==============================================================================

class TestTTSLongTextInputStress:
    """Adversarial challenge: stress-test TTS text truncation and synthesis against 5000+ chars."""

    @pytest.mark.parametrize("char_count", [5000, 10000, 50000])
    def test_truncate_text_massive_input_bounds_and_memory(self, char_count: int):
        """5000, 10000, and 50000 char inputs must truncate in O(1) time to <= 503 chars without memory crash."""
        hindi_sentence = "किसान भाई, अपनी गेहूं की फसल में नियमित रूप से सिंचाई एवं रोग प्रबंधन का ध्यान रखें। "
        repetitions = (char_count // len(hindi_sentence)) + 2
        massive_text = (hindi_sentence * repetitions)[:char_count]

        t0 = time.perf_counter()
        truncated = truncate_text_at_sentence_boundary(massive_text, max_length=MAX_TEXT_LENGTH)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        assert len(truncated) <= 503
        assert elapsed_ms < 50.0, f"Truncation took too long: {elapsed_ms:.2f}ms"
        assert truncated.endswith("।") or truncated.endswith("...")

    def test_truncate_text_no_punctuation_or_spaces_adversarial(self):
        """Pathological input with 5000 unbroken characters (no spaces, no punctuation) must not infinite loop."""
        adversarial_unbroken = "क" * 5000
        t0 = time.perf_counter()
        truncated = truncate_text_at_sentence_boundary(adversarial_unbroken, max_length=MAX_TEXT_LENGTH)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        assert len(truncated) <= 503
        assert truncated.endswith("...")
        assert elapsed_ms < 20.0

    def test_truncate_text_unicode_emojis_adversarial(self):
        """Massive string composed entirely of 4-byte unicode emojis must truncate cleanly without surrogate errors."""
        emoji_text = "🌾🚜🌱🌧️☀️🇮🇳" * 1000  # 6000 emojis
        truncated = truncate_text_at_sentence_boundary(emoji_text, max_length=MAX_TEXT_LENGTH)
        assert len(truncated) <= 503
        # Ensure string encodes cleanly to UTF-8
        encoded = truncated.encode("utf-8")
        assert len(encoded) > 0

    @pytest.mark.asyncio
    async def test_tts_service_synthesize_5000_chars_succeeds_without_memory_crash(self, dev_settings: Settings):
        """TTSService.synthesize must process a 5000+ character string, producing valid WAV audio under 500ms."""
        massive_text = "मेरी गेहूं की फसल में पत्तियों पर पीले धब्बे दिख रहे हैं और पत्तियां सूख रही हैं। " * 80
        assert len(massive_text) > 5000

        service = TTSService(settings=dev_settings)
        t0 = time.perf_counter()
        result = await service.synthesize(massive_text, voice="Nalini", use_cache=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        assert isinstance(result, TTSResult)
        assert result.content_type == "audio/wav"
        assert len(result.audio_bytes) > 44
        assert result.audio_bytes.startswith(b"RIFF")
        assert result.duration_estimate_seconds <= 3.5
        assert elapsed_ms < 500.0

    @pytest.mark.asyncio
    async def test_api_synthesize_endpoint_with_1000_chars_succeeds(self, async_client: httpx.AsyncClient):
        """POST /api/v1/voice/synthesize with 1000 characters (max allowed by schema) returns 200 and WAV audio."""
        base_sentence = "गेहूं की अच्छी पैदावार के लिए संतुलित खाद का प्रयोग करें। "
        text_1000 = (base_sentence * 25)[:1000]

        payload = {"text": text_1000, "voice_id": "Nalini", "speed": 1.0}
        response = await async_client.post("/api/v1/voice/synthesize", json=payload)
        assert response.status_code == 200
        assert "audio/wav" in response.headers.get("content-type", "")
        assert response.content.startswith(b"RIFF")
        assert len(response.content) > 44

    @pytest.mark.asyncio
    async def test_api_synthesize_endpoint_with_5000_chars_rejected_cleanly_with_422(
        self, async_client: httpx.AsyncClient
    ):
        """POST /api/v1/voice/synthesize with 5000 characters is rejected with HTTP 422 by schema validation (never 500)."""
        payload = {"text": "अ" * 5000, "voice_id": "Nalini", "speed": 1.0}
        response = await async_client.post("/api/v1/voice/synthesize", json=payload)
        assert response.status_code == 422
        assert response.status_code != 500


# ==============================================================================
# 5. TTS Audio Output Header Verification (RIFF, WAVE, 24kHz, 16-bit Mono PCM)
# ==============================================================================

class TestTTSAudioOutputHeaderVerification:
    """Adversarial challenge: assert generated TTS audio strictly matches 24kHz 16-bit mono PCM WAV standard."""

    @pytest.mark.parametrize("duration", [0.1, 0.5, 1.0, 2.5, 3.5])
    def test_synthetic_wav_binary_header_specifications(self, duration: float):
        """Assert RIFF & WAVE signatures, 24kHz sample rate, 1 channel, 16-bit width."""
        wav_bytes = generate_synthetic_wav(duration_seconds=duration, sample_rate=24000)

        # 1. Byte offsets
        assert wav_bytes[:4] == b"RIFF", "Missing 'RIFF' signature at offset 0"
        assert wav_bytes[8:12] == b"WAVE", "Missing 'WAVE' format at offset 8"
        assert wav_bytes[12:16] == b"fmt ", "Missing 'fmt ' subchunk at offset 12"

        # 2. Parse using Python standard library wave module
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            samp_width = wf.getsampwidth()
            framerate = wf.getframerate()
            n_frames = wf.getnframes()
            comp_type = wf.getcomptype()

            assert n_channels == 1, f"Expected mono (1 channel), got {n_channels}"
            assert samp_width == 2, f"Expected 16-bit PCM (2 bytes/sample), got {samp_width}"
            assert framerate == 24000, f"Expected 24000 Hz sample rate, got {framerate}"
            assert comp_type == "NONE", f"Expected uncompressed PCM, got {comp_type}"
            assert n_frames > 0, "Audio has 0 frames"

            # Verify byte alignment: 1 channel * 2 bytes = 2 bytes per frame
            expected_data_len = n_frames * 2
            assert len(wav_bytes) == 44 + expected_data_len

    def test_synthetic_wav_acoustic_integrity_and_sample_limits(self):
        """Verify sample amplitudes stay strictly within signed 16-bit range [-32768, 32767] with non-zero energy."""
        wav_bytes = generate_synthetic_wav(duration_seconds=1.0, sample_rate=24000, frequency_hz=440.0)

        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_frames = wf.getnframes()
            frames = wf.readframes(n_frames)

        samples = struct.unpack(f"<{n_frames}h", frames)

        # 1. Range assertion
        assert all(-32768 <= s <= 32767 for s in samples)

        # 2. Non-zero energy assertion (not pure silence)
        max_amplitude = max(abs(s) for s in samples)
        assert max_amplitude > 2000, f"Synthetic audio lacks energy: max amp {max_amplitude}"

        # 3. Envelope ramp assertion: start and end samples should ramp up/down
        assert abs(samples[0]) <= 50, f"First sample should start near zero, got {samples[0]}"
        assert abs(samples[-1]) <= 50, f"Last sample should end near zero, got {samples[-1]}"

    @pytest.mark.asyncio
    async def test_tts_service_synthesize_produces_compliant_wav(self, dev_settings: Settings):
        """TTSService.synthesize output must adhere to 24kHz 16-bit mono PCM."""
        service = TTSService(settings=dev_settings)
        res = await service.synthesize("किसान भाइयों के लिए विशेष मौसम चेतावनी।", voice="Nalini")

        with wave.open(io.BytesIO(res.audio_bytes), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == 24000
            assert wf.getnframes() > 0

    @pytest.mark.asyncio
    async def test_api_voice_chat_output_audio_header_verification(
        self, async_client: httpx.AsyncClient
    ):
        """POST /api/v1/voice/chat response body must be verified as 24kHz 16-bit mono PCM WAV."""
        wav_input = make_pcm_wav(1.0, sample_rate=16000)
        files = {"audio_file": ("query.wav", wav_input, "audio/wav")}

        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 200
        assert "audio/wav" in response.headers["content-type"]

        audio_bytes = response.content
        assert audio_bytes.startswith(b"RIFF")
        assert audio_bytes[8:12] == b"WAVE"

        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == 24000
            assert wf.getnframes() > 0


# ==============================================================================
# 6. Simulated Upstream Gnani API Failures Stress Tests
# ==============================================================================

class TestSimulatedUpstreamGnaniFailures:
    """Adversarial challenge: simulate upstream Gnani Prisma & Timbre outages, rate limits, and network dropouts."""

    # --------------------------------------------------------------------------
    # STT Upstream Failure Scenarios
    # --------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_stt_upstream_500_raises_service_exception_502(self, live_mock_stt_settings: Settings):
        """Upstream Gnani STT returning HTTP 500 must raise ServiceException with status 502 and retryable=True."""
        transport = httpx.MockTransport(lambda req: httpx.Response(500, text="Internal Server Error"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 502
            assert exc_info.value.details.get("upstream_status") == 500
            assert exc_info.value.details.get("retryable") is True

    @pytest.mark.asyncio
    async def test_stt_upstream_429_rate_limit_raises_service_exception_503(self, live_mock_stt_settings: Settings):
        """Upstream Gnani STT returning HTTP 429 must raise ServiceException with status 503 and retryable=True."""
        transport = httpx.MockTransport(lambda req: httpx.Response(429, text="Rate Limit Exceeded"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 503
            assert exc_info.value.details.get("upstream_status") == 429
            assert exc_info.value.details.get("retryable") is True

    @pytest.mark.asyncio
    async def test_stt_upstream_timeout_raises_service_exception_504(self, live_mock_stt_settings: Settings):
        """Upstream Gnani STT network timeout must raise ServiceException with status 504 and retryable=True."""
        def timeout_handler(req):
            raise httpx.TimeoutException("Read timed out after 2.0s")

        transport = httpx.MockTransport(timeout_handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 504
            assert exc_info.value.details.get("retryable") is True

    @pytest.mark.asyncio
    async def test_stt_upstream_connect_error_raises_service_exception_502(self, live_mock_stt_settings: Settings):
        """Upstream Gnani STT connection failure must raise ServiceException with status 502."""
        def connect_error_handler(req):
            raise httpx.ConnectError("Failed to establish a new connection: [Errno 111] Connection refused")

        transport = httpx.MockTransport(connect_error_handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 502
            assert exc_info.value.details.get("retryable") is True

    @pytest.mark.asyncio
    async def test_stt_upstream_401_invalid_key_raises_service_exception_502_non_retryable(
        self, live_mock_stt_settings: Settings
    ):
        """Upstream Gnani STT returning HTTP 401 must raise ServiceException with status 502, non-retryable."""
        transport = httpx.MockTransport(lambda req: httpx.Response(401, text="Unauthorized: Invalid API Key"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 502
            assert exc_info.value.details.get("retryable") is False

    @pytest.mark.asyncio
    async def test_stt_upstream_malformed_json_response_raises_service_exception_502(
        self, live_mock_stt_settings: Settings
    ):
        """Upstream Gnani STT returning HTTP 200 with invalid JSON must raise ServiceException status 502."""
        transport = httpx.MockTransport(lambda req: httpx.Response(200, text="<xml>Not JSON</xml>"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 502

    @pytest.mark.asyncio
    async def test_stt_upstream_success_false_payload_raises_service_exception_502(
        self, live_mock_stt_settings: Settings
    ):
        """Upstream Gnani STT returning success=False JSON payload must raise ServiceException status 502."""
        transport = httpx.MockTransport(
            lambda req: httpx.Response(200, json={"success": False, "message": "Speech decoding failed"})
        )
        async with httpx.AsyncClient(transport=transport) as client:
            service = STTService(settings=live_mock_stt_settings, http_client=client)
            wav_bytes = make_pcm_wav(1.0)

            with pytest.raises(ServiceException) as exc_info:
                await service.transcribe(wav_bytes)

            assert exc_info.value.status_code == 502
            assert "Speech decoding failed" in exc_info.value.message

    # --------------------------------------------------------------------------
    # TTS Upstream Failure Scenarios (Production Mode Strict Enforcement)
    # --------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_tts_production_upstream_500_raises_service_exception_502(
        self, live_prod_tts_settings: Settings
    ):
        """Under production mode, upstream Gnani TTS HTTP 500 must strictly raise ServiceException 502."""
        transport = httpx.MockTransport(lambda req: httpx.Response(500, text="Internal Server Error"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = TTSService(settings=live_prod_tts_settings, client=client)

            with pytest.raises(ServiceException) as exc_info:
                await service.synthesize("परीक्षण पाठ", use_cache=False)

            assert exc_info.value.status_code == 502

    @pytest.mark.asyncio
    async def test_tts_production_upstream_timeout_raises_service_exception_502(
        self, live_prod_tts_settings: Settings
    ):
        """Under production mode, upstream Gnani TTS timeout must strictly raise ServiceException 502."""
        def timeout_handler(req):
            raise httpx.TimeoutException("Connection timed out")

        transport = httpx.MockTransport(timeout_handler)
        async with httpx.AsyncClient(transport=transport) as client:
            service = TTSService(settings=live_prod_tts_settings, client=client)

            with pytest.raises(ServiceException) as exc_info:
                await service.synthesize("परीक्षण पाठ", use_cache=False)

            assert exc_info.value.status_code == 502

    @pytest.mark.asyncio
    async def test_tts_production_upstream_401_raises_credential_validation_error(
        self, live_prod_tts_settings: Settings
    ):
        """Under production mode, upstream Gnani TTS 401 must raise CredentialValidationError."""
        transport = httpx.MockTransport(lambda req: httpx.Response(401, text="Unauthorized"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = TTSService(settings=live_prod_tts_settings, client=client)

            with pytest.raises(CredentialValidationError) as exc_info:
                await service.synthesize("परीक्षण पाठ", use_cache=False)

            assert "authentication failed" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_tts_development_upstream_failure_gracefully_falls_back_to_synthetic(
        self, dev_settings: Settings
    ):
        """Under development/test mode, upstream failure must gracefully fall back to synthetic WAV for developer resilience."""
        live_key_dev = Settings(
            ENVIRONMENT="development",
            INTEGRITY_MODE="development",
            GNANI_API_KEY=SecretStr("mock_dev_key_xyz"),
        )
        transport = httpx.MockTransport(lambda req: httpx.Response(500, text="Downstream Server Error"))
        async with httpx.AsyncClient(transport=transport) as client:
            service = TTSService(settings=live_key_dev, client=client)
            result = await service.synthesize("आपातकालीन fallback परीक्षण", use_cache=False)

            assert result.is_mock is True
            assert result.audio_bytes.startswith(b"RIFF")
            assert len(result.audio_bytes) > 44

    # --------------------------------------------------------------------------
    # API-Level Upstream Failure & Zero Leakage Verification
    # --------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_api_voice_chat_maps_stt_upstream_502_cleanly_without_leakage(
        self, async_client: httpx.AsyncClient, live_mock_stt_settings: Settings
    ):
        """When STT fails with ServiceException 502, /api/v1/voice/chat returns 502 with sanitized error body."""
        transport = httpx.MockTransport(lambda req: httpx.Response(502, text="Bad Gateway"))
        failing_client = httpx.AsyncClient(transport=transport)
        failing_stt = STTService(settings=live_mock_stt_settings, http_client=failing_client)
        orchestrator = VoiceOrchestrator(stt_service=failing_stt)

        app.dependency_overrides[get_voice_orchestrator] = lambda: orchestrator
        try:
            wav_bytes = make_pcm_wav(1.0)
            files = {"audio_file": ("query.wav", wav_bytes, "audio/wav")}
            response = await async_client.post("/api/v1/voice/chat", files=files)

            assert response.status_code == 502
            body = response.json()
            assert "error" in body
            assert body["error"]["code"] == "GNANI_SERVICE_ERROR"
            assert_zero_leakage(response.text)
            for header_val in response.headers.values():
                assert_zero_leakage(header_val)
        finally:
            app.dependency_overrides.pop(get_voice_orchestrator, None)
            await failing_client.aclose()

    @pytest.mark.asyncio
    async def test_api_voice_chat_maps_stt_rate_limit_429_to_503(
        self, async_client: httpx.AsyncClient, live_mock_stt_settings: Settings
    ):
        """When STT hits 429 rate limit, /api/v1/voice/chat returns HTTP 503."""
        transport = httpx.MockTransport(lambda req: httpx.Response(429, text="Rate Limit Exceeded"))
        failing_client = httpx.AsyncClient(transport=transport)
        failing_stt = STTService(settings=live_mock_stt_settings, http_client=failing_client)
        orchestrator = VoiceOrchestrator(stt_service=failing_stt)

        app.dependency_overrides[get_voice_orchestrator] = lambda: orchestrator
        try:
            wav_bytes = make_pcm_wav(1.0)
            files = {"audio_file": ("query.wav", wav_bytes, "audio/wav")}
            response = await async_client.post("/api/v1/voice/chat", files=files)

            assert response.status_code == 503
            body = response.json()
            assert "rate limit" in str(body).lower()
        finally:
            app.dependency_overrides.pop(get_voice_orchestrator, None)
            await failing_client.aclose()

    @pytest.mark.asyncio
    async def test_api_transcribe_maps_stt_upstream_502(
        self, async_client: httpx.AsyncClient, live_mock_stt_settings: Settings
    ):
        """When STT fails with ServiceException 502, /api/v1/voice/transcribe returns HTTP 502."""
        transport = httpx.MockTransport(lambda req: httpx.Response(502, text="Bad Gateway"))
        failing_client = httpx.AsyncClient(transport=transport)
        failing_stt = STTService(settings=live_mock_stt_settings, http_client=failing_client)

        app.dependency_overrides[get_stt_service] = lambda: failing_stt
        try:
            wav_bytes = make_pcm_wav(1.0)
            files = {"audio_file": ("query.wav", wav_bytes, "audio/wav")}
            response = await async_client.post("/api/v1/voice/transcribe", files=files)

            assert response.status_code == 502
            body = response.json()
            assert "error" in body
            assert body["error"]["code"] == "GNANI_SERVICE_ERROR"
        finally:
            app.dependency_overrides.pop(get_stt_service, None)
            await failing_client.aclose()


# ==============================================================================
# 7. Concurrent TTS Cache & Concurrency Hardening
# ==============================================================================

class TestConcurrentTTSAndCacheHardening:
    """Adversarial challenge: concurrency race conditions and LRU cache eviction boundary testing."""

    @pytest.mark.asyncio
    async def test_concurrent_tts_synthesis_race_conditions(self, dev_settings: Settings):
        """Simultaneous parallel calls to TTSService must execute without deadlocks or race conditions."""
        service = TTSService(settings=dev_settings, cache_size=10)

        queries = [
            f"किसान प्रश्न संख्या {i}: गेहूं की फसल में यूरिया का प्रयोग कब करें?"
            for i in range(20)
        ]

        async def worker(text: str) -> TTSResult:
            return await service.synthesize(text, voice="Nalini", use_cache=True)

        results = await asyncio.gather(*(worker(q) for q in queries))

        assert len(results) == 20
        assert all(isinstance(r, TTSResult) for r in results)
        assert all(r.audio_bytes.startswith(b"RIFF") for r in results)
        # Verify cache capacity was capped at 10 without unbounded memory growth
        assert len(service.cache._cache) <= 10
        assert service.cache.evictions > 0

    def test_tts_cache_ttl_expiration_adversarial(self):
        """Cache entry must expire after TTL seconds."""
        cache = TTSCache(max_size=5, ttl_seconds=1)
        dummy_res = TTSResult(audio_bytes=b"WAV_DATA", is_mock=True)

        cache.set("गेहूं", "Nalini", 1.0, "hi-IN", dummy_res)
        assert cache.get("गेहूं", "Nalini", 1.0, "hi-IN") is not None
        assert cache.hits == 1

        # Simulate time passage beyond TTL
        key = cache._make_key("गेहूं", "Nalini", 1.0, "hi-IN")
        res, _ = cache._cache[key]
        cache._cache[key] = (res, time.time() - 10.0)  # expired 10 seconds ago

        assert cache.get("गेहूं", "Nalini", 1.0, "hi-IN") is None
        assert cache.misses == 1
        assert key not in cache._cache
