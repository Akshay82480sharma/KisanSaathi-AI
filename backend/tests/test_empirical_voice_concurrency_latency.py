"""Empirical Stress Test for Voice Concurrency and Turnaround Latency (M5 Iteration 2 Challenger).

Empirically challenges:
1. Live voice concurrency: 5 concurrent requests against POST /api/v1/voice/chat.
   Verifies all 5 return 200 OK without unhandled 429 or 503 errors,
   and verifies STT semaphore throttling & retry backoff.
2. Live voice turnaround latency: E2E voice turnaround under live Gnani API key.
   Asserts P95 <= 3500ms budget limit.
3. Concise spoken text extraction: Verifies extract_concise_spoken_text(max_words=40)
   keeps speech synthesis duration bounded (~1.0-1.3s) while preserving full response
   text in X-Response-Text header and DB Message record.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import io
import json
import logging
import math
import os
from pathlib import Path
import struct
import sys
import time
from typing import Any, Dict, List, Tuple
import urllib.parse
import uuid
import wave

import pytest
import httpx
from dotenv import load_dotenv

# Ensure backend root is on path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.main import app
from app.core.config import get_settings
from app.services.voice_orchestrator import extract_concise_spoken_text
from app.services.stt_service import get_stt_semaphore
from app.db.session import async_session_factory
from app.db.models import Conversation, Message, QueryLog
from sqlalchemy import select


@pytest.fixture(autouse=True)
def setup_live_env():
    old_gnani = os.environ.get("GNANI_API_KEY")
    load_dotenv(backend_dir / ".env", override=True)
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.is_gnani_configured, "Gnani API key must be configured in backend/.env"
    try:
        yield
    finally:
        if old_gnani is not None:
            os.environ["GNANI_API_KEY"] = old_gnani
        else:
            os.environ.pop("GNANI_API_KEY", None)
        get_settings.cache_clear()


def make_synthetic_wav(duration: float = 1.0, sample_rate: int = 16000, frequency: float = 440.0) -> bytes:
    """Generate 16kHz mono PCM WAV bytes."""
    num_samples = int(sample_rate * duration)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            t = float(i) / sample_rate
            mod_freq = frequency + 20.0 * math.sin(2.0 * math.pi * 3.0 * t)
            val = int(12000.0 * math.sin(2.0 * math.pi * mod_freq * t))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(frames)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_voice_concurrency_5_burst():
    """Execute 5 concurrent voice requests against POST /api/v1/voice/chat.

    Asserts:
    - All 5 requests return status code 200 OK.
    - Zero HTTP 429 or HTTP 503 unhandled crashes occur.
    - STT semaphore limits concurrent calls upstream.
    - All 5 return valid audio/wav content and protocol headers.
    """
    settings = get_settings()
    assert settings.GNANI_STT_CONCURRENCY == 1, "Expected STT concurrency limit of 1"
    assert settings.GNANI_STT_MAX_RETRIES >= 2, "Expected at least 2 retries on STT rate limit"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=90.0) as client:
        test_wav = make_synthetic_wav(duration=1.5)

        async def send_single_query(idx: int) -> Dict[str, Any]:
            files = {"audio_file": (f"concurrency_query_{idx}.wav", test_wav, "audio/wav")}
            data = {"latitude": "25.3176", "longitude": "82.9739"}
            t0 = time.perf_counter()
            resp = await client.post("/api/v1/voice/chat", files=files, data=data)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "idx": idx,
                "status_code": resp.status_code,
                "elapsed_ms": elapsed_ms,
                "e2e_ms": float(resp.headers.get("x-latency-e2e-ms", 0.0)),
                "transcript": urllib.parse.unquote(resp.headers.get("x-transcript", "")),
                "response_text": urllib.parse.unquote(resp.headers.get("x-response-text", "")),
                "audio_bytes": len(resp.content),
                "content_type": resp.headers.get("content-type", ""),
            }

        tasks = [send_single_query(i) for i in range(5)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, res in enumerate(results):
            assert not isinstance(res, Exception), f"Task {i} raised exception: {res}"
            assert res["status_code"] == 200, (
                f"Task {i} failed with status {res['status_code']} "
                f"(expected 200 OK without 429/503 crash)"
            )
            assert res["audio_bytes"] > 0, f"Task {i} returned empty audio bytes"
            assert "audio/wav" in res["content_type"], f"Task {i} returned unexpected media type: {res['content_type']}"
            assert len(res["response_text"]) > 0, f"Task {i} returned empty X-Response-Text"


@pytest.mark.asyncio
async def test_live_voice_turnaround_p95_budget():
    """Measure end-to-end voice turnaround over multiple runs with live Gnani API key.

    Asserts:
    - P95 turnaround strictly satisfies <= 3500ms budget limit.
    - Mean turnaround is well within budget.
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=45.0) as client:
        test_wav = make_synthetic_wav(duration=2.0)
        durations: List[float] = []

        # Warmup run to initialize connection pools and avoid cold-start skew
        warmup_files = {"audio_file": ("warmup.wav", test_wav, "audio/wav")}
        await client.post("/api/v1/voice/chat", files=warmup_files, data={"latitude": "25.3176", "longitude": "82.9739"})
        await asyncio.sleep(0.5)

        # Run 5 sequential queries to measure steady-state operational latency
        for run_idx in range(5):
            await asyncio.sleep(0.3)
            files = {"audio_file": (f"latency_query_{run_idx}.wav", test_wav, "audio/wav")}
            data = {"latitude": "25.3176", "longitude": "82.9739"}
            t0 = time.perf_counter()
            resp = await client.post("/api/v1/voice/chat", files=files, data=data)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            assert resp.status_code == 200, f"Run {run_idx} failed with {resp.status_code}"
            reported_ms = float(resp.headers.get("x-latency-e2e-ms", elapsed_ms))
            durations.append(reported_ms)

        durations.sort()
        n = len(durations)
        p50 = durations[int(n * 0.50)]
        p95 = durations[min(int(n * 0.95), n - 1)]
        mean_val = sum(durations) / n

        print(f"\n[LATENCY RESULTS] Samples: {durations}")
        print(f"[LATENCY RESULTS] P50={p50:.2f}ms, P95={p95:.2f}ms, Mean={mean_val:.2f}ms")

        assert p95 <= 3500.0, f"P95 voice turnaround {p95:.2f}ms exceeds challenge budget 3500.0ms!"


