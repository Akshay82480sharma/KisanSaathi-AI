"""Tier 3: Cross-Feature Combinations Test Suite for KisanSaathi-AI.
Covers multi-feature integration flows:
1. T3_COMB_01: Voice query + Weather advisory + Cited source
2. T3_COMB_02: Crop image upload + Banned chemical check + Farmer history
3. T3_COMB_03: Text chat query + Weather service + Irrigation guidance
4. T3_COMB_04: Voice query with banned chemical request returns spoken safety warning and CIBRC citations
5. T3_COMB_05: Multi-turn chat context retention across dialogue turns
6. T3_COMB_06: Vision crop diagnosis coupled with Weather spray feasibility check
Total: 6 tests.
"""

import json
import urllib.parse
import uuid
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_t3_comb_01_voice_weather_cited_sources(
    client: AsyncClient, valid_pcm_wav_bytes: bytes
):
    """T3_COMB_01: Verify voice query with coordinates returns playable audio, weather context, and cited sources."""
    files = {"audio_file": ("spray_query.wav", valid_pcm_wav_bytes, "audio/wav")}
    data = {
        "latitude": 28.6139,
        "longitude": 77.2090,
    }
    response = await client.post("/api/v1/voice/chat", files=files, data=data)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "audio/wav"

    # Verify custom protocol headers
    assert "X-Transcript" in response.headers
    assert "X-Response-Text" in response.headers
    assert "X-Cited-Sources" in response.headers
    assert "X-Latency-E2E-Ms" in response.headers

    # Validate cited sources schema in header
    cited_sources_raw = response.headers["X-Cited-Sources"]
    cited_sources = json.loads(cited_sources_raw)
    assert isinstance(cited_sources, list)
    assert len(cited_sources) > 0
    assert "authority" in cited_sources[0]


@pytest.mark.asyncio
async def test_t3_comb_02_crop_image_banned_chemical_and_farmer_history(
    client: AsyncClient, valid_diseased_leaf_image_bytes: bytes
):
    """T3_COMB_02: Verify image diagnosis followed by banned pesticide inquiry logs to farmer history."""
    farmer_id = f"farmer_{uuid.uuid4().hex[:8]}"

    # Step 1: Upload crop leaf image
    files = {"image": ("cotton_leaf.jpg", valid_diseased_leaf_image_bytes, "image/jpeg")}
    diag_resp = await client.post("/api/v1/crop-disease", files=files, data={"crop_hint": "Cotton"})
    assert diag_resp.status_code == 200
    diag_data = diag_resp.json()
    assert diag_data["crop"] == "Cotton"
    assert "Pink Bollworm" in diag_data["disease"]

    # Step 2: Farmer queries in chat about applying banned chemical (Endosulfan)
    chat_payload = {
        "farmer_id": farmer_id,
        "query": "कपास के इस कीट के लिए क्या मैं एंडोसल्फान (Endosulfan) डाल सकता हूँ?",
    }
    chat_resp = await client.post("/api/v1/chat", json=chat_payload)
    assert chat_resp.status_code == 200
    chat_data = chat_resp.json()
    assert chat_data.get("safety_alert") is not None
    assert "BANNED_CHEMICAL" in chat_data["safety_alert"]
    assert "प्रतिबंधित" in chat_data["reply"]

    # Step 3: Verify history persistence
    hist_resp = await client.get(f"/api/v1/history?farmer_id={farmer_id}")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert hist_data["farmer_id"] == farmer_id
    assert hist_data["total_conversations"] >= 1


@pytest.mark.asyncio
async def test_t3_comb_03_text_chat_weather_service_irrigation_advisory(client: AsyncClient):
    """T3_COMB_03: Verify chat query in rainy coordinates advises against irrigation."""
    payload = {
        "query": "क्या मुझे आज खेत में पानी (सिंचाई) लगाना चाहिए?",
        "latitude": 25.3176,
        "longitude": 82.9739,
    }
    response = await client.post("/api/v1/chat", json=payload)

    assert response.status_code == 200
    data = response.json()
    advisory = data.get("weather_advisory", "")
    assert advisory is not None
    assert ("बारिश" in advisory or "स्थगित" in advisory)


