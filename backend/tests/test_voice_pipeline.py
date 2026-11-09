"""Comprehensive unit and integration test suite for the Voice Pipeline.

Tests:
1. POST /api/v1/voice/chat end-to-end loop (WAV audio in -> playable audio out)
2. Custom protocol headers (X-Transcript, X-Response-Text, X-Cited-Sources, X-Latency-E2E-Ms, X-Conversation-Id)
3. WebM browser audio format transcode / acceptance
4. Database persistence (Farmer, Conversation, Message, QueryLog)
5. Banned chemical detection (Endosulfan) with CIBRC citation and safety flagging
6. Audio boundary enforcement (empty audio, oversized >30s audio, corrupted non-audio)
7. Coordinate validation (valid coordinates vs. out-of-range HTTP 422)
8. Latency SLA (< 5000ms threshold)
9. Standalone endpoints (/api/v1/voice/transcribe and /api/v1/voice/synthesize)
10. Direct VoiceOrchestrator unit test
"""

import io
import json
import struct
import urllib.parse
import uuid
import wave

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Conversation, Farmer, Message, QueryLog
from app.db.session import get_db
from app.main import app
from app.services.voice_orchestrator import VoiceOrchestrator, VoiceResponse


@pytest_asyncio.fixture(autouse=True)
async def setup_test_db(async_db_session: AsyncSession):
    """Automatically wire active in-memory test database session for all voice tests."""
    app.dependency_overrides[get_db] = lambda: async_db_session
    yield
    app.dependency_overrides.pop(get_db, None)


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
def valid_wav_bytes() -> bytes:
    return make_pcm_wav(1.5)


@pytest.fixture
def oversized_wav_bytes() -> bytes:
    return make_pcm_wav(35.0)


@pytest.fixture
def valid_webm_bytes() -> bytes:
    header = b"\x1a\x45\xdf\xa3\x01\x00\x00\x00\x1f\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04\x42\xf3\x81\x08\x42\x82\x84webm"
    data = b"\x00" * 2048
    return header + data


@pytest.fixture
def corrupted_audio_bytes() -> bytes:
    return b"NOT_AN_AUDIO_FILE_JUST_RANDOM_CORRUPT_BYTES_0123456789!@#$%^&*"


