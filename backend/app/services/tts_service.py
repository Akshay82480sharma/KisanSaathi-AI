"""Gnani Timbre v2.5 Text-to-Speech (TTS) Service.

Provides Hindi speech synthesis, in-memory LRU/TTL caching, text normalization,
and pure-Python 24kHz 16-bit mono PCM WAV fallback audio generation.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import io
import logging
import math
import struct
import threading
import time
from typing import Any, Dict, Optional, Tuple
import unicodedata
import wave

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AudioProcessingError,
    CredentialValidationError,
    ServiceException,
)

logger = logging.getLogger("kisansaathi.services.tts")

# Defaults and limits
DEFAULT_VOICE = "Nalini"
DEFAULT_MODEL = "timbre-v2.5"
DEFAULT_LANGUAGE = "hi-IN"
DEFAULT_SAMPLE_RATE = 24000
MAX_TEXT_LENGTH = 500
MIN_SPEED = 0.5
MAX_SPEED = 2.0


@dataclass(frozen=True)
class TTSResult:
    """Encapsulates the synthesized audio output and metadata."""

    audio_bytes: bytes
    content_type: str = "audio/wav"
    duration_estimate_seconds: float = 0.0
    latency_ms: float = 0.0
    is_mock: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert metadata to dictionary."""
        return {
            "content_type": self.content_type,
            "duration_estimate_seconds": round(self.duration_estimate_seconds, 2),
            "latency_ms": round(self.latency_ms, 2),
            "is_mock": self.is_mock,
            "byte_count": len(self.audio_bytes),
        }


class TTSCache:
    """Thread-safe and async-friendly in-memory LRU + TTL cache for TTS results."""

    def __init__(
        self,
        max_size: int = 512,
        ttl_seconds: int = 86400,
        max_bytes: int = 64 * 1024 * 1024,
    ) -> None:
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.max_bytes = max_bytes
        self._current_bytes: int = 0
        self._cache: OrderedDict[str, Tuple[TTSResult, float]] = OrderedDict()
        self._lock = threading.RLock()
        self.hits: int = 0
        self.misses: int = 0
        self.evictions: int = 0

    @property
    def total_bytes(self) -> int:
        with self._lock:
            return self._current_bytes

    def _make_key(self, text: str, voice: str, speed: float, language: str) -> str:
        norm_text = unicodedata.normalize("NFKC", text.strip())
        norm_text = " ".join(norm_text.split())
        raw_key = f"{voice.strip().lower()}:{speed:.2f}:{language.strip().lower()}:{norm_text}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def get(self, text: str, voice: str, speed: float, language: str) -> Optional[TTSResult]:
        key = self._make_key(text, voice, speed, language)
        with self._lock:
            if key not in self._cache:
                self.misses += 1
                return None

            result, expiry = self._cache[key]
            if time.time() > expiry:
                del self._cache[key]
                if result and result.audio_bytes:
                    self._current_bytes = max(0, self._current_bytes - len(result.audio_bytes))
                self.misses += 1
                return None

            # Move to end (most recently used)
            self._cache.move_to_end(key)
            self.hits += 1
            return result

    def set(self, text: str, voice: str, speed: float, language: str, result: TTSResult) -> None:
        key = self._make_key(text, voice, speed, language)
        expiry = time.time() + self.ttl_seconds
        new_bytes = len(result.audio_bytes) if result and result.audio_bytes else 0

        with self._lock:
            if key in self._cache:
                old_result, _ = self._cache[key]
                if old_result and old_result.audio_bytes:
                    self._current_bytes = max(0, self._current_bytes - len(old_result.audio_bytes))
                self._cache.move_to_end(key)

            self._cache[key] = (result, expiry)
            self._current_bytes += new_bytes

            while self._cache and (
                len(self._cache) > self.max_size
                or (self.max_bytes > 0 and self._current_bytes > self.max_bytes)
            ):
                _, (evicted_result, _) = self._cache.popitem(last=False)
                if evicted_result and evicted_result.audio_bytes:
                    self._current_bytes = max(0, self._current_bytes - len(evicted_result.audio_bytes))
                self.evictions += 1

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._current_bytes = 0
            self.hits = 0
            self.misses = 0
            self.evictions = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._cache)