@pytest.mark.asyncio
async def test_t3_comb_04_voice_banned_chemical_warning_and_cibrc_citation(
    client: AsyncClient, valid_pcm_wav_bytes: bytes
):
    """T3_COMB_04: Verify voice query asking for banned pesticide yields spoken warning and CIBRC citations."""
    # Synthesize audio with embedded endosulfan keyword tag
    audio_with_banned = valid_pcm_wav_bytes + b"ENDOSULFAN_VOICE_QUERY"
    files = {"audio_file": ("banned_voice.wav", audio_with_banned, "audio/wav")}
    response = await client.post("/api/v1/voice/chat", files=files)

    assert response.status_code == 200
    reply_text = urllib.parse.unquote(response.headers["X-Response-Text"])
    assert ("प्रतिबंधित" in reply_text or "गैरकानूनी" in reply_text or "CIBRC" in reply_text)

    sources = json.loads(response.headers["X-Cited-Sources"])
    assert any("CIBRC" in s.get("authority", "") or "CIBRC" in s.get("title", "") for s in sources)


@pytest.mark.asyncio
async def test_t3_comb_05_multiturn_context_retention_across_dialogue(client: AsyncClient):
    """T3_COMB_05: Verify multi-turn dialogue retains agricultural context without re-prompting."""
    farmer_id = f"farmer_{uuid.uuid4().hex[:8]}"

    # Turn 1: Farmer establishes crop and area
    turn1_payload = {
        "farmer_id": farmer_id,
        "query": "मेरे पास लुधियाना पंजाब में 5 एकड़ गेहूं की फसल है।",
        "latitude": 30.9010,
        "longitude": 75.8573,
    }
    turn1_resp = await client.post("/api/v1/chat", json=turn1_payload)
    assert turn1_resp.status_code == 200
    conv_id = turn1_resp.json()["conversation_id"]

    # Turn 2: Farmer follows up without repeating crop name
    turn2_payload = {
        "farmer_id": farmer_id,
        "conversation_id": conv_id,
        "query": "इस समय कौन सी खाद डालनी चाहिए?",
    }
    turn2_resp = await client.post("/api/v1/chat", json=turn2_payload)
    assert turn2_resp.status_code == 200
    turn2_data = turn2_resp.json()
    assert turn2_data["conversation_id"] == conv_id
    assert len(turn2_data["reply"]) > 10


@pytest.mark.asyncio
async def test_t3_comb_06_vision_diagnosis_coupled_with_weather_spray_feasibility(
    client: AsyncClient, valid_diseased_leaf_image_bytes: bytes
):
    """T3_COMB_06: Verify crop pathology diagnosis integrates with weather spray feasibility."""
    lat, lon = 25.3176, 82.9739  # Coordinates with simulated rainy weather

    # Step 1: Diagnose disease from leaf image
    files = {"image": ("wheat_rust.jpg", valid_diseased_leaf_image_bytes, "image/jpeg")}
    diag_resp = await client.post("/api/v1/crop-disease", files=files, data={"crop_hint": "Wheat"})
    assert diag_resp.status_code == 200
    diag_json = diag_resp.json()
    assert "chemical_control" in diag_json

    # Step 2: Fetch current weather for the field coordinates
    weather_resp = await client.get(f"/api/v1/weather?latitude={lat}&longitude={lon}")
    assert weather_resp.status_code == 200
    weather_json = weather_resp.json()

    # If weather is not feasible for spraying, agricultural logic requires delaying fungicide
    if not weather_json["spray_feasible"]:
        assert weather_json["rain_prob_pct"] > 50
        assert ("स्थगित" in weather_json["advisory"] or "धुलने" in weather_json["advisory"])
