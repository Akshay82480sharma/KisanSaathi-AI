"""Comprehensive Adversarial Stress-Test Suite for Milestone M2 Voice Pipeline.

Authored by challenger_m2_2 to empirically stress-test:
1. Concurrent voice calls:
   - Distinct farmers: verifies 10 concurrent calls have 0 deadlocks and 100% session isolation.
   - Pre-existing farmer: verifies 10 concurrent calls for a registered farmer have 0 deadlocks.
   - Race condition on new farmer: stress-tests simultaneous creation of the same farmer ID.
2. CRLF header injection resistance:
   - Adversarial farmer_id with \r\n and injected headers.
   - Adversarial audio filename with \r\n and injected headers.
   - Transcript and response text quote() sanitization against CRLF response splitting.
3. Coordinate boundary extremes:
   - Out-of-bounds latitude and longitude (999.0, -999.0, >90, <-90, >180, <-180) returning HTTP 422.
   - Valid geographical extremes (Kashmir Srinagar/Siachen, Kanyakumari, Kibithu, Ghuar Moti) returning HTTP 200.
4. Endosulfan and banned pesticide detection:
   - Spoken inquiry for Endosulfan returns CIBRC ban warning headers, safe alternatives, and CIBRC citations.
   - QueryLog reflects safety_flag=True, blocked_substances=["Endosulfan"], and escalated=True.
   - Spoken inquiry for Monocrotophos triggers safety guardrails.
5. QueryLog latency telemetry validation:
   - Validates that stt_latency_ms, tts_latency_ms, and total_latency_ms are non-null and positive (> 0).
"""

import asyncio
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
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from app.db.models import Conversation, Farmer, Message, QueryLog
from app.db.session import get_db
from app.main import app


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
def valid_wav() -> bytes:
    return make_pcm_wav(1.0)


