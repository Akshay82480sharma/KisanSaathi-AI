"""Unit and integration tests for WeatherService, Open-Meteo REST, and spray heuristics."""

import pytest
from app.services.weather_service import (
    WeatherService,
    WeatherSummary,
    get_weather_service,
)


def test_evaluate_spray_feasibility_high_rain() -> None:
    feasible, adv_hi, adv_en = WeatherService.evaluate_spray_feasibility(
        temp_c=26.0,
        humidity_pct=85,
        rain_prob_pct=75,
        wind_speed_kmh=8.0,
        weather_code=61,
    )
    assert feasible is False
    assert "बारिश" in adv_hi or "धुलने" in adv_hi
    assert "rain" in adv_en.lower()


def test_evaluate_spray_feasibility_high_wind() -> None:
    feasible, adv_hi, adv_en = WeatherService.evaluate_spray_feasibility(
        temp_c=25.0,
        humidity_pct=60,
        rain_prob_pct=10,
        wind_speed_kmh=18.5,
        weather_code=1,
    )
    assert feasible is False
    assert "हवा" in adv_hi or "ड्रिफ्ट" in adv_hi
    assert "wind" in adv_en.lower() or "drift" in adv_en.lower()


def test_evaluate_spray_feasibility_extreme_heat() -> None:
    feasible, adv_hi, adv_en = WeatherService.evaluate_spray_feasibility(
        temp_c=38.0,
        humidity_pct=40,
        rain_prob_pct=0,
        wind_speed_kmh=7.0,
        weather_code=0,
    )
    assert feasible is False
    assert "तापमान" in adv_hi
    assert "heat" in adv_en.lower()


def test_evaluate_spray_feasibility_optimal() -> None:
    feasible, adv_hi, adv_en = WeatherService.evaluate_spray_feasibility(
        temp_c=25.0,
        humidity_pct=60,
        rain_prob_pct=10,
        wind_speed_kmh=6.0,
        weather_code=1,
    )
    assert feasible is True
    assert "अनुकूल" in adv_hi
    assert "optimal" in adv_en.lower() or "favorable" in adv_en.lower()


def test_weather_cache_key_resolution() -> None:
    key = WeatherService._format_cache_key(25.3176, 82.9739)
    assert key == "25.32_82.97"


def test_resolve_district_varanasi() -> None:
    district = WeatherService._resolve_district(25.31, 82.97)
    assert "Varanasi" in district or "Agri-District" in district


@pytest.mark.asyncio
async def test_get_advisory_caching() -> None:
    service = WeatherService(ttl_seconds=60)
    # First call
    w1 = await service.get_advisory(lat=30.90, lon=75.85)
    assert isinstance(w1, WeatherSummary)
    assert w1.district is not None
    assert isinstance(w1.spray_feasible, bool)

    # Second call for same coordinates should hit in-memory cache
    w2 = await service.get_advisory(lat=30.90, lon=75.85)
    assert w2.cached is True
    assert w2.district == w1.district
    assert w2.temp_c == w1.temp_c
