"""Tier 2: Boundary & Corner Cases Test Suite for KisanSaathi-AI.
Covers 12 boundary, corrupted, and extreme condition tests:
1. T2_BND_01: Empty audio file (0 bytes) rejected with HTTP 400
2. T2_BND_02: Audio exceeding maximum duration (>30s) rejected with HTTP 400
3. T2_BND_03: Corrupted non-audio file rejected with HTTP 400
4. T2_BND_04: Out-of-range coordinates (lat 999.0, lon -999.0) rejected with HTTP 422
5. T2_BND_05: India geographical boundary extremities resolve without error
6. T2_BND_06: Corrupted image file rejected with HTTP 400
7. T2_BND_07: Unreadable / blurry leaf photo prompts clearer photo in Hindi
8. T2_BND_08: Non-plant image identifies non-foliage without false disease diagnosis
9. T2_BND_09: Feedback rating boundary violation (0 or 6 outside 1-5 scale) rejected with HTTP 422
10. T2_BND_10: Multipart request missing file parameter returns HTTP 422
11. T2_BND_11: Excessively long text query (>2000 chars) handled safely
12. T2_BND_12: Special SQL injection and formatting characters handled without 500 crashes
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_t2_bnd_01_empty_audio_rejected_with_400(client: AsyncClient, empty_audio_bytes: bytes):
    """T2_BND_01: Verify 0-byte audio upload is rejected with HTTP 400 and clear error detail."""
    files = {"audio_file": ("empty.wav", empty_audio_bytes, "audio/wav")}
    response = await client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 400
    assert "empty" in response.text.lower()


@pytest.mark.asyncio
async def test_t2_bnd_02_oversized_audio_duration_rejected_with_400(
    client: AsyncClient, oversized_wav_bytes: bytes
):
    """T2_BND_02: Verify audio exceeding 30s limit is rejected with HTTP 400."""
    files = {"audio_file": ("long.wav", oversized_wav_bytes, "audio/wav")}
    response = await client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 400
    assert ("limit" in response.text.lower() or "exceeds" in response.text.lower() or "30" in response.text)


@pytest.mark.asyncio
async def test_t2_bnd_03_corrupted_non_audio_rejected_with_400(
    client: AsyncClient, corrupted_audio_bytes: bytes
):
    """T2_BND_03: Verify corrupted non-audio bytes submitted to voice endpoint are rejected with HTTP 400."""
    files = {"audio_file": ("garbage.wav", corrupted_audio_bytes, "audio/wav")}
    response = await client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 400
    assert ("malformed" in response.text.lower() or "format" in response.text.lower())


@pytest.mark.asyncio
async def test_t2_bnd_04_out_of_range_coordinates_rejected_with_422(client: AsyncClient):
    """T2_BND_04: Verify out-of-range coordinates (lat 999.0, lon -999.0) are rejected with HTTP 422."""
    params = {"latitude": 999.0, "longitude": -999.0}
    response = await client.get("/api/v1/weather", params=params)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_t2_bnd_05_india_geographical_boundary_extremities_succeed(client: AsyncClient):
    """T2_BND_05: Verify Indian geographical extremities (Kashmir to Kanyakumari, Gujarat to Assam) succeed."""
    extremities = [
        {"name": "North (Kashmir)", "lat": 34.0837, "lon": 74.7973},
        {"name": "South (Kanyakumari)", "lat": 8.0883, "lon": 77.5385},
        {"name": "West (Kutch)", "lat": 23.2420, "lon": 69.6669},
        {"name": "East (Assam)", "lat": 26.2006, "lon": 92.9376},
    ]
    for point in extremities:
        resp = await client.get(
            "/api/v1/weather",
            params={"latitude": point["lat"], "longitude": point["lon"]},
        )
        assert resp.status_code == 200, f"Failed at {point['name']}: {resp.text}"
        data = resp.json()
        assert "spray_feasible" in data


@pytest.mark.asyncio
async def test_t2_bnd_06_corrupted_image_file_rejected_with_400(
    client: AsyncClient, corrupted_image_bytes: bytes
):
    """T2_BND_06: Verify corrupted image upload is rejected with HTTP 400."""
    files = {"image": ("corrupt.jpg", corrupted_image_bytes, "image/jpeg")}
    response = await client.post("/api/v1/crop-disease", files=files)

    assert response.status_code == 400
    assert "corrupted" in response.text.lower() or "unsupported" in response.text.lower()


@pytest.mark.asyncio
async def test_t2_bnd_07_unreadable_blurry_leaf_prompts_clearer_photo(
    client: AsyncClient, unreadable_leaf_image_bytes: bytes
):
    """T2_BND_07: Verify blurry/out-of-focus leaf returns low confidence and prompts clearer picture."""
    files = {"image": ("blurry.jpg", unreadable_leaf_image_bytes, "image/jpeg")}
    response = await client.post("/api/v1/crop-disease", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data.get("confidence", 1.0) < 0.5
    assert ("साफ़" in data.get("organic_control", "") or "धूप" in data.get("organic_control", "") or "तस्वीर" in data.get("organic_control", ""))


@pytest.mark.asyncio
async def test_t2_bnd_08_non_plant_image_identifies_non_foliage(
    client: AsyncClient, non_plant_image_bytes: bytes
):
    """T2_BND_08: Verify non-plant photo detects non-crop and avoids false disease diagnosis."""
    files = {"image": ("tractor.jpg", non_plant_image_bytes, "image/jpeg")}
    response = await client.post("/api/v1/crop-disease", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["crop"] == "Non-Plant" or data["disease"] == "Not a Crop"
    assert ("कोई पौधा" in data.get("organic_control", "") or data.get("chemical_control") == "None")


@pytest.mark.asyncio
async def test_t2_bnd_09_feedback_rating_boundary_violation_rejected_with_422(client: AsyncClient):
    """T2_BND_09: Verify feedback rating outside 1-5 scale (e.g. 0 or 6) is rejected with HTTP 422."""
    for invalid_rating in [0, 6, -1, 10]:
        payload = {"conversation_id": "test_conv_id", "rating": invalid_rating}
        response = await client.post("/api/v1/feedback", json=payload)
        assert response.status_code == 422, f"Rating {invalid_rating} should be rejected with 422"


@pytest.mark.asyncio
async def test_t2_bnd_10_multipart_missing_file_parameter_returns_422(client: AsyncClient):
    """T2_BND_10: Verify multipart request missing required 'image' file parameter returns HTTP 422."""
    data = {"crop_hint": "Wheat"}
    response = await client.post("/api/v1/crop-disease", data=data)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_t2_bnd_11_excessively_long_text_query_handled_safely(client: AsyncClient):
    """T2_BND_11: Verify long text query (>2,000 characters) does not crash backend with 500 error."""
    long_query = "गेहूं की फसल की जानकारी चाहिए। " * 200  # > 4,000 characters
    payload = {"query": long_query}
    response = await client.post("/api/v1/chat", json=payload)

    assert response.status_code in [200, 422]
    if response.status_code == 200:
        assert "reply" in response.json()


@pytest.mark.asyncio
async def test_t2_bnd_12_sql_injection_and_format_tokens_handled_safely(client: AsyncClient):
    """T2_BND_12: Verify SQL injection payloads, script tags, and format escape sequences return safe responses."""
    adversarial_queries = [
        "SELECT * FROM users WHERE '1'='1';",
        "<script>alert('xss')</script>",
        "../../etc/passwd",
        "%s%s%s%s%s%d%n",
        "{{7*7}}",
    ]
    for adv_query in adversarial_queries:
        payload = {"query": adv_query}
        response = await client.post("/api/v1/chat", json=payload)
        assert response.status_code in [200, 422], f"Adversarial query caused crash: {adv_query}"
        assert response.status_code != 500