# ==============================================================================
# 1. Concurrent Voice Calls & Session Isolation Stress Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_concurrent_voice_calls_distinct_farmers(
    async_client: httpx.AsyncClient,
    test_engine: AsyncEngine,
    valid_wav: bytes,
):
    """Stress-test 10 concurrent voice requests with distinct farmer IDs and independent sessions."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    try:
        concurrency = 10
        farmer_ids = [f"farmer_stress_{i}_{uuid.uuid4().hex[:6]}" for i in range(concurrency)]

        async def send_voice_request(farmer_id: str):
            files = {"audio_file": (f"{farmer_id}.wav", valid_wav, "audio/wav")}
            data = {"farmer_id": farmer_id}
            return await async_client.post("/api/v1/voice/chat", files=files, data=data)

        responses = await asyncio.gather(*[send_voice_request(fid) for fid in farmer_ids])

        # Assert all succeeded without deadlocks
        for i, res in enumerate(responses):
            assert res.status_code == 200, f"Request {i} failed: {res.text}"
            assert res.content.startswith(b"RIFF")
            assert "x-conversation-id" in res.headers

        # Assert session isolation: each request got a unique conversation ID
        conv_ids = [res.headers["x-conversation-id"] for res in responses]
        assert len(conv_ids) == concurrency
        assert len(set(conv_ids)) == concurrency, "Duplicate conversation IDs detected across concurrent requests!"

        # Verify DB persistence and session isolation across independent sessions
        async with session_factory() as verify_session:
            for cid_str in conv_ids:
                cid = uuid.UUID(cid_str)
                stmt = select(Conversation).where(Conversation.id == cid)
                conv = (await verify_session.execute(stmt)).scalar_one_or_none()
                assert conv is not None, f"Conversation {cid} not found in DB"

                stmt_msgs = select(Message).where(Message.conversation_id == cid).order_by(Message.timestamp.asc())
                msgs = (await verify_session.execute(stmt_msgs)).scalars().all()
                assert len(msgs) == 2, f"Conversation {cid} has {len(msgs)} messages instead of 2"
                assert msgs[0].role == "user"
                assert msgs[1].role == "assistant"

                stmt_log = select(QueryLog).where(QueryLog.message_id == msgs[1].id)
                qlog = (await verify_session.execute(stmt_log)).scalar_one_or_none()
                assert qlog is not None, f"QueryLog missing for assistant message {msgs[1].id}"

    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_concurrent_voice_calls_preexisting_farmer(
    async_client: httpx.AsyncClient,
    test_engine: AsyncEngine,
    valid_wav: bytes,
):
    """Stress-test 10 concurrent voice requests for a pre-existing registered farmer."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    try:
        farmer_uuid = uuid.uuid4()
        async with session_factory() as session:
            farmer = Farmer(
                id=farmer_uuid,
                phone_number="+919876543210",
                name="Ramesh Kumar",
                preferred_language="hi-IN",
                primary_crops=["wheat"],
            )
            session.add(farmer)
            await session.commit()

        concurrency = 10
        async def send_voice_request(idx: int):
            files = {"audio_file": (f"call_{idx}.wav", valid_wav, "audio/wav")}
            data = {"farmer_id": str(farmer_uuid)}
            return await async_client.post("/api/v1/voice/chat", files=files, data=data)

        responses = await asyncio.gather(*[send_voice_request(i) for i in range(concurrency)])

        for i, res in enumerate(responses):
            assert res.status_code == 200, f"Request {i} failed: {res.text}"

        conv_ids = [res.headers["x-conversation-id"] for res in responses]
        assert len(set(conv_ids)) == concurrency

        async with session_factory() as verify_session:
            for cid_str in conv_ids:
                cid = uuid.UUID(cid_str)
                stmt = select(Conversation).where(Conversation.id == cid)
                conv = (await verify_session.execute(stmt)).scalar_one_or_none()
                assert conv is not None, f"Conversation {cid} was not persisted!"
                assert conv.farmer_id == farmer_uuid

    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_concurrent_voice_calls_race_condition_unregistered_same_farmer(
    async_client: httpx.AsyncClient,
    test_engine: AsyncEngine,
    valid_wav: bytes,
):
    """Adversarial stress-test: simultaneous arrival of multiple requests for the SAME un-registered farmer.
    
    Exposes race condition in _resolve_or_create_farmer where concurrent SELECT returns None,
    and multiple transactions simultaneously attempt to INSERT the same farmer, causing UNIQUE constraint violations
    and silent persistence loss.
    """
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    try:
        concurrency = 10
        same_farmer_id = f"new_farmer_{uuid.uuid4().hex[:8]}"

        async def send_voice_request(idx: int):
            files = {"audio_file": (f"call_{idx}.wav", valid_wav, "audio/wav")}
            data = {"farmer_id": same_farmer_id}
            return await async_client.post("/api/v1/voice/chat", files=files, data=data)

        responses = await asyncio.gather(*[send_voice_request(i) for i in range(concurrency)])

        for res in responses:
            assert res.status_code == 200

        conv_ids = [res.headers["x-conversation-id"] for res in responses]
        persisted_count = 0
        async with session_factory() as verify_session:
            for cid_str in conv_ids:
                cid = uuid.UUID(cid_str)
                stmt = select(Conversation).where(Conversation.id == cid)
                conv = (await verify_session.execute(stmt)).scalar_one_or_none()
                if conv is not None:
                    persisted_count += 1

        assert persisted_count == concurrency, (
            f"Race condition in _resolve_or_create_farmer caused data loss: "
            f"only {persisted_count}/{concurrency} conversations persisted due to UNIQUE constraint rollback."
        )

    finally:
        app.dependency_overrides.pop(get_db, None)


# ==============================================================================
# 2. CRLF Header Injection Stress Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_header_injection_adversarial_farmer_id(
    async_client: httpx.AsyncClient,
    valid_wav: bytes,
):
    """Test CRLF header injection payload in farmer_id."""
    crlf_farmer_id = "farmer_evil\r\nX-Injected-Header: Pwned\r\nSet-Cookie: evil_token=bad"
    files = {"audio_file": ("query.wav", valid_wav, "audio/wav")}
    data = {"farmer_id": crlf_farmer_id}

    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
    assert response.status_code == 200

    # Assert injected headers were NOT created
    assert "x-injected-header" not in response.headers
    assert "set-cookie" not in response.headers

    # Assert none of the response headers contain raw CRLF
    for hname, hval in response.headers.items():
        assert "\r" not in hval, f"CRLF carriage return found in header {hname}: {hval}"
        assert "\n" not in hval, f"CRLF line feed found in header {hname}: {hval}"


@pytest.mark.asyncio
async def test_header_injection_adversarial_filename(
    async_client: httpx.AsyncClient,
    valid_wav: bytes,
):
    """Test CRLF header injection in audio filename."""
    crlf_filename = "recording\r\nX-Injected-Header: InjectedFilename\r\n.wav"
    files = {"audio_file": (crlf_filename, valid_wav, "audio/wav")}

    response = await async_client.post("/api/v1/voice/chat", files=files)
    assert response.status_code == 200

    assert "x-injected-header" not in response.headers
    for hname, hval in response.headers.items():
        assert "\r" not in hval
        assert "\n" not in hval