def generate_synthetic_wav(
    duration_seconds: float = 1.0,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    frequency_hz: float = 440.0,
) -> bytes:
    """Generate valid 16-bit mono Linear PCM WAV audio in memory without external binaries."""
    total_samples = max(int(sample_rate * duration_seconds), sample_rate // 2)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)      # Mono
        wf.setsampwidth(2)      # 16-bit
        wf.setframerate(sample_rate)

        frames = bytearray()
        ramp_samples = min(int(sample_rate * 0.05), total_samples // 4)

        for i in range(total_samples):
            t = i / sample_rate
            # Apply smooth 50ms cosine envelope at start and end
            if i < ramp_samples:
                envelope = i / ramp_samples
            elif i > total_samples - ramp_samples:
                envelope = (total_samples - i) / ramp_samples
            else:
                envelope = 1.0

            # Gentle dual harmonic tone
            sine_val = 0.7 * math.sin(2.0 * math.pi * frequency_hz * t) + \
                       0.3 * math.sin(2.0 * math.pi * (frequency_hz * 2) * t)
            sample_val = int(8000.0 * envelope * sine_val)
            frames.extend(struct.pack("<h", sample_val))

        wf.writeframes(frames)
    return buffer.getvalue()


def get_wav_duration_seconds(audio_bytes: bytes) -> float:
    """Accurately extract duration from WAV bytes, falling back to byte calculation."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return round(frames / float(rate), 3)
    except Exception:
        pass
    # Fallback: standard 24kHz 16-bit mono is 48000 bytes/sec
    if len(audio_bytes) > 44:
        return round((len(audio_bytes) - 44) / 48000.0, 3)
    return 0.0


def truncate_text_at_sentence_boundary(text: str, max_length: int = MAX_TEXT_LENGTH) -> str:
    """Truncate text cleanly at sentence or word boundaries if exceeding max_length."""
    cleaned = text.strip()
    if len(cleaned) <= max_length:
        return cleaned

    # Search for sentence terminators before max_length: '।', '?', '!', '\n', '.'
    candidate = cleaned[:max_length]
    for punct in ("।", "?", "!", "\n", "."):
        idx = candidate.rfind(punct)
        if idx >= max_length // 2:
            return candidate[: idx + 1].strip()

    # Search for word boundary
    idx = candidate.rfind(" ")
    if idx >= max_length // 2:
        return candidate[:idx].strip() + "..."

    return candidate.strip() + "..."


class TTSService:
    """Isolated Gnani Timbre v2.5 Text-to-Speech Provider."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[httpx.AsyncClient] = None,
        cache: Optional[TTSCache] = None,
        cache_size: int = 512,
        cache_ttl: int = 86400,
        cache_max_bytes: int = 64 * 1024 * 1024,
        shared_cache: bool = False,
    ) -> None:
        self.settings = settings or get_settings()
        self._external_client = client is not None
        self._client = client
        self._client_loop = None
        if cache is not None:
            self.cache = cache
        elif shared_cache:
            self.cache = get_tts_cache(max_size=cache_size, ttl_seconds=cache_ttl, max_bytes=cache_max_bytes)
        else:
            self.cache = TTSCache(max_size=cache_size, ttl_seconds=cache_ttl, max_bytes=cache_max_bytes)

    async def _get_client(self) -> httpx.AsyncClient:
        """Obtain active HTTP client, re-initializing if owned client was closed."""
        if self._external_client and self._client is not None:
            return self._client
        import asyncio
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        if (
            self._client is None
            or self._client.is_closed
            or getattr(self, "_client_loop", None) is not current_loop
        ):
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.GNANI_TIMEOUT_SECONDS, connect=5.0)
            )
            self._client_loop = current_loop
        return self._client

    async def aclose(self) -> None:
        """Close internal HTTP client if owned by this service."""
        if not self._external_client and self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    async def close(self) -> None:
        """Close alias."""
        await self.aclose()

    async def __aenter__(self) -> "TTSService":
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.aclose()

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
        use_cache: bool = True,
    ) -> TTSResult:
        """Synthesize Hindi text into natural playable WAV audio.

        Args:
            text: Hindi text string to synthesize (must be non-empty).
            voice: Voice profile name ('Nalini', 'Deepak', 'Pranav').
            speed: Speech tempo multiplier (clamped to 0.5 - 2.0).
            language: BCP-47 language code (defaults to 'hi-IN').
            use_cache: Whether to query and populate in-memory LRU/TTL cache.

        Returns:
            TTSResult dataclass containing audio_bytes, duration, latency, and mock flag.

        Raises:
            AudioProcessingError: On empty text or invalid client parameters.
            ServiceException: On upstream 5xx, timeout, or upstream failures.
            CredentialValidationError: On 401/403 authentication failures.
        """
        start_time = time.perf_counter()

        # 1. Input Validation
        if not text or not text.strip():
            raise AudioProcessingError("Text to synthesize must not be empty.")

        # 2. Parameter Normalization
        clean_text = truncate_text_at_sentence_boundary(text, max_length=MAX_TEXT_LENGTH)
        voice_name = voice or self.settings.GNANI_TTS_VOICE or DEFAULT_VOICE
        lang_code = language or self.settings.DEFAULT_LANGUAGE or DEFAULT_LANGUAGE
        clamped_speed = max(MIN_SPEED, min(MAX_SPEED, float(speed)))

        # 3. Check In-Memory Cache
        if use_cache:
            cached_result = self.cache.get(clean_text, voice_name, clamped_speed, lang_code)
            if cached_result is not None:
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                return TTSResult(
                    audio_bytes=cached_result.audio_bytes,
                    content_type=cached_result.content_type,
                    duration_estimate_seconds=cached_result.duration_estimate_seconds,
                    latency_ms=round(elapsed_ms, 2),
                    is_mock=cached_result.is_mock,
                )

        # 4. Evaluate Credentials & Mock Fallback Readiness
        is_dummy = self.settings.is_dummy_key(self.settings.GNANI_API_KEY)

        if is_dummy:
            if not self.settings.is_mock_allowed:
                raise CredentialValidationError(
                    "GNANI_API_KEY is not configured with live credentials in production mode."
                )
            # Return synthetic fallback WAV
            logger.info("Generating synthetic WAV audio (Gnani credentials not configured)")
            duration = max(0.5, min(3.5, len(clean_text) * 0.03))
            wav_bytes = generate_synthetic_wav(duration_seconds=duration)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            result = TTSResult(
                audio_bytes=wav_bytes,
                content_type="audio/wav",
                duration_estimate_seconds=duration,
                latency_ms=round(elapsed_ms, 2),
                is_mock=True,
            )
            if use_cache:
                self.cache.set(clean_text, voice_name, clamped_speed, lang_code, result)
            return result

        # 5. Live HTTP Integration with Gnani Timbre
        api_key = self.settings.GNANI_API_KEY.get_secret_value()
        url = self.settings.GNANI_TTS_URL or "https://api.vachana.ai/api/v1/tts/inference"

        headers = {
            "X-API-Key-ID": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/wav, application/octet-stream",
        }

        payload: Dict[str, Any] = {
            "text": clean_text,
            "voice": voice_name,
            "model": self.settings.GNANI_TTS_MODEL or DEFAULT_MODEL,
            "language": lang_code,
            "speed": clamped_speed,
            "audio_config": {
                "container": "wav",
                "encoding": "linear_pcm",
                "sample_rate": DEFAULT_SAMPLE_RATE,
                "num_channels": 1,
                "sample_width": 2,
            },
        }

        client = await self._get_client()
        try:
            response = await client.post(url, headers=headers, json=payload)
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            if self.settings.is_mock_allowed:
                logger.warning(
                    "Gnani TTS upstream connection failed (%s); falling back to synthetic WAV", exc
                )
                duration = max(0.5, min(3.5, len(clean_text) * 0.03))
                wav_bytes = generate_synthetic_wav(duration_seconds=duration)
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                return TTSResult(
                    audio_bytes=wav_bytes,
                    content_type="audio/wav",
                    duration_estimate_seconds=duration,
                    latency_ms=round(elapsed_ms, 2),
                    is_mock=True,
                )
            raise ServiceException(
                provider="gnani_tts",
                message=f"Gnani TTS upstream connection error: {exc}",
                status_code=502,
                retryable=True,
            ) from exc

        # 6. Response Status Handling
        if response.status_code in (401, 403):
            if not self.settings.is_mock_allowed:
                raise CredentialValidationError("Gnani API key authentication failed (HTTP 401/403).")
            logger.warning(
                "Gnani API key rejected (HTTP %d); using synthetic WAV fallback", response.status_code
            )
            duration = max(0.5, min(3.5, len(clean_text) * 0.03))
            wav_bytes = generate_synthetic_wav(duration_seconds=duration)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return TTSResult(
                audio_bytes=wav_bytes,
                content_type="audio/wav",
                duration_estimate_seconds=duration,
                latency_ms=round(elapsed_ms, 2),
                is_mock=True,
            )

        if response.status_code in (400, 422):
            try:
                err_json = response.json()
                msg = err_json.get("message") or err_json.get("detail") or str(err_json)
            except Exception:
                msg = response.text[:200]
            raise AudioProcessingError(f"Gnani TTS rejected request (HTTP {response.status_code}): {msg}")

        if response.status_code >= 500:
            if self.settings.is_mock_allowed:
                logger.warning(
                    "Gnani TTS 5xx error (HTTP %d); falling back to synthetic WAV", response.status_code
                )
                duration = max(0.5, min(3.5, len(clean_text) * 0.03))
                wav_bytes = generate_synthetic_wav(duration_seconds=duration)
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                return TTSResult(
                    audio_bytes=wav_bytes,
                    content_type="audio/wav",
                    duration_estimate_seconds=duration,
                    latency_ms=round(elapsed_ms, 2),
                    is_mock=True,
                )
            raise ServiceException(
                provider="gnani_tts",
                message=f"Gnani TTS upstream server error: HTTP {response.status_code}",
                status_code=502,
                retryable=True,
            )

        # 7. Validate Binary WAV Audio
        audio_data = response.content
        if len(audio_data) < 44 or not audio_data.startswith(b"RIFF"):
            if self.settings.is_mock_allowed:
                logger.warning("Gnani returned invalid audio header; falling back to synthetic WAV")
                duration = max(0.5, min(3.5, len(clean_text) * 0.03))
                wav_bytes = generate_synthetic_wav(duration_seconds=duration)
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                return TTSResult(
                    audio_bytes=wav_bytes,
                    content_type="audio/wav",
                    duration_estimate_seconds=duration,
                    latency_ms=round(elapsed_ms, 2),
                    is_mock=True,
                )
            raise ServiceException(
                provider="gnani_tts",
                message="Gnani TTS returned invalid audio bytes (missing RIFF header).",
                status_code=502,
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        duration_sec = get_wav_duration_seconds(audio_data)

        result = TTSResult(
            audio_bytes=audio_data,
            content_type="audio/wav",
            duration_estimate_seconds=duration_sec,
            latency_ms=round(elapsed_ms, 2),
            is_mock=False,
        )

        if use_cache:
            self.cache.set(clean_text, voice_name, clamped_speed, lang_code, result)

        return result


# ------------------------------------------------------------------------------
# Process-Wide Singletons & Dependency Providers
# ------------------------------------------------------------------------------
_tts_service_instance: Optional[TTSService] = None
_tts_service_lock = threading.Lock()
_default_tts_cache: Optional[TTSCache] = None
_tts_cache_lock = threading.Lock()


def get_tts_cache(
    max_size: int = 512,
    ttl_seconds: int = 86400,
    max_bytes: int = 64 * 1024 * 1024,
) -> TTSCache:
    """Return the shared process-wide singleton TTSCache instance."""
    global _default_tts_cache
    if _default_tts_cache is None:
        with _tts_cache_lock:
            if _default_tts_cache is None:
                _default_tts_cache = TTSCache(
                    max_size=max_size,
                    ttl_seconds=ttl_seconds,
                    max_bytes=max_bytes,
                )
    return _default_tts_cache


def reset_tts_cache() -> None:
    """Reset the global TTSCache singleton."""
    global _default_tts_cache
    with _tts_cache_lock:
        if _default_tts_cache is not None:
            _default_tts_cache.clear()
        _default_tts_cache = None


def get_tts_service() -> TTSService:
    """FastAPI dependency provider returning thread-safe singleton TTSService.

    Guarantees TTSCache and underlying HTTP client persist across requests,
    enabling high-performance cache hits for frequent agricultural voice responses.
    """
    global _tts_service_instance
    if _tts_service_instance is None:
        with _tts_service_lock:
            if _tts_service_instance is None:
                _tts_service_instance = TTSService(
                    cache=get_tts_cache(),
                )
    return _tts_service_instance


def set_tts_service(service: Optional[TTSService]) -> None:
    """Set or override the global singleton TTSService instance (for testing)."""
    global _tts_service_instance
    with _tts_service_lock:
        _tts_service_instance = service


def reset_tts_service() -> None:
    """Reset the TTSService singleton instance (primarily for testing and app teardown)."""
    set_tts_service(None)