# ==============================================================================
# 1. End-to-End Voice Chat Tests (/api/v1/voice/chat)
# ==============================================================================
@pytest.mark.asyncio
async def test_voice_chat_e2e_valid_wav(async_client: httpx.AsyncClient, valid_wav_bytes: bytes):
    """Verify standard Hindi PCM WAV input returns 200, valid WAV audio, and required custom headers."""
    files = {"audio_file": ("query.wav", valid_wav_bytes, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 200
    assert "audio/wav" in response.headers.get("content-type", "")
    assert len(response.content) > 44
    assert response.content.startswith(b"RIFF")

    # Verify custom headers
    assert "x-transcript" in response.headers
    assert "x-response-text" in response.headers
    assert "x-cited-sources" in response.headers
    assert "x-latency-e2e-ms" in response.headers
    assert "x-conversation-id" in response.headers

    # Decoded text validation
    transcript = urllib.parse.unquote(response.headers["x-transcript"])
    response_text = urllib.parse.unquote(response.headers["x-response-text"])
    assert len(transcript) > 0
    assert len(response_text) > 0

    # Validate JSON cited sources
    sources = json.loads(response.headers["x-cited-sources"])
    assert isinstance(sources, list)
    assert len(sources) > 0
    assert "authority" in sources[0]


@pytest.mark.asyncio
async def test_voice_chat_webm_audio(async_client: httpx.AsyncClient, valid_webm_bytes: bytes):
    """Verify browser WebM audio upload is accepted and returns valid WAV audio."""
    files = {"audio_file": ("mic.webm", valid_webm_bytes, "audio/webm")}
    response = await async_client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 200
    assert "audio/wav" in response.headers.get("content-type", "")
    assert response.content.startswith(b"RIFF")


@pytest.mark.asyncio
async def test_voice_chat_with_coordinates(async_client: httpx.AsyncClient, valid_wav_bytes: bytes):
    """Verify passing valid latitude and longitude integrates weather context."""
    files = {"audio_file": ("geo.wav", valid_wav_bytes, "audio/wav")}
    data = {"latitude": "25.3176", "longitude": "82.9739"}
    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)

    assert response.status_code == 200
    assert "x-transcript" in response.headers
    reply = urllib.parse.unquote(response.headers["x-response-text"])
    assert "मौसम" in reply or "छिड़काव" in reply


@pytest.mark.asyncio
async def test_voice_chat_banned_substance_warning(
    async_client: httpx.AsyncClient, valid_wav_bytes: bytes
):
    """Verify voice query with banned pesticide yields spoken warning and CIBRC citations."""
    audio_with_banned = valid_wav_bytes + b"ENDOSULFAN_VOICE_QUERY"
    files = {"audio_file": ("banned.wav", audio_with_banned, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 200
    reply = urllib.parse.unquote(response.headers["x-response-text"])
    assert "प्रतिबंधित" in reply or "CIBRC" in reply or "गैरकानूनी" in reply

    sources = json.loads(response.headers["x-cited-sources"])
    assert any("CIBRC" in s.get("authority", "") or "CIBRC" in s.get("title", "") for s in sources)


@pytest.mark.asyncio
async def test_voice_chat_latency_sla(async_client: httpx.AsyncClient, valid_wav_bytes: bytes):
    """Verify end-to-end latency is recorded and satisfies SLA threshold (<5000ms)."""
    files = {"audio_file": ("latency.wav", valid_wav_bytes, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 200
    latency_str = response.headers.get("x-latency-e2e-ms", "0")
    latency_val = float(latency_str)
    assert 0.0 < latency_val < 5000.0


# ==============================================================================
# 2. Database Persistence Integration Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_voice_chat_database_persistence(
    async_client: httpx.AsyncClient,
    async_db_session: AsyncSession,
    valid_wav_bytes: bytes,
):
    """Verify voice dialogue turn creates Farmer, Conversation, Message, and QueryLog records."""
    # Wire the active in-memory test DB session into FastAPI
    app.dependency_overrides[get_db] = lambda: async_db_session

    try:
        test_farmer_id = f"farmer_{uuid.uuid4().hex[:8]}"
        files = {"audio_file": ("farmer_query.wav", valid_wav_bytes, "audio/wav")}
        data = {"farmer_id": test_farmer_id}

        response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
        assert response.status_code == 200

        conv_id_str = response.headers.get("x-conversation-id")
        assert conv_id_str is not None
        conv_uuid = uuid.UUID(conv_id_str)

        # Inspect database
        stmt_conv = select(Conversation).where(Conversation.id == conv_uuid)
        res_conv = await async_db_session.execute(stmt_conv)
        conv = res_conv.scalar_one_or_none()
        assert conv is not None
        assert conv.farmer_id is not None

        # Inspect Messages
        stmt_msg = (
            select(Message)
            .where(Message.conversation_id == conv_uuid)
            .order_by(Message.timestamp.asc())
        )
        res_msg = await async_db_session.execute(stmt_msg)
        messages = res_msg.scalars().all()
        assert len(messages) >= 2
        assert messages[0].role == "user"
        assert messages[1].role == "assistant"

        # Inspect QueryLog
        assistant_msg = messages[1]
        stmt_log = select(QueryLog).where(QueryLog.message_id == assistant_msg.id)
        res_log = await async_db_session.execute(stmt_log)
        qlog = res_log.scalar_one_or_none()
        assert qlog is not None
        assert qlog.stt_latency_ms >= 0
        assert qlog.llm_latency_ms >= 0
        assert qlog.tts_latency_ms >= 0
        assert qlog.total_latency_ms >= 0
    finally:
        app.dependency_overrides.pop(get_db, None)


# ==============================================================================
# 3. Audio Boundary and Corner Case Tests
# ==============================================================================
@pytest.mark.asyncio
async def test_voice_chat_empty_audio_rejected(async_client: httpx.AsyncClient):
    """Verify 0-byte audio upload is rejected with HTTP 400."""
    files = {"audio_file": ("empty.wav", b"", "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)
    assert response.status_code == 400
    assert "empty" in response.text.lower()


@pytest.mark.asyncio
async def test_voice_chat_oversized_audio_rejected(
    async_client: httpx.AsyncClient, oversized_wav_bytes: bytes
):
    """Verify audio exceeding 30s limit is rejected with HTTP 400."""
    files = {"audio_file": ("oversized.wav", oversized_wav_bytes, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)
    assert response.status_code == 400
    assert (
        "limit" in response.text.lower()
        or "exceeds" in response.text.lower()
        or "30" in response.text
    )


@pytest.mark.asyncio
async def test_voice_chat_corrupted_audio_rejected(
    async_client: httpx.AsyncClient, corrupted_audio_bytes: bytes
):
    """Verify corrupted non-audio bytes are rejected with HTTP 400."""
    files = {"audio_file": ("garbage.wav", corrupted_audio_bytes, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)
    assert response.status_code == 400
    assert "malformed" in response.text.lower() or "format" in response.text.lower()


@pytest.mark.asyncio
async def test_voice_chat_invalid_coordinates_rejected(
    async_client: httpx.AsyncClient, valid_wav_bytes: bytes
):
    """Verify out-of-range latitude/longitude are rejected with HTTP 422."""
    files = {"audio_file": ("test.wav", valid_wav_bytes, "audio/wav")}
    data = {"latitude": "999.0", "longitude": "-999.0"}
    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
    assert response.status_code == 422


# ==============================================================================
# 4. Standalone Helper Endpoints (/transcribe and /synthesize)
# ==============================================================================
@pytest.mark.asyncio
async def test_transcribe_standalone_endpoint(
    async_client: httpx.AsyncClient, valid_wav_bytes: bytes
):
    """Verify /api/v1/voice/transcribe returns JSON transcript and metadata."""
    files = {"audio_file": ("speech.wav", valid_wav_bytes, "audio/wav")}
    response = await async_client.post("/api/v1/voice/transcribe", files=files)

    assert response.status_code == 200
    data = response.json()
    assert "transcript" in data
    assert "confidence" in data
    assert "language" in data
    assert "latency_ms" in data
    assert len(data["transcript"]) > 0


@pytest.mark.asyncio
async def test_transcribe_standalone_empty_audio_rejected(async_client: httpx.AsyncClient):
    """Verify /api/v1/voice/transcribe rejects empty audio."""
    files = {"audio_file": ("empty.wav", b"", "audio/wav")}
    response = await async_client.post("/api/v1/voice/transcribe", files=files)
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_synthesize_standalone_endpoint(async_client: httpx.AsyncClient):
    """Verify /api/v1/voice/synthesize returns playable WAV audio bytes."""
    payload = {"text": "फसल में संतुलित खाद का उपयोग करें।", "voice_id": "Nalini", "speed": 1.0}
    response = await async_client.post("/api/v1/voice/synthesize", json=payload)

    assert response.status_code == 200
    assert "audio/wav" in response.headers.get("content-type", "")
    assert len(response.content) > 44
    assert response.content.startswith(b"RIFF")


@pytest.mark.asyncio
async def test_synthesize_standalone_empty_text_rejected(async_client: httpx.AsyncClient):
    """Verify /api/v1/voice/synthesize rejects empty or whitespace-only text."""
    payload = {"text": "   "}
    response = await async_client.post("/api/v1/voice/synthesize", json=payload)
    assert response.status_code == 400


# ==============================================================================
# 5. Direct VoiceOrchestrator Unit Test
# ==============================================================================
@pytest.mark.asyncio
async def test_voice_orchestrator_unit(valid_wav_bytes: bytes):
    """Direct unit test of VoiceOrchestrator process_voice_query."""
    orchestrator = VoiceOrchestrator()
    res = await orchestrator.process_voice_query(
        audio_bytes=valid_wav_bytes,
        filename="test.wav",
        latitude=25.31,
        longitude=82.97,
    )
    assert isinstance(res, VoiceResponse)
    assert len(res.audio_bytes) > 44
    assert res.audio_bytes.startswith(b"RIFF")
    assert res.stt_latency_ms >= 0
    assert res.llm_latency_ms >= 0
    assert res.tts_latency_ms >= 0
    assert res.total_latency_ms >= 0
    assert len(res.transcript) > 0
    assert len(res.response_text) > 0
    assert len(res.cited_sources) > 0
