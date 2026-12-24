"""API Router for AI Crop & Profit Advisor in KisanSaathi-AI.

Endpoints:
- POST /api/v1/crop-intelligence/soil-analysis: Analyze soil parameters, score soil health, and advise amendments.
- POST /api/v1/crop-intelligence/recommend: Multi-criteria crop recommendation & risk-adjusted profit ranking.
- POST /api/v1/crop-intelligence/cultivation-plan: Stage-by-stage 6-phase agronomic roadmap & fertilizer dosage.
- POST /api/v1/crop-intelligence/voice-summary: Synthesizes Hindi spoken audio explanation via Gnani Timbre TTS.
"""

from __future__ import annotations

from datetime import datetime, timezone
import io
import logging
from typing import Any, Dict, List, Optional
import urllib.parse
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CropAdvisoryRecord, FarmProfile, SoilSample
from app.db.session import get_db
from app.services.crop_recommendation_service import (
    CropRecommendationCandidate,
    CropRecommendationService,
    get_crop_recommendation_service,
)
from app.services.cultivation_planner_service import (
    CultivationPlannerService,
    FarmCultivationPlan,
    PlanNotAvailableError,
    get_cultivation_planner_service,
)
from app.services.profitability_service import (
    CropEconomicsReport,
    ProfitabilityService,
    get_profitability_service,
)
from app.services.soil_intelligence_service import (
    SoilHealthReport,
    SoilIntelligenceService,
    get_soil_intelligence_service,
)
from app.services.tts_service import TTSService, get_tts_service

logger = logging.getLogger("kisansaathi.api.crop_intelligence")

router = APIRouter()


# ------------------------------------------------------------------------------
# Request & Response Schemas
# ------------------------------------------------------------------------------

class SoilInputPayload(BaseModel):
    ph: float = Field(default=7.2, ge=3.5, le=11.0, description="Soil pH value")
    ec: float = Field(default=0.45, ge=0.0, le=20.0, description="Electrical Conductivity in dS/m")
    organic_carbon: float = Field(default=0.55, ge=0.0, le=10.0, description="Organic Carbon percentage (OC %)")
    nitrogen_kg_ha: float = Field(default=260.0, ge=0.0, le=1500.0, description="Available Nitrogen in kg/ha")
    phosphorus_kg_ha: float = Field(default=18.5, ge=0.0, le=200.0, description="Available Phosphorus in kg/ha")
    potassium_kg_ha: float = Field(default=220.0, ge=0.0, le=1000.0, description="Available Potassium in kg/ha")
    zinc_ppm: Optional[float] = Field(default=0.52, ge=0.0, le=50.0, description="Available Zinc in ppm")
    iron_ppm: Optional[float] = Field(default=5.8, ge=0.0, le=100.0, description="Available Iron in ppm")
    sulphur_ppm: Optional[float] = Field(default=8.5, ge=0.0, le=100.0, description="Available Sulphur in ppm")
    source: str = Field(default="manual_entry", description="manual_entry, soil_health_card, lab_report")


class FarmProfilePayload(BaseModel):
    farm_size_acres: float = Field(default=3.0, gt=0.0, le=500.0, description="Land size in acres")
    district: str = Field(default="Meerut", description="District name (Western UP pilot)")
    state: str = Field(default="Uttar Pradesh", description="State name")
    irrigation_source: str = Field(default="Tubewell", description="Tubewell, Canal, Rainfed, Drip, Multiple")
    soil_type: str = Field(default="Sandy Loam", description="Sandy Loam, Clay Loam, Loam, Alluvial")
    primary_goal: str = Field(default="max_profit", description="max_profit, highest_quality, max_yield, low_input")
    budget_inr: float = Field(default=50000.0, ge=1000.0, description="Available operating budget in INR")
    previous_crop: str = Field(default="Paddy (धान)", description="Crop previously harvested in field")
    season: str = Field(default="Rabi", description="Cropping season: Rabi, Kharif, Zaid")


class CropRecommendationRequest(BaseModel):
    farm: FarmProfilePayload = Field(default_factory=FarmProfilePayload)
    soil: SoilInputPayload = Field(default_factory=SoilInputPayload)


class CultivationPlanRequest(BaseModel):
    crop_id: str = Field(default="wheat", description="wheat, mustard, chickpea, potato, green_pea")
    farm_size_acres: float = Field(default=3.0, gt=0.0, le=500.0)
    soil: Optional[SoilInputPayload] = None


class VoiceSummaryRequest(BaseModel):
    top_crop_name_hindi: str = Field(default="गेहूं")
    suitability_score: int = Field(default=92)
    expected_profit_acre_inr: float = Field(default=34000.0)
    total_profit_farm_inr: float = Field(default=102000.0)
    key_advice_hindi: Optional[str] = None


# ------------------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------------------