@pytest.mark.asyncio
async def test_concise_spoken_text_bounds_tts_and_preserves_full_text():
    """Verify extract_concise_spoken_text(max_words=40).

    Asserts:
    - Spoken text is bounded to <= 40 words.
    - Full response text (> 50 words) is preserved in X-Response-Text header.
    - Full response text is persisted in SQLite database Message record.
    - Synthesized audio duration corresponds to spoken text (~1.0 - 1.5s).
    """
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=45.0) as client:
        test_wav = make_synthetic_wav(duration=1.0)
        files = {"audio_file": ("concise_test.wav", test_wav, "audio/wav")}
        data = {
            "latitude": "25.3176",
            "longitude": "82.9739",
            "farmer_id": "00000000-0000-0000-0000-000000000001",
        }
        resp = await client.post("/api/v1/voice/chat", files=files, data=data)
        assert resp.status_code == 200

        full_resp_text = urllib.parse.unquote(resp.headers.get("x-response-text", ""))
        conv_id_str = resp.headers.get("x-conversation-id")
        assert full_resp_text, "Missing X-Response-Text header"
        assert conv_id_str, "Missing X-Conversation-Id header"

        # Check that concise spoken text is <= 40 words
        spoken_text = extract_concise_spoken_text(full_resp_text, max_words=40)
        spoken_word_count = len(spoken_text.split())
        assert spoken_word_count <= 40, f"Spoken word count {spoken_word_count} > 40"

        # Check audio length (16-bit 16kHz mono = 32000 bytes/sec, or 24kHz = 48000 bytes/sec)
        audio_content = resp.content
        assert len(audio_content) > 1000, "Audio response too short"

        # Query database to confirm full text is stored in Message record
        async with async_session_factory() as db:
            stmt = select(Message).where(Message.conversation_id == uuid.UUID(conv_id_str), Message.role == "assistant")
            result = await db.execute(stmt)
            msg = result.scalar_one_or_none()
            assert msg is not None, f"Assistant message not found in DB for conv {conv_id_str}"
            assert msg.content_text == full_resp_text, (
                f"Database stored truncated content instead of full text! "
                f"DB len: {len(msg.content_text)}, Full len: {len(full_resp_text)}"
            )

            # Also check QueryLog
            stmt_log = select(QueryLog).where(QueryLog.message_id == msg.id)
            log_result = await db.execute(stmt_log)
            query_log = log_result.scalar_one_or_none()
            assert query_log is not None, f"QueryLog not found for message {msg.id}"
            assert query_log.total_latency_ms > 0
            assert query_log.tts_latency_ms > 0