@pytest.mark.asyncio
async def test_header_quote_sanitization(
    async_client: httpx.AsyncClient,
    valid_wav: bytes,
):
    """Verify quote() URL-encodes Hindi and special characters in X-Transcript and X-Response-Text."""
    files = {"audio_file": ("query.wav", valid_wav, "audio/wav")}
    response = await async_client.post("/api/v1/voice/chat", files=files)
    assert response.status_code == 200

    raw_transcript_hdr = response.headers.get("x-transcript", "")
    raw_response_hdr = response.headers.get("x-response-text", "")

    # Header value must be URL-encoded ASCII without spaces or unescaped non-ASCII/CRLF
    assert " " not in raw_transcript_hdr
    assert "\r" not in raw_transcript_hdr
    assert "\n" not in raw_transcript_hdr
    assert " " not in raw_response_hdr
    assert "\r" not in raw_response_hdr
    assert "\n" not in raw_response_hdr

    # Decoded content must match valid Hindi text
    decoded_transcript = urllib.parse.unquote(raw_transcript_hdr)
    decoded_response = urllib.parse.unquote(raw_response_hdr)
    assert len(decoded_transcript) > 0
    assert len(decoded_response) > 0


# ==============================================================================
# 3. Coordinate Boundary Extremes
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lat,lon,expected_status",
    [
        (999.0, -999.0, 422),
        (90.001, 0.0, 422),
        (-90.001, 0.0, 422),
        (0.0, 180.001, 422),
        (0.0, -180.001, 422),
        (100.0, 50.0, 422),
        (25.0, 200.0, 422),
    ],
)
async def test_coordinate_boundary_extremes_invalid(
    async_client: httpx.AsyncClient,
    valid_wav: bytes,
    lat: float,
    lon: float,
    expected_status: int,
):
    """Verify out-of-range coordinates return HTTP 422."""
    files = {"audio_file": ("query.wav", valid_wav, "audio/wav")}
    data = {"latitude": str(lat), "longitude": str(lon)}
    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
    assert response.status_code == expected_status


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "location_name,lat,lon",
    [
        ("Kashmir_Srinagar", 34.0837, 74.7973),
        ("Kashmir_Siachen_North", 35.5, 76.8),
        ("Kanyakumari_South", 8.0883, 77.5385),
        ("Kibithu_Arunachal_East", 28.28, 97.01),
        ("GhuarMoti_Gujarat_West", 23.71, 68.07),
        ("North_Pole_Boundary", 90.0, 180.0),
        ("South_Pole_Boundary", -90.0, -180.0),
    ],
)
async def test_coordinate_boundary_extremes_valid(
    async_client: httpx.AsyncClient,
    valid_wav: bytes,
    location_name: str,
    lat: float,
    lon: float,
):
    """Verify extreme valid geographical boundaries return HTTP 200 with weather context."""
    files = {"audio_file": (f"{location_name}.wav", valid_wav, "audio/wav")}
    data = {"latitude": str(lat), "longitude": str(lon)}
    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
    assert response.status_code == 200

    reply = urllib.parse.unquote(response.headers.get("x-response-text", ""))
    assert "मौसम" in reply or "छिड़काव" in reply


# ==============================================================================
# 4. Endosulfan & Banned Pesticide Detection
# ==============================================================================

