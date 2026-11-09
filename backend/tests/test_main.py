"""Unit and integration tests for KisanSaathi-AI FastAPI application entry point.

Tests root, health, CORS headers, exposed headers, route skeletons, and error envelopes.
"""

import io
from typing import AsyncGenerator
import urllib.parse
import httpx
import pytest
import pytest_asyncio

from app.core.security import assert_zero_leakage
from app.db.session import engine, init_db


@pytest_asyncio.fixture(autouse=True)
async def ensure_db_tables_initialized() -> AsyncGenerator[None, None]:
    """Ensure database schema tables are created before running main tests."""
    await init_db(engine)
    yield


@pytest.mark.asyncio
async def test_root_endpoint(async_client: httpx.AsyncClient) -> None:
    """GET / should return service discovery information."""
    response = await async_client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == "KisanSaathi AI"
    assert data["status"] == "running"
    assert data["version"] == "0.1.0"
    assert data["api_v1"] == "/api/v1"
    assert_zero_leakage(data, [])


@pytest.mark.asyncio
async def test_health_endpoint(async_client: httpx.AsyncClient) -> None:
    """GET /health should return system readiness and service health status."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "services" in data
    assert "uptime_seconds" in data
    assert_zero_leakage(data, [])


@pytest.mark.asyncio
async def test_api_v1_health_endpoint(async_client: httpx.AsyncClient) -> None:
    """GET /api/v1/health should return system readiness matching root /health."""
    res_root = await async_client.get("/health")
    res_v1 = await async_client.get("/api/v1/health")
    assert res_v1.status_code == 200
    assert res_root.status_code == 200
    data_v1 = res_v1.json()
    data_root = res_root.json()
    assert data_v1["status"] == "healthy"
    assert "services" in data_v1
    assert "uptime_seconds" in data_v1
    assert data_v1["status"] == data_root["status"]
    assert data_v1["environment"] == data_root["environment"]
    assert_zero_leakage(data_v1, [])


@pytest.mark.asyncio
async def test_cors_preflight_and_exposed_headers(async_client: httpx.AsyncClient) -> None:
    """OPTIONS preflight must return CORS allowed origins and cross-origin requests expose custom headers."""
    preflight_headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type",
    }
    options_res = await async_client.options("/api/v1/voice/chat", headers=preflight_headers)
    assert options_res.status_code in (200, 204)
    assert options_res.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # Cross-origin request receives access-control-expose-headers
    actual_res = await async_client.get("/api/v1/weather", headers={"Origin": "http://localhost:5173"})
    assert actual_res.status_code == 200
    assert actual_res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    exposed = actual_res.headers.get("access-control-expose-headers", "")
    assert "X-Transcript" in exposed
    assert "X-Response-Text" in exposed
    assert "X-Cited-Sources" in exposed
    assert "X-Latency-E2E-Ms" in exposed


@pytest.mark.asyncio
async def test_voice_chat_route_skeleton(async_client: httpx.AsyncClient) -> None:
    """POST /api/v1/voice/chat should return WAV stream and custom headers."""
    dummy_wav = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00data\x00\x00\x00\x00"
    files = {"audio_file": ("test.wav", io.BytesIO(dummy_wav), "audio/wav")}
    data = {"farmer_id": "test-farmer-123", "latitude": "25.31", "longitude": "82.97"}

    response = await async_client.post("/api/v1/voice/chat", files=files, data=data)
    assert response.status_code == 200
    assert "audio/wav" in response.headers.get("content-type", "")
    assert "x-transcript" in response.headers
    assert "x-response-text" in response.headers
    assert "x-cited-sources" in response.headers
    assert "x-latency-e2e-ms" in response.headers

    # Decoded transcript checks
    decoded_transcript = urllib.parse.unquote(response.headers["x-transcript"])
    assert "गेहूं" in decoded_transcript


@pytest.mark.asyncio
async def test_voice_transcribe_and_synthesize(async_client: httpx.AsyncClient) -> None:
    """Test individual transcribe and synthesize helper endpoints."""
    dummy_wav = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00data\x00\x00\x00\x00"
    files = {"audio_file": ("test.wav", io.BytesIO(dummy_wav), "audio/wav")}

    res_stt = await async_client.post("/api/v1/voice/transcribe", files=files)
    assert res_stt.status_code == 200
    assert "transcript" in res_stt.json()

    res_tts = await async_client.post("/api/v1/voice/synthesize", json={"text": "गेहूं की फसल"})
    assert res_tts.status_code == 200
    assert "audio/wav" in res_tts.headers.get("content-type", "")


@pytest.mark.asyncio
async def test_chat_route_skeleton(async_client: httpx.AsyncClient) -> None:
    """POST /api/v1/chat should return structured answer with citations."""
    payload = {
        "query": "मेरी गेहूं की फसल में पीले धब्बे हैं",
        "latitude": 25.31,
        "longitude": 82.97,
    }
    response = await async_client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "conversation_id" in data
    assert "reply" in data
    assert len(data["cited_sources"]) >= 1
    assert data["cited_sources"][0]["authority"] == "ICAR-IARI"


@pytest.mark.asyncio
async def test_crop_disease_route_skeleton(async_client: httpx.AsyncClient) -> None:
    """POST /api/v1/crop-disease should return diagnostic assessment."""
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(34, 139, 34)).save(buf, format="JPEG")
    dummy_img = buf.getvalue()
    files = {"image": ("leaf.jpg", io.BytesIO(dummy_img), "image/jpeg")}
    data = {"crop_hint": "wheat"}

    response = await async_client.post("/api/v1/crop-disease", files=files, data=data)
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["crop"] == "Wheat"
    assert res_data["disease"] == "Yellow Rust"
    assert "organic_control" in res_data
    assert "chemical_control" in res_data


@pytest.mark.asyncio
async def test_weather_route_skeleton(async_client: httpx.AsyncClient) -> None:
    """GET /api/v1/weather should return conditions and spray advisory."""
    response = await async_client.get("/api/v1/weather?latitude=25.31&longitude=82.97")
    assert response.status_code == 200
    data = response.json()
    assert data["district"] == "Varanasi"
    assert data["spray_feasible"] is True
    assert "advisory" in data


@pytest.mark.asyncio
async def test_history_route_skeletons(async_client: httpx.AsyncClient) -> None:
    """GET /api/v1/history/... returns genuine farmer and conversation summaries."""
    chat_resp = await async_client.post(
        "/api/v1/chat",
        json={"farmer_id": "test-farmer-skeleton", "query": "गेहूं की फसल में पीलापन आ रहा है"},
    )
    assert chat_resp.status_code == 200
    conv_id = chat_resp.json()["conversation_id"]

    r1 = await async_client.get("/api/v1/history/farmers/test-farmer-skeleton")
    assert r1.status_code == 200
    assert "Farmer" in r1.json()["name"]

    r2 = await async_client.get(f"/api/v1/history/conversations/{conv_id}")
    assert r2.status_code == 200
    assert len(r2.json()["messages"]) >= 2

    r_404 = await async_client.get("/api/v1/history/conversations/00000000-0000-0000-0000-000000000000")
    assert r_404.status_code == 404


@pytest.mark.asyncio
async def test_validation_error_envelope(async_client: httpx.AsyncClient) -> None:
    """Invalid payload to /api/v1/chat must return clean HTTP 422 error envelope."""
    # Sending empty dictionary without required "query" field
    response = await async_client.post("/api/v1/chat", json={})
    assert response.status_code == 422
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "VALIDATION_ERROR"
    assert "details" in data["error"]
    assert "errors" in data["error"]["details"]


@pytest.mark.asyncio
async def test_app_exception_envelope(async_client: httpx.AsyncClient) -> None:
    """AppException should be caught and formatted into standard JSON error envelope."""
    from app.core.exceptions import ServiceException
    from app.main import app

    @app.get("/_test/app-error")
    async def _test_app_error():
        raise ServiceException("gnani_stt", "Gnani STT timed out", status_code=502, retryable=True)

    response = await async_client.get("/_test/app-error")
    assert response.status_code == 502
    data = response.json()
    assert data["error"]["code"] == "GNANI_STT_SERVICE_ERROR"
    assert data["error"]["message"] == "Gnani STT timed out"
    assert data["error"]["details"]["provider"] == "gnani_stt"
    assert data["error"]["details"]["retryable"] is True


@pytest.mark.asyncio
async def test_unhandled_exception_sanitization() -> None:
    """Unhandled exceptions must never leak internal stack traces or secret substrings."""
    from app.main import app

    secret_in_trace = "secret_db_password_xyz999"

    @app.get("/_test/crash")
    async def _test_crash():
        raise RuntimeError(f"Database error with credentials {secret_in_trace}")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/_test/crash")
        assert response.status_code == 500
        data = response.json()
        assert data["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "An unexpected error occurred" in data["error"]["message"]
        # Verify zero secret leakage
        assert secret_in_trace not in response.text
        assert_zero_leakage(data, [secret_in_trace])

