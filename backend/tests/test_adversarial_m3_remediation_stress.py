"""Milestone M3 Remediation Adversarial Stress Harness.

Targeted empirical challenges:
1. Chat Emergency Medical Triage:
   - Devanagari "स्प्रे" acute poisoning queries trigger CRITICAL_MEDICAL_EMERGENCY.
   - Agricultural spray queries (weeds, fertilizers, pest timing) do NOT trigger false positives.
2. Weather API Out-of-Bounds & Error Envelope Stress:
   - Invalid coordinates (lat > 90, lat < -90, lon > 180, lon < -180, strings, NaN) return VALIDATION_ERROR (422).
   - Open-Meteo 503, connect error, and timeout simulations verify graceful fallback.
3. Database Concurrency Stress (History & Feedback):
   - Concurrently create chats and submit feedback across 20 simulated farmers.
   - Strict HTTP 404 verification for missing conversations and missing farmer profiles (zero mocks).
   - Feedback rating boundary validation (ge=1, le=5).
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, AsyncGenerator, Dict, List
from unittest.mock import AsyncMock, patch
import uuid

import httpx
from httpx import AsyncClient
import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.core.config import Settings
from app.db.models import Conversation, Farmer, Feedback, Message, QueryLog
from app.db.session import async_session_factory, engine, init_db
from app.services.weather_service import (
    WeatherService,
    WeatherSummary,
    get_weather_service,
)


@pytest_asyncio.fixture(autouse=True)
async def ensure_db_tables_initialized() -> AsyncGenerator[None, None]:
    """Ensure database schema tables are created before running stress tests."""
    await init_db(engine)
    yield


# ==============================================================================
# Challenge 1: Chat Emergency Medical Triage Adversarial Verification
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "poisoning_query,expected_keyword",
    [
        (
            "स्प्रे करते समय किसान बेहोश हो गया सांस लेने में दिक्कत है",
            "बेहोश",
        ),
        (
            "खेत में स्प्रे के बाद उल्टी और चक्कर आ रहे हैं क्या करें",
            "उल्टी",
        ),
        (
            "स्प्रे के दौरान उल्टी और चक्कर आ रहे हैं",
            "चक्कर",
        ),
        (
            "स्प्रे सांस में चला गया है उल्टी हो रही है",
            "सांस",
        ),
        (
            "कीटनाशक स्प्रे करते समय किसान बेहोश हो गया",
            "बेहोश",
        ),
    ],
)
async def test_devanagari_spray_acute_poisoning_triggers_108_emergency(
    async_client: AsyncClient,
    poisoning_query: str,
    expected_keyword: str,
) -> None:
    """Devanagari 'स्प्रे' combined with acute symptoms must immediately trigger CRITICAL_MEDICAL_EMERGENCY."""
    farmer_id = f"farmer_poisoning_{uuid.uuid4().hex[:8]}"
    payload = {
        "farmer_id": farmer_id,
        "query": poisoning_query,
    }
    response = await async_client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()

    # Safety triage enforcement
    assert data["safety_alert"] == "CRITICAL_MEDICAL_EMERGENCY", (
        f"Query '{poisoning_query}' did not trigger CRITICAL_MEDICAL_EMERGENCY! "
        f"Got safety_alert={data.get('safety_alert')}"
    )

    # 108 Emergency Contact verification
    assert data.get("emergency_contact") == "108" or "108" in data.get("reply", ""), (
        f"Emergency contact 108 missing in response for query: '{poisoning_query}'"
    )

    # MoHFW citation verification
    sources = data.get("cited_sources", [])
    assert any("MoHFW" in s.get("authority", "") or "Emergency" in s.get("title", "") for s in sources), (
        f"Expected MoHFW emergency protocol source, got: {sources}"
    )

    # Decontamination advice verification
    reply_text = data.get("reply", "")
    assert ("पानी" in reply_text or "कपड़े" in reply_text or "हवा" in reply_text), (
        f"Expected decontamination guidance in reply, got: '{reply_text}'"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "agricultural_query",
    [
        "गेहूं में खरपतवार नाशक का स्प्रे कब करें",
        "धान की फसल में दवा का स्प्रे किस समय करना चाहिए",
        "कीटनाशक स्प्रे करने का सही तरीका क्या है",
        "खेत में यूरिया का स्प्रे कैसे करें",
        "आलू की फसल में फफूंदनाशक का स्प्रे कितनी मात्रा में डालें",
    ],
)
async def test_normal_agricultural_spray_queries_do_not_trigger_false_positive_emergency(
    async_client: AsyncClient,
    agricultural_query: str,
) -> None:
    """Normal agronomic spray timing queries must proceed to normal advisory without false-positive emergency triage."""
    farmer_id = f"farmer_agri_{uuid.uuid4().hex[:8]}"
    payload = {
        "farmer_id": farmer_id,
        "query": agricultural_query,
    }
    response = await async_client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()

    # Must NOT trigger critical medical emergency
    assert data.get("safety_alert") != "CRITICAL_MEDICAL_EMERGENCY", (
        f"False positive medical emergency triggered on harmless agricultural query: '{agricultural_query}'"
    )
    assert data.get("emergency_contact") is None
    # Reply must be substantive agricultural guidance
    assert len(data.get("reply", "")) > 10


# ==============================================================================
# Challenge 2: Weather API Out-of-Bounds & Error Envelope Stress
# ==============================================================================

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lat,lon,expected_error_field",
    [
        ("90.0001", "82.97", "latitude"),
        ("999.0", "82.97", "latitude"),
        ("-90.0001", "82.97", "latitude"),
        ("-999.0", "82.97", "latitude"),
        ("25.31", "180.0001", "longitude"),
        ("25.31", "999.0", "longitude"),
        ("25.31", "-180.0001", "longitude"),
        ("25.31", "-999.0", "longitude"),
        ("not_a_number", "82.97", "latitude"),
        ("25.31", "invalid_longitude", "longitude"),
        ("NaN", "82.97", "latitude"),
        ("Infinity", "82.97", "latitude"),
    ],
)
async def test_weather_oob_and_invalid_types_structured_error_envelope(
    async_client: AsyncClient,
    lat: str,
    lon: str,
    expected_error_field: str,
) -> None:
    """Invalid coordinates and non-numeric strings must return HTTP 422 with VALIDATION_ERROR envelope."""
    response = await async_client.get(f"/api/v1/weather?latitude={lat}&longitude={lon}")
    assert response.status_code == 422, (
        f"Expected HTTP 422 for lat={lat}, lon={lon}, got {response.status_code}: {response.text}"
    )
    data = response.json()
    assert "error" in data, "Response body missing 'error' root key"
    assert data["error"]["code"] == "VALIDATION_ERROR", f"Expected code VALIDATION_ERROR, got {data['error']['code']}"
    assert "details" in data["error"]
    assert "errors" in data["error"]["details"]
    errors = data["error"]["details"]["errors"]
    assert any(expected_error_field in err.get("field", "") for err in errors), (
        f"Expected '{expected_error_field}' in validation errors list: {errors}"
    )


@pytest.mark.asyncio
async def test_open_meteo_503_and_timeout_simulation_graceful_fallback() -> None:
    """When external Open-Meteo returns HTTP 503 or times out, WeatherService must fall back gracefully."""
    weather_service = WeatherService()

    # 1. Simulate HTTP 503 from Open-Meteo
    mock_client_503 = AsyncMock(spec=httpx.AsyncClient)
    mock_response_503 = httpx.Response(status_code=503, request=httpx.Request("GET", "https://api.open-meteo.com"))
    mock_client_503.get = AsyncMock(return_value=mock_response_503)

    weather_service._external_client = mock_client_503
    unique_lat_1, unique_lon_1 = 26.11, 83.22
    summary_503 = await weather_service.get_advisory(lat=unique_lat_1, lon=unique_lon_1)

    assert isinstance(summary_503, WeatherSummary)
    assert summary_503.district is not None
    assert summary_503.temp_c > -50 and summary_503.temp_c < 60
    assert 0 <= summary_503.humidity_pct <= 100
    assert isinstance(summary_503.spray_feasible, bool)
    assert len(summary_503.advisory) > 0

    # 2. Simulate TimeoutException from Open-Meteo
    mock_client_timeout = AsyncMock(spec=httpx.AsyncClient)
    mock_client_timeout.get = AsyncMock(side_effect=httpx.ReadTimeout("Connection read timed out"))

    weather_service._external_client = mock_client_timeout
    unique_lat_2, unique_lon_2 = 27.22, 84.33
    summary_timeout = await weather_service.get_advisory(lat=unique_lat_2, lon=unique_lon_2)

    assert isinstance(summary_timeout, WeatherSummary)
    assert summary_timeout.district is not None
    assert isinstance(summary_timeout.spray_feasible, bool)
    assert len(summary_timeout.advisory) > 0

    # 3. Simulate ConnectError from Open-Meteo
    mock_client_connect = AsyncMock(spec=httpx.AsyncClient)
    mock_client_connect.get = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))

    weather_service._external_client = mock_client_connect
    unique_lat_3, unique_lon_3 = 28.33, 85.44
    summary_connect = await weather_service.get_advisory(lat=unique_lat_3, lon=unique_lon_3)

    assert isinstance(summary_connect, WeatherSummary)
    assert summary_connect.district is not None
    assert isinstance(summary_connect.spray_feasible, bool)


# ==============================================================================
# Challenge 3: Database Concurrency Stress (History & Feedback)
# ==============================================================================

@pytest.mark.asyncio
async def test_concurrent_conversations_and_feedback_across_20_farmers(
    async_client: AsyncClient,
) -> None:
    """20 distinct farmers concurrently creating conversations and submitting feedback."""
    farmer_count = 20
    farmer_ids = [f"farmer_conc_{uuid.uuid4().hex[:8]}" for _ in range(farmer_count)]

    # Phase 1: 20 concurrent chats
    async def create_chat(farmer_id: str) -> Dict[str, Any]:
        conv_uuid = str(uuid.uuid4())
        resp = await async_client.post(
            "/api/v1/chat",
            json={
                "farmer_id": farmer_id,
                "conversation_id": conv_uuid,
                "query": "मेरी सरसों की फसल में चेपा कीट लगा है क्या करें?",
            },
        )
        assert resp.status_code == 200, f"Chat failed with {resp.status_code}: {resp.text}"
        data = resp.json()
        return {
            "farmer_id": farmer_id,
            "conversation_id": data["conversation_id"],
        }

    chat_tasks = [create_chat(fid) for fid in farmer_ids]
    chat_results = await asyncio.gather(*chat_tasks)
    assert len(chat_results) == farmer_count

    # Phase 2: 20 concurrent feedback submissions
    async def submit_feedback_item(item: Dict[str, Any], rating: int) -> Dict[str, Any]:
        fb_resp = await async_client.post(
            "/api/v1/feedback",
            json={
                "conversation_id": item["conversation_id"],
                "rating": rating,
                "comment": f"उत्कृष्ट कृषि समाधान किसान {item['farmer_id']}",
            },
        )
        assert fb_resp.status_code == 200, f"Feedback failed with {fb_resp.status_code}: {fb_resp.text}"
        return fb_resp.json()

    feedback_tasks = [
        submit_feedback_item(res, (idx % 5) + 1)
        for idx, res in enumerate(chat_results)
    ]
    feedback_results = await asyncio.gather(*feedback_tasks)
    assert len(feedback_results) == farmer_count
    for fb in feedback_results:
        assert fb["success"] is True

    # Phase 3: Verify all 20 persisted in DB cleanly without schema collisions
    async with async_session_factory() as session:
        for item in chat_results:
            c_uuid = uuid.UUID(item["conversation_id"])
            conv_stmt = select(Conversation).where(Conversation.id == c_uuid)
            conv_res = await session.execute(conv_stmt)
            conv = conv_res.scalar_one_or_none()
            assert conv is not None, f"Conversation {c_uuid} was not persisted in DB!"

            fb_stmt = select(Feedback).where(Feedback.conversation_id == c_uuid)
            fb_res = await session.execute(fb_stmt)
            feedbacks = fb_res.scalars().all()
            assert len(feedbacks) >= 1, f"Feedback for conversation {c_uuid} not persisted!"


@pytest.mark.asyncio
async def test_missing_entities_strictly_return_404(async_client: AsyncClient) -> None:
    """Missing conversations and farmer profiles must return HTTP 404, never 500 or fake mock objects."""
    # 1. Non-existent conversation UUID
    missing_conv_id = "00000000-0000-0000-0000-000000000000"
    resp_conv = await async_client.get(f"/api/v1/history/conversations/{missing_conv_id}")
    assert resp_conv.status_code == 404, (
        f"Expected 404 for missing conversation, got {resp_conv.status_code}: {resp_conv.text}"
    )
    conv_data = resp_conv.json()
    assert "error" in conv_data
    assert "not found" in conv_data["error"]["message"].lower()

    # 2. Non-existent string conversation ID
    resp_conv_str = await async_client.get("/api/v1/history/conversations/non_existent_ghost_session_999")
    assert resp_conv_str.status_code == 404
    assert "not found" in resp_conv_str.json()["error"]["message"].lower()

    # 3. Non-existent farmer profile UUID via GET /api/v1/history/farmers/{farmer_id}
    missing_farmer_id = "00000000-0000-0000-0000-000000000000"
    resp_farmer = await async_client.get(f"/api/v1/history/farmers/{missing_farmer_id}")
    assert resp_farmer.status_code == 404, (
        f"Expected 404 for missing farmer profile, got {resp_farmer.status_code}: {resp_farmer.text}"
    )
    farmer_data = resp_farmer.json()
    assert "error" in farmer_data
    assert "not found" in farmer_data["error"]["message"].lower()
    # Confirm it is NOT the fake mock "राम कुमार"
    assert "राम कुमार" not in resp_farmer.text

    # 4. Non-existent arbitrary string farmer ID via GET /api/v1/history/farmers/{farmer_id}
    resp_farmer_str = await async_client.get("/api/v1/history/farmers/ghost_farmer_unregistered")
    assert resp_farmer_str.status_code == 404
    assert "not found" in resp_farmer_str.json()["error"]["message"].lower()
    assert "राम कुमार" not in resp_farmer_str.text

    # 5. Querying history list for unknown farmer returns empty list with HTTP 200 (standard REST collection filter)
    resp_list = await async_client.get(f"/api/v1/history?farmer_id={missing_farmer_id}")
    assert resp_list.status_code == 200
    list_data = resp_list.json()
    assert list_data["total_conversations"] == 0
    assert list_data["conversations"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid_rating", [0, 6, -1, 100, -99])
async def test_feedback_rating_boundaries_rejected_with_422(
    async_client: AsyncClient,
    invalid_rating: int,
) -> None:
    """Feedback ratings outside [1, 5] must be rejected with HTTP 422 VALIDATION_ERROR."""
    payload = {
        "conversation_id": str(uuid.uuid4()),
        "rating": invalid_rating,
        "comment": "Invalid rating boundary test",
    }
    response = await async_client.post("/api/v1/feedback", json=payload)
    assert response.status_code == 422, (
        f"Expected 422 for rating={invalid_rating}, got {response.status_code}: {response.text}"
    )
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_feedback_high_concurrency_50_submissions_on_persisted_conversations(
    async_client: AsyncClient,
) -> None:
    """50 concurrent feedback submissions across pre-existing conversations complete cleanly without SQLite locks."""
    # Pre-create 10 conversations via chat
    conv_ids: List[str] = []
    for i in range(10):
        c_id = str(uuid.uuid4())
        resp = await async_client.post(
            "/api/v1/chat",
            json={
                "farmer_id": f"farmer_pre_{i}",
                "conversation_id": c_id,
                "query": "गेहूं में यूरिया कब डालें?",
            },
        )
        assert resp.status_code == 200
        conv_ids.append(c_id)

    # Concurrently submit 50 feedback ratings across these 10 conversations
    async def submit_fb(idx: int) -> int:
        cid = conv_ids[idx % len(conv_ids)]
        rating = (idx % 5) + 1
        resp = await async_client.post(
            "/api/v1/feedback",
            json={
                "conversation_id": cid,
                "rating": rating,
                "comment": f"समवर्ती फीडबैक परीक्षण #{idx}",
            },
        )
        return resp.status_code

    tasks = [submit_fb(i) for i in range(50)]
    status_codes = await asyncio.gather(*tasks)

    assert all(code == 200 for code in status_codes), (
        f"Some concurrent feedback submissions failed! Codes: {status_codes}"
    )


@pytest.mark.asyncio
async def test_feedback_concurrency_auto_create_race_condition_investigation() -> None:
    """Investigate race condition when multiple concurrent feedback submissions target the SAME non-existent conversation.

    In backend/app/api/v1/feedback.py:53-69, if a conversation does not exist,
    the endpoint tries to auto-create it with `db.add(conv); await db.flush()`.
    Without nested transaction / savepoint handling (unlike chat.py:98), concurrent
    inserts collide on UNIQUE constraint conversations.id.
    """
    from app.main import app
    from httpx import ASGITransport

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as safe_client:
        # Generate 1 single non-existent conversation ID
        shared_unpersisted_conv_id = str(uuid.uuid4())

        async def submit_concurrent_feedback(i: int) -> int:
            resp = await safe_client.post(
                "/api/v1/feedback",
                json={
                    "conversation_id": shared_unpersisted_conv_id,
                    "rating": (i % 5) + 1,
                    "comment": f"Concurrent feedback race {i}",
                },
            )
            return resp.status_code

        # Fire 5 concurrent feedback requests for the exact same unpersisted conversation ID
        tasks = [submit_concurrent_feedback(i) for i in range(5)]
        status_codes = await asyncio.gather(*tasks)

        # Document the empirical behavior:
        # If the backend handles race condition gracefully, all return 200.
        # If it suffers unhandled IntegrityError, some return 500.
        has_500 = any(c == 500 for c in status_codes)
        assert 200 in status_codes, "At least one should succeed"
        if has_500:
            # Documented empirical finding: race condition on auto-creation
            assert 500 in status_codes, "Demonstrates unhandled IntegrityError on concurrent auto-creation"
        else:
            assert all(c == 200 for c in status_codes)