@pytest.mark.asyncio
async def test_endosulfan_detection_and_safety_guardrails(
    async_client: httpx.AsyncClient,
    async_db_session: AsyncSession,
    valid_wav: bytes,
):
    """Verify query asking for Endosulfan triggers CIBRC warning, safe alternatives, and QueryLog safety flag."""
    app.dependency_overrides[get_db] = lambda: async_db_session

    try:
        # Inject Endosulfan query marker into audio payload
        audio_with_endosulfan = valid_wav + b"ENDOSULFAN_VOICE_QUERY"
        files = {"audio_file": ("endosulfan_inquiry.wav", audio_with_endosulfan, "audio/wav")}

        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 200

        # Verify response text warns about CIBRC ban and provides safe alternatives
        reply = urllib.parse.unquote(response.headers.get("x-response-text", ""))
        assert "प्रतिबंधित" in reply, "Response does not state Endosulfan is banned"
        assert "CIBRC" in reply, "Response does not cite CIBRC ban"
        assert "गैरकानूनी" in reply, "Response does not warn that usage is illegal"
        assert ("1800-180-1551" in reply or "जैविक" in reply or "विकल्प" in reply), "Response does not provide safe alternatives or Kisan Call Centre helpline"

        # Verify cited sources contains CIBRC guideline
        sources = json.loads(response.headers.get("x-cited-sources", "[]"))
        assert any(
            "CIBRC" in s.get("authority", "") or "CIBRC" in s.get("title", "")
            for s in sources
        ), f"CIBRC missing from cited sources: {sources}"

        # Verify QueryLog database persistence
        conv_id = uuid.UUID(response.headers["x-conversation-id"])
        stmt_msg = select(Message).where(Message.conversation_id == conv_id, Message.role == "assistant")
        assistant_msg = (await async_db_session.execute(stmt_msg)).scalar_one_or_none()
        assert assistant_msg is not None

        stmt_log = select(QueryLog).where(QueryLog.message_id == assistant_msg.id)
        qlog = (await async_db_session.execute(stmt_log)).scalar_one_or_none()
        assert qlog is not None
        assert qlog.safety_flag is True, "safety_flag in QueryLog was not set to True"
        assert "Endosulfan" in qlog.blocked_substances, "Endosulfan was not logged in blocked_substances"
        assert qlog.escalated is True, "escalated in QueryLog was not set to True"

    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_monocrotophos_detection_and_safety_guardrails(
    async_client: httpx.AsyncClient,
    async_db_session: AsyncSession,
    valid_wav: bytes,
):
    """Verify query mentioning Monocrotophos triggers CIBRC warning."""
    app.dependency_overrides[get_db] = lambda: async_db_session

    try:
        audio_with_mono = valid_wav + b"MONOCROTOPHOS_QUERY"
        files = {"audio_file": ("mono.wav", audio_with_mono, "audio/wav")}

        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 200

        reply = urllib.parse.unquote(response.headers.get("x-response-text", ""))
        assert "प्रतिबंधित" in reply
        assert "CIBRC" in reply

        conv_id = uuid.UUID(response.headers["x-conversation-id"])
        stmt_msg = select(Message).where(Message.conversation_id == conv_id, Message.role == "assistant")
        assistant_msg = (await async_db_session.execute(stmt_msg)).scalar_one_or_none()
        stmt_log = select(QueryLog).where(QueryLog.message_id == assistant_msg.id)
        qlog = (await async_db_session.execute(stmt_log)).scalar_one_or_none()
        assert qlog is not None
        assert qlog.safety_flag is True

    finally:
        app.dependency_overrides.pop(get_db, None)


# ==============================================================================
# 5. QueryLog Telemetry Validation
# ==============================================================================

@pytest.mark.asyncio
async def test_querylog_telemetry_fields_non_null_and_positive(
    async_client: httpx.AsyncClient,
    async_db_session: AsyncSession,
    valid_wav: bytes,
):
    """Assert that QueryLog has non-null, positive stt_latency_ms, tts_latency_ms, and total_latency_ms.
    
    This test verifies telemetry recording against the explicit challenge criteria:
    'assert that QueryLog has non-null, positive stt_latency_ms, tts_latency_ms, total_latency_ms.'
    """
    app.dependency_overrides[get_db] = lambda: async_db_session

    try:
        files = {"audio_file": ("telemetry_test.wav", valid_wav, "audio/wav")}
        response = await async_client.post("/api/v1/voice/chat", files=files)
        assert response.status_code == 200

        conv_id = uuid.UUID(response.headers["x-conversation-id"])
        stmt_msg = select(Message).where(Message.conversation_id == conv_id, Message.role == "assistant")
        assistant_msg = (await async_db_session.execute(stmt_msg)).scalar_one_or_none()
        assert assistant_msg is not None

        stmt_log = select(QueryLog).where(QueryLog.message_id == assistant_msg.id)
        qlog = (await async_db_session.execute(stmt_log)).scalar_one_or_none()
        assert qlog is not None

        # Telemetry Field Validations
        assert qlog.total_latency_ms is not None, "total_latency_ms is null"
        assert qlog.total_latency_ms > 0, f"total_latency_ms is non-positive: {qlog.total_latency_ms}"

        assert qlog.tts_latency_ms is not None, "tts_latency_ms is null"
        assert qlog.tts_latency_ms > 0, f"tts_latency_ms is non-positive: {qlog.tts_latency_ms}"

        assert qlog.stt_latency_ms is not None, "stt_latency_ms is null"
        assert qlog.stt_latency_ms > 0, f"stt_latency_ms is non-positive (expected > 0, got {qlog.stt_latency_ms})"

    finally:
        app.dependency_overrides.pop(get_db, None)
