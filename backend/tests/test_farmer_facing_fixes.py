"""Guards for answers a farmer acts on: soil ranking, plans, weather and voice."""

from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.exceptions import AudioProcessingError
from app.db.session import engine, init_db
from app.main import app
from app.services.voice_orchestrator import VoiceOrchestrator
from app.services.weather_service import WeatherService

API = "/api/v1/crop-intelligence"
SOIL = {
    "ph": 7.2, "ec": 0.45, "organic_carbon": 0.58, "nitrogen_kg_ha": 265, "phosphorus_kg_ha": 19,
    "potassium_kg_ha": 230, "zinc_ppm": 0.65, "sulphur_ppm": 11, "source": "manual_entry",
}
FARM = {
    "farm_size_acres": 3, "district": "Meerut", "state": "Uttar Pradesh", "irrigation_source": "Tubewell",
    "soil_type": "Sandy Loam", "primary_goal": "max_profit", "budget_inr": 50000, "previous_crop": "Paddy", "season": "Rabi",
}


@pytest_asyncio.fixture
async def client():
    await init_db(engine)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _soil_scores(client, ph):
    res = await client.post(f"{API}/recommend", json={"soil": {**SOIL, "ph": ph}, "farm": FARM})
    assert res.status_code == 200, res.text
    return {c["crop_id"]: c["scores_breakdown"]["soil_compatibility"] for c in res.json()["recommended_crops"]}


@pytest.mark.asyncio
async def test_ranking_uses_the_tested_ph(client):
    assert await _soil_scores(client, 7.2) != await _soil_scores(client, 9.4)


@pytest.mark.asyncio
async def test_crop_without_a_plan_is_not_given_the_wheat_plan(client):
    res = await client.post(f"{API}/cultivation-plan", json={"crop_id": "green_pea", "farm_size_acres": 3})
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_plan_reports_bags(client):
    res = await client.post(f"{API}/cultivation-plan", json={"crop_id": "mustard", "farm_size_acres": 3})
    assert res.status_code == 200, res.text
    bags = res.json()["total_fertilizer_budget_bags"]
    assert (bags["urea_bags_45kg"], bags["dap_bags_50kg"], bags["mop_bags_50kg"]) == (3, 3, 0)


@pytest.mark.asyncio
async def test_failed_forecast_is_marked_as_simulated():
    def down(_request):
        raise httpx.ConnectError("offline")

    live = get_settings().model_copy(update={"ENVIRONMENT": "development", "INTEGRITY_MODE": "development"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(down)) as http:
        advisory = await WeatherService(settings=live, http_client=http).get_advisory(25.3, 83.0)
    assert advisory.simulated is True


@pytest.mark.asyncio
async def test_silent_recording_is_not_answered(monkeypatch):
    orchestrator = VoiceOrchestrator()

    async def heard_nothing(**_kwargs):
        return SimpleNamespace(transcript="  ", latency_ms=5)

    monkeypatch.setattr(orchestrator.stt_service, "transcribe", heard_nothing)
    with pytest.raises(AudioProcessingError):
        await orchestrator.process_voice_query(audio_bytes=b"VALID_AUDIO_TEST_PAYLOAD")