@router.post("/soil-analysis", status_code=status.HTTP_200_OK)
async def analyze_soil_health(
    payload: SoilInputPayload,
    soil_service: SoilIntelligenceService = Depends(get_soil_intelligence_service),
) -> Dict[str, Any]:
    """Analyze soil laboratory parameters, compute Soil Health Score, and generate amendment prescriptions."""
    report = soil_service.analyze_soil(
        ph=payload.ph,
        ec=payload.ec,
        organic_carbon=payload.organic_carbon,
        nitrogen_kg_ha=payload.nitrogen_kg_ha,
        phosphorus_kg_ha=payload.phosphorus_kg_ha,
        potassium_kg_ha=payload.potassium_kg_ha,
        zinc_ppm=payload.zinc_ppm,
        iron_ppm=payload.iron_ppm,
        sulphur_ppm=payload.sulphur_ppm,
    )

    parameters_dict = {}
    for k, v in report.parameters.items():
        parameters_dict[k] = {
            "parameter": v.parameter,
            "value": v.value,
            "unit": v.unit,
            "rating": v.rating.value,
            "rating_hindi": v.rating_hindi,
            "ideal_range": v.ideal_range,
            "importance": v.importance,
            "action_required": v.action_required,
        }

    return {
        "status": "success",
        "soil_health_score": report.soil_health_score,
        "soil_reaction": report.soil_reaction.value,
        "soil_reaction_label_hindi": report.soil_reaction_label_hindi,
        "salinity_status": report.salinity_status,
        "salinity_status_hindi": report.salinity_status_hindi,
        "parameters": parameters_dict,
        "amendments": report.amendments,
        "npk_ratio_actual": report.npk_ratio_actual,
        "npk_ratio_ideal": report.npk_ratio_ideal,
        "summary_hindi": report.summary_hindi,
    }