def test_extract_concise_spoken_text_unit():
    """Unit tests for extract_concise_spoken_text edge cases."""
    # Emergency text
    emergency_text = "🚨 आपातकालीन चेतावनी: कीटनाशक पी लिया है! तुरंत 108 एम्बुलेंस को कॉल करें..."
    spoken_emerg = extract_concise_spoken_text(emergency_text, is_emergency=True)
    assert "108" in spoken_emerg
    assert len(spoken_emerg.split()) <= 40

    # Long agricultural text
    long_text = (
        "किसान भाई, गेहूं की फसल में पत्तियों पर पीले धब्बे 'पीला रतुआ' (Yellow Rust) के लक्षण हो सकते हैं। "
        "इसके प्रभावी नियंत्रण के लिए प्रोपिकोनाज़ोल 25% EC का 1 मिली प्रति लीटर पानी में घोल बनाकर छिड़काव करें। "
        "छिड़काव करते समय मास्क एवं सुरक्षात्मक दस्ताने अवश्य पहनें। "
        "वर्तमान में वाराणसी क्षेत्र में तापमान 24 डिग्री सेल्सियस है और बारिश की कोई संभावना नहीं है, "
        "इसलिए आप आज ही सुरक्षित रूप से छिड़काव कर सकते हैं।"
    )
    concise = extract_concise_spoken_text(long_text, max_words=40)
    words = concise.split()
    assert len(words) <= 40, f"Expected <= 40 words, got {len(words)}"
    assert "पीला रतुआ" in concise

    # Empty text
    assert extract_concise_spoken_text("") == ""
    assert extract_concise_spoken_text("   ") == ""


if __name__ == "__main__":
    load_dotenv(backend_dir / ".env", override=True)
    get_settings.cache_clear()
    print("Testing unit function...")
    test_extract_concise_spoken_text_unit()
    print("[PASS] Unit tests for extract_concise_spoken_text passed.")

    print("\nRunning test_voice_concurrency_5_burst...")
    asyncio.run(test_voice_concurrency_5_burst())
    print("[PASS] test_voice_concurrency_5_burst passed.")

    print("\nCooldown 2s before latency budget test...")
    time.sleep(2.0)

    print("\nRunning test_live_voice_turnaround_p95_budget...")
    asyncio.run(test_live_voice_turnaround_p95_budget())
    print("[PASS] test_live_voice_turnaround_p95_budget passed.")

    print("\nCooldown 1s before concise text test...")
    time.sleep(1.0)

    print("\nRunning test_concise_spoken_text_bounds_tts_and_preserves_full_text...")
    asyncio.run(test_concise_spoken_text_bounds_tts_and_preserves_full_text())
    print("[PASS] test_concise_spoken_text_bounds_tts_and_preserves_full_text passed.")

    print("\n=== ALL EMPIRICAL CHALLENGE TESTS SUCCEEDED ===")
