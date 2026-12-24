"""Agricultural Weather & Spray Advisory Router.

Provides localized meteorological conditions, spray feasibility heuristics,
and bilingual advisory text based on Open-Meteo.
"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.services.weather_service import WeatherService, get_weather_service

router = APIRouter()


class WeatherAdvisoryResponse(BaseModel):
    district: str = Field(..., description="Agricultural district or region name")
    temp_c: float = Field(..., description="Current temperature in Celsius")
    humidity_pct: int = Field(..., description="Relative humidity percentage")
    rain_prob_pct: int = Field(..., description="Precipitation probability percentage")
    spray_feasible: bool = Field(..., description="True if weather is favorable for spraying")
    advisory: str = Field(..., description="Localized agricultural spray advice in Hindi")
    advisory_en: str = Field("", description="The same advice in English")
    wind_speed_kmh: float = Field(0.0, description="Current wind speed in km/h")
    simulated: bool = Field(False, description="True when live weather failed and these are sample values")


@router.get(
    "",
    response_model=WeatherAdvisoryResponse,
    summary="Get agricultural weather & spray feasibility",
    responses={
        200: {"description": "Weather summary and spray advisory."},
        422: {"description": "Latitude or Longitude out of valid geographical bounds."},
    },
)
async def get_weather_advisory(
    latitude: float = Query(25.31, ge=-90.0, le=90.0, description="GPS Latitude"),
    longitude: float = Query(82.97, ge=-180.0, le=180.0, description="GPS Longitude"),
    weather_service: WeatherService = Depends(get_weather_service),
) -> WeatherAdvisoryResponse:
    """Fetch live Open-Meteo conditions and generate localized agricultural spray advice."""
    summary = await weather_service.get_advisory(lat=latitude, lon=longitude)
    return WeatherAdvisoryResponse(
        district=summary.district,
        temp_c=summary.temp_c,
        humidity_pct=summary.humidity_pct,
        rain_prob_pct=summary.rain_prob_pct,
        spray_feasible=summary.spray_feasible,
        advisory=summary.advisory,
        advisory_en=summary.advisory_en,
        wind_speed_kmh=round(summary.wind_speed_kmh, 1),
        simulated=summary.simulated,
    )