@router.post("/recommend", status_code=status.HTTP_200_OK)
async def recommend_crops(
    payload: CropRecommendationRequest,
    db: AsyncSession = Depends(get_db),
    soil_service: SoilIntelligenceService = Depends(get_soil_intelligence_service),
    crop_service: CropRecommendationService = Depends(get_crop_recommendation_service),
) -> Dict[str, Any]:
    """Compare candidate crops based on soil, climate, water, rotation, and risk-adjusted economics."""
    soil_rep = soil_service.analyze_soil(
        ph=payload.soil.ph,
        ec=payload.soil.ec,
        organic_carbon=payload.soil.organic_carbon,
        nitrogen_kg_ha=payload.soil.nitrogen_kg_ha,
        phosphorus_kg_ha=payload.soil.phosphorus_kg_ha,
        potassium_kg_ha=payload.soil.potassium_kg_ha,
        zinc_ppm=payload.soil.zinc_ppm,
        iron_ppm=payload.soil.iron_ppm,
        sulphur_ppm=payload.soil.sulphur_ppm,
    )

    candidates = crop_service.recommend_crops(
        soil_report=soil_rep,
        farm_size_acres=payload.farm.farm_size_acres,
        district=payload.farm.district,
        state=payload.farm.state,
        irrigation_source=payload.farm.irrigation_source,
        soil_type=payload.farm.soil_type,
        primary_goal=payload.farm.primary_goal,
        budget_inr=payload.farm.budget_inr,
        previous_crop=payload.farm.previous_crop,
        season=payload.farm.season,
    )

    candidates_list: List[Dict[str, Any]] = []
    for cand in candidates:
        eco = cand.economics
        candidates_list.append({
            "crop_id": cand.crop_id,
            "crop_name": cand.crop_name,
            "crop_name_hindi": cand.crop_name_hindi,
            "scientific_name": cand.scientific_name,
            "best_varieties": cand.best_varieties,
            "suitability_score": cand.suitability_score,
            "rank": cand.rank,
            "matching_tier": cand.matching_tier,
            "matching_tier_hindi": cand.matching_tier_hindi,
            "sowing_window": cand.sowing_window,
            "duration_days": cand.duration_days,
            "primary_advantages_hindi": cand.primary_advantages_hindi,
            "cautions_and_risks_hindi": cand.cautions_and_risks_hindi,
            "scores_breakdown": {
                "soil_compatibility": cand.soil_compatibility_score,
                "irrigation_compatibility": cand.irrigation_compatibility_score,
                "rotation_benefit": cand.rotation_benefit_score,
                "profitability_score": eco.profitability_score,
            },
            "economics": {
                "risk_profile": eco.risk_profile,
                "risk_profile_hindi": eco.risk_profile_hindi,
                "total_cost_per_acre": eco.cost_breakdown.total_cost_per_acre,
                "total_cost_farm": eco.cost_breakdown.total_cost_farm,
                "cost_details": {
                    "seed": eco.cost_breakdown.seed_cost_inr,
                    "fertilizer": eco.cost_breakdown.fertilizer_and_manure_inr,
                    "irrigation": eco.cost_breakdown.irrigation_and_fuel_inr,
                    "plant_protection": eco.cost_breakdown.plant_protection_inr,
                    "machinery": eco.cost_breakdown.machinery_and_tractor_inr,
                    "labor": eco.cost_breakdown.labor_expenses_inr,
                    "post_harvest": eco.cost_breakdown.post_harvest_bagging_inr,
                },
                "scenarios": {
                    "conservative": {
                        "yield_per_acre": eco.conservative.expected_yield_quintals_per_acre,
                        "selling_price": eco.conservative.selling_price_per_quintal_inr,
                        "net_profit_per_acre": eco.conservative.net_profit_per_acre,
                        "total_net_profit_farm": eco.conservative.total_net_profit_farm,
                        "roi_pct": eco.conservative.return_on_investment_pct,
                        "assumptions_hindi": eco.conservative.key_assumptions_hindi,
                    },
                    "expected": {
                        "yield_per_acre": eco.expected.expected_yield_quintals_per_acre,
                        "selling_price": eco.expected.selling_price_per_quintal_inr,
                        "net_profit_per_acre": eco.expected.net_profit_per_acre,
                        "total_net_profit_farm": eco.expected.total_net_profit_farm,
                        "roi_pct": eco.expected.return_on_investment_pct,
                        "assumptions_hindi": eco.expected.key_assumptions_hindi,
                    },
                    "optimistic": {
                        "yield_per_acre": eco.optimistic.expected_yield_quintals_per_acre,
                        "selling_price": eco.optimistic.selling_price_per_quintal_inr,
                        "net_profit_per_acre": eco.optimistic.net_profit_per_acre,
                        "total_net_profit_farm": eco.optimistic.total_net_profit_farm,
                        "roi_pct": eco.optimistic.return_on_investment_pct,
                        "assumptions_hindi": eco.optimistic.key_assumptions_hindi,
                    },
                },
                "economic_verdict_hindi": eco.economic_verdict_hindi,
            },
        })

    # Optional DB record persistence for audit and historical tracking
    try:
        farm_prof = FarmProfile(
            district=payload.farm.district,
            state=payload.farm.state,
            farm_size_acres=payload.farm.farm_size_acres,
            soil_type=payload.farm.soil_type,
            irrigation_source=payload.farm.irrigation_source,
            primary_goal=payload.farm.primary_goal,
            budget_inr=payload.farm.budget_inr,
            previous_crop=payload.farm.previous_crop,
        )
        db.add(farm_prof)
        await db.flush()

        soil_sample = SoilSample(
            farm_profile_id=farm_prof.id,
            ph=payload.soil.ph,
            ec=payload.soil.ec,
            organic_carbon=payload.soil.organic_carbon,
            nitrogen_kg_ha=payload.soil.nitrogen_kg_ha,
            phosphorus_kg_ha=payload.soil.phosphorus_kg_ha,
            potassium_kg_ha=payload.soil.potassium_kg_ha,
            zinc_ppm=payload.soil.zinc_ppm,
            iron_ppm=payload.soil.iron_ppm,
            sulphur_ppm=payload.soil.sulphur_ppm,
            health_score=soil_rep.soil_health_score,
            amendment_recommendations=[a["title_hindi"] for a in soil_rep.amendments],
            source=payload.soil.source,
        )
        db.add(soil_sample)

        top_cand = candidates_list[0] if candidates_list else None
        advisory_rec = CropAdvisoryRecord(
            farm_profile_id=farm_prof.id,
            season=payload.farm.season,
            recommended_crops=candidates_list,
            selected_crop=top_cand["crop_name"] if top_cand else None,
            profitability_breakdown=top_cand["economics"] if top_cand else None,
        )
        db.add(advisory_rec)
        await db.commit()
    except Exception as exc:
        logger.warning("Could not persist farm profile to DB (continuing with response): %s", exc)
        try:
            # Otherwise the broken transaction turns a good answer into a 500 when the request ends
            await db.rollback()
        except Exception as rollback_exc:
            logger.warning("Rollback after failed save also failed: %s", rollback_exc)

    return {
        "status": "success",
        "farm_summary": {
            "district": payload.farm.district,
            "state": payload.farm.state,
            "acres": payload.farm.farm_size_acres,
            "soil_health_score": soil_rep.soil_health_score,
            "season": payload.farm.season,
            "irrigation": payload.farm.irrigation_source,
        },
        "soil_summary_hindi": soil_rep.summary_hindi,
        "recommended_crops": candidates_list,
        "best_crop_choice": candidates_list[0] if candidates_list else None,
    }


