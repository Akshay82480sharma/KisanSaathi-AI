"""API v1 Router Aggregator for KisanSaathi-AI."""

from fastapi import APIRouter

from app.api.v1 import (
    chat,
    crop_disease,
    crop_intelligence,
    eval,
    feedback,
    history,
    voice,
    weather,
)

api_v1_router = APIRouter()

# Register sub-routers with clean prefixes and OpenAPI tags
api_v1_router.include_router(voice.router, prefix="/voice", tags=["Voice Pipeline"])
api_v1_router.include_router(chat.router, prefix="/chat", tags=["Text Chat"])
api_v1_router.include_router(crop_intelligence.router, prefix="/crop-intelligence", tags=["Crop & Profit Intelligence"])
api_v1_router.include_router(crop_disease.router, prefix="/crop-disease", tags=["Crop Disease Vision"])
api_v1_router.include_router(weather.router, prefix="/weather", tags=["Agricultural Weather"])
api_v1_router.include_router(history.router, prefix="/history", tags=["History & Records"])
api_v1_router.include_router(feedback.router, prefix="/feedback", tags=["Farmer Feedback"])
api_v1_router.include_router(eval.router, prefix="/eval", tags=["Evaluation & Benchmarking"])

__all__ = ["api_v1_router"]
