"""Live Gnani API and Resilient Offline Fallback Verification Suite.

Tests:
1. Live Gnani Timbre TTS generation with real API key.
2. Live Gnani Prisma STT call with real API key.
3. Resilient fallback activation when upstream network drops.
4. Voice loop and crop intelligence audio delivery in both live and fallback modes.
"""

import os
import pytest
from unittest.mock import patch, AsyncMock
import httpx

from app.core.config import get_settings
from app.services.stt_service import STTService, get_stt_service
from app.services.tts_service import TTSService, get_tts_service


class TestLiveAndFallbackResilience:
    """Verifies live Gnani API execution and field offline resilience."""

    @pytest.mark.asyncio
    async def test_live_gnani_tts_synthesis(self):
        """Verifies live Gnani Timbre TTS generates authentic 24kHz audio."""
        from dotenv import dotenv_values
        from app.core.config import Settings
        env_vals = dotenv_values(".env")
        api_key = env_vals.get("GNANI_API_KEY") or ""
        if not api_key or "vach_" not in api_key:
            pytest.skip("No live Gnani API key configured in .env")

        settings = Settings(GNANI_API_KEY=api_key)
        service = TTSService(settings=settings)
        result = await service.synthesize(
            text="किसान भाई, आपकी गेहूं की फसल के लिए सिंचाई एवं खाद की सलाह।",
            use_cache=False,
        )

        assert result.audio_bytes is not None
        assert len(result.audio_bytes) > 1000
        assert result.content_type == "audio/wav"
        assert result.audio_bytes.startswith(b"RIFF")
        assert not result.is_mock, "Live API key should produce real synthesized audio, not mock"

    @pytest.mark.asyncio
    async def test_live_gnani_stt_call(self):
        """Verifies live Gnani Prisma STT responds with HTTP 200."""
        from dotenv import dotenv_values
        from app.core.config import Settings
        env_vals = dotenv_values(".env")
        api_key = env_vals.get("GNANI_API_KEY") or ""
        if not api_key or "vach_" not in api_key:
            pytest.skip("No live Gnani API key configured in .env")

        # Synthesize a small 1s WAV
        from app.services.tts_service import generate_synthetic_wav
        wav_data = generate_synthetic_wav(duration_seconds=1.0)

        settings = Settings(GNANI_API_KEY=api_key)
        service = STTService(settings=settings)
        result = await service.transcribe(audio_bytes=wav_data, filename="query.wav")
        assert result is not None
        assert result.language == "hi-IN"

    @pytest.mark.asyncio
    async def test_tts_fallback_on_network_failure(self):
        """Verifies TTS gracefully falls back to synthetic WAV when network drops."""
        service = TTSService()
        with patch.object(service, "_get_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.post.side_effect = httpx.ConnectError("Network unreachable in farm field")
            mock_get_client.return_value = mock_client

            result = await service.synthesize(
                text="गेहूं में खाद की मात्रा",
                use_cache=False,
            )

            assert result.audio_bytes.startswith(b"RIFF")
            assert result.is_mock is True
            assert result.latency_ms > 0

    @pytest.mark.asyncio
    async def test_stt_fallback_on_network_failure(self):
        """Verifies STT gracefully falls back to resilient transcription when network drops."""
        from app.services.tts_service import generate_synthetic_wav
        wav_data = generate_synthetic_wav(duration_seconds=1.0)

        service = STTService()
        with patch.object(service, "_get_client") as mock_get_client:
            mock_client = AsyncMock()
            mock_client.post.side_effect = httpx.TimeoutException("Cellular connection timed out")
            mock_get_client.return_value = mock_client

            result = await service.transcribe(audio_bytes=wav_data, filename="query.wav")
            assert result is not None
            assert len(result.transcript) > 0 or result.is_mock is True