@router.post("/cultivation-plan", status_code=status.HTTP_200_OK)
async def generate_cultivation_plan(
    payload: CultivationPlanRequest,
    soil_service: SoilIntelligenceService = Depends(get_soil_intelligence_service),
    planner_service: CultivationPlannerService = Depends(get_cultivation_planner_service),
) -> Dict[str, Any]:
    """Generate 6-stage agronomic planner with exact fertilizer bag dosages customized to soil test."""
    soil_rep: Optional[SoilHealthReport] = None
    if payload.soil:
        soil_rep = soil_service.analyze_soil(
            ph=payload.soil.ph,
            ec=payload.soil.ec,
            organic_carbon=payload.soil.organic_carbon,
            nitrogen_kg_ha=payload.soil.nitrogen_kg_ha,
            phosphorus_kg_ha=payload.soil.phosphorus_kg_ha,
            potassium_kg_ha=payload.soil.potassium_kg_ha,
            zinc_ppm=payload.soil.zinc_ppm,
            iron_ppm=payload.soil.iron_ppm,
            sulphur_ppm=payload.soil.sulphur_ppm,
        )

    try:
        plan = planner_service.generate_plan(
            crop_id=payload.crop_id,
            farm_size_acres=payload.farm_size_acres,
            soil_report=soil_rep,
        )
    except PlanNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="There is no cultivation plan for this crop yet.",
        ) from exc

    bags = plan.total_fertilizer_budget_bags

    stages_list: List[Dict[str, Any]] = []
    for stg in plan.stages:
        stages_list.append({
            "stage_number": stg.stage_number,
            "stage_id": stg.stage_id,
            "stage_name": stg.stage_name,
            "stage_name_hindi": stg.stage_name_hindi,
            "day_range": stg.day_range,
            "critical_activities_hindi": stg.critical_activities_hindi,
            "fertilizer_recommendation_hindi": stg.fertilizer_recommendation_hindi,
            "irrigation_guidance_hindi": stg.irrigation_guidance_hindi,
            "pest_and_disease_vigilance_hindi": stg.pest_and_disease_vigilance_hindi,
            "quality_tip_hindi": stg.quality_tip_hindi,
        })

    return {
        "status": "success",
        "crop_name": plan.crop_name,
        "crop_name_hindi": plan.crop_name_hindi,
        "variety_selected": plan.variety_selected,
        "farm_size_acres": plan.farm_size_acres,
        "seed_rate_recommendation": plan.seed_rate_recommendation,
        "total_fertilizer_budget_bags": {
            "urea_bags_45kg": bags["यूरिया (Urea 45kg Bags)"],
            "dap_bags_50kg": bags["डीएपी (DAP 50kg Bags)"],
            "mop_bags_50kg": bags["पोटाश (MOP 50kg Bags)"],
        },
        "stages": stages_list,
        "quality_maximization_plan_hindi": plan.quality_maximization_plan_hindi,
        "harvest_and_mandi_strategy_hindi": plan.harvest_and_mandi_strategy_hindi,
    }


@router.post("/voice-summary", status_code=status.HTTP_200_OK)
async def generate_voice_summary(
    payload: VoiceSummaryRequest,
    tts_service: TTSService = Depends(get_tts_service),
) -> Response:
    """Synthesizes high-fidelity 24kHz Hindi spoken audio advisory via Gnani Timbre TTS."""
    spoken_script = (
        f"किसान भाई, आपकी मिट्टी एवं कृषि परिस्थितियों के विश्लेषण अनुसार इस रबी मौसम में {payload.top_crop_name_hindi} "
        f"आपके लिए सर्वोत्तम विकल्प है, जिसका उपयुक्तता स्कोर {payload.suitability_score} प्रतिशत है। "
        f"वैज्ञानिक विधि द्वारा प्रति एकड़ लगभग ₹{int(payload.expected_profit_acre_inr):,} "
        f"तथा आपके कुल खेत पर लगभग ₹{int(payload.total_profit_farm_inr):,} का शुद्ध मुनाफा अनुमानित है। "
    )
    if payload.key_advice_hindi:
        spoken_script += payload.key_advice_hindi
    else:
        spoken_script += "समय पर बुवाई, संतुलित उर्वरक और सही सिंचाई प्रबंधन से पैदावार और आमदनी दोनों बढ़ाई जा सकती हैं।"

    tts_res = await tts_service.synthesize(text=spoken_script)

    headers = {
        "Content-Type": "audio/wav",
        "X-Response-Text": urllib.parse.quote(spoken_script),
        "X-Transcript": urllib.parse.quote(f"फसल सिफारिश: {payload.top_crop_name_hindi}"),
        "X-Latency-TTS-Ms": str(int(round(tts_res.latency_ms))),
        "X-Speech-Simulated": "1" if getattr(tts_res, "is_mock", False) is True else "0",
    }

    return Response(
        content=tts_res.audio_bytes,
        media_type="audio/wav",
        headers=headers,
    )
