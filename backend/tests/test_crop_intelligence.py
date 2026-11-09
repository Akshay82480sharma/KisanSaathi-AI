"""Comprehensive unit and integration tests for AI Crop & Profit Advisor module.

Verifies:
1. Soil Health Card parsing, nutrient ratings, and corrective amendment generation.
2. Enterprise budget and 3-scenario profitability calculation (Conservative, Expected, Optimistic).
3. Multi-criteria crop recommendation scoring and ranking for Western UP pilot (Meerut).
4. Stage-by-stage 6-phase cultivation planner with tailored fertilizer dosage.
5. REST API endpoints under /api/v1/crop-intelligence/.
"""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.main import app
from app.services.crop_recommendation_service import (
    CropRecommendationService,
    get_crop_recommendation_service,
)
from app.services.cultivation_planner_service import (
    CultivationPlannerService,
    get_cultivation_planner_service,
)
from app.services.profitability_service import (
    ProfitabilityService,
    get_profitability_service,
)
from app.services.soil_intelligence_service import (
    NutrientRating,
    SoilHealthReport,
    SoilIntelligenceService,
    SoilReaction,
    get_soil_intelligence_service,
)


@pytest.fixture
def soil_service() -> SoilIntelligenceService:
    return get_soil_intelligence_service()


@pytest.fixture
def profit_service() -> ProfitabilityService:
    return get_profitability_service()


@pytest.fixture
def crop_service() -> CropRecommendationService:
    return get_crop_recommendation_service()


@pytest.fixture
def planner_service() -> CultivationPlannerService:
    return get_cultivation_planner_service()


class TestSoilIntelligenceService:
    """Tests for Soil Health Card evaluation and amendment generation."""

    def test_neutral_fertile_soil(self, soil_service: SoilIntelligenceService):
        report = soil_service.analyze_soil(
            ph=7.2,
            ec=0.45,
            organic_carbon=0.80,
            nitrogen_kg_ha=320.0,
            phosphorus_kg_ha=22.0,
            potassium_kg_ha=240.0,
            zinc_ppm=0.75,
            iron_ppm=5.5,
            sulphur_ppm=12.0,
        )
        assert report.soil_reaction == SoilReaction.NEUTRAL
        assert report.soil_health_score >= 85
        assert len(report.amendments) == 0  # No emergency amendment needed
        assert report.parameters["organic_carbon"].rating == NutrientRating.HIGH

    def test_alkaline_sodic_soil_triggers_gypsum(self, soil_service: SoilIntelligenceService):
        report = soil_service.analyze_soil(
            ph=8.8,
            ec=1.8,
            organic_carbon=0.35,  # Low
            nitrogen_kg_ha=190.0,  # Low
            phosphorus_kg_ha=8.0,  # Low
            potassium_kg_ha=150.0,  # Medium
            zinc_ppm=0.40,  # Deficient
        )
        assert report.soil_reaction == SoilReaction.STRONGLY_ALKALINE_SODIC
        assert report.soil_health_score < 60
        # Must prescribe Gypsum and Zinc
        amendment_titles = [a["title"] for a in report.amendments]
        assert any("Gypsum" in t or "Alkaline" in t for t in amendment_titles)
        assert any("Zinc" in t for t in amendment_titles)
        assert any("Organic" in t for t in amendment_titles)


class TestProfitabilityService:
    """Tests for CACP cost of cultivation and 3-scenario economics."""

    def test_wheat_profitability_scenarios(self, profit_service: ProfitabilityService):
        report = profit_service.compute_economics(
            crop_key="wheat",
            farm_size_acres=3.0,
        )
        assert report.crop_name == "Wheat"
        assert report.cost_breakdown.total_cost_per_acre > 12000.0
        assert report.cost_breakdown.total_cost_farm == report.cost_breakdown.total_cost_per_acre * 3.0

        # Scenario hierarchy
        assert report.conservative.net_profit_per_acre < report.expected.net_profit_per_acre
        assert report.expected.net_profit_per_acre < report.optimistic.net_profit_per_acre
        assert report.expected.return_on_investment_pct > 0.0
        assert "MSP" in report.expected.price_source_benchmark

    def test_mustard_profitability_low_cost(self, profit_service: ProfitabilityService):
        report = profit_service.compute_economics(
            crop_key="mustard",
            farm_size_acres=2.0,
        )
        assert report.crop_name == "Mustard"
        # Mustard has lower cost of cultivation than wheat
        assert report.cost_breakdown.total_cost_per_acre < 16000.0
        assert report.expected.net_profit_per_acre > 15000.0


class TestCropRecommendationService:
    """Tests for MCDA crop scoring for Western UP / Meerut."""

    def test_recommendation_ranking_for_meerut(
        self,
        soil_service: SoilIntelligenceService,
        crop_service: CropRecommendationService,
    ):
        soil_rep = soil_service.analyze_soil(
            ph=7.2,
            ec=0.5,
            organic_carbon=0.65,
            nitrogen_kg_ha=290.0,
            phosphorus_kg_ha=18.0,
            potassium_kg_ha=210.0,
            zinc_ppm=0.65,
        )
        candidates = crop_service.recommend_crops(
            soil_report=soil_rep,
            farm_size_acres=3.0,
            district="Meerut",
            state="Uttar Pradesh",
            irrigation_source="Tubewell",
            primary_goal="max_profit",
            previous_crop="Paddy (धान)",
        )
        assert len(candidates) >= 4
        assert candidates[0].rank == 1
        assert candidates[0].suitability_score >= candidates[1].suitability_score

        # Top candidate must have valid agronomic and economic data
        top = candidates[0]
        assert len(top.best_varieties) >= 2
        assert len(top.primary_advantages_hindi) >= 1
        assert top.economics.expected.total_net_profit_farm > 0.0


class TestCultivationPlannerService:
    """Tests for 6-stage agronomic planner."""

    def test_wheat_stage_schedule(self, planner_service: CultivationPlannerService):
        plan = planner_service.generate_plan(crop_id="wheat", farm_size_acres=3.0)
        assert plan.crop_name == "Wheat"
        assert len(plan.stages) == 6
        assert plan.stages[0].stage_id == "pre_sowing"
        assert plan.stages[1].stage_id == "germination_cri"
        assert "यूरिया (Urea 45kg Bags)" in plan.total_fertilizer_budget_bags
        assert plan.total_fertilizer_budget_bags["यूरिया (Urea 45kg Bags)"] > 0


class TestCropIntelligenceAPIEndpoints:
    """End-to-end API tests against FastAPI router."""

    @pytest.mark.asyncio
    async def test_soil_analysis_api(self, async_client: httpx.AsyncClient):
        payload = {
            "ph": 7.4,
            "ec": 0.55,
            "organic_carbon": 0.60,
            "nitrogen_kg_ha": 280.0,
            "phosphorus_kg_ha": 16.0,
            "potassium_kg_ha": 210.0,
            "zinc_ppm": 0.55,
        }
        res = await async_client.post("/api/v1/crop-intelligence/soil-analysis", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "success"
        assert "soil_health_score" in data
        assert "parameters" in data
        assert "summary_hindi" in data

    @pytest.mark.asyncio
    async def test_crop_recommend_api(
        self,
        async_client: httpx.AsyncClient,
        async_db_session: AsyncSession,
    ):
        app.dependency_overrides[get_db] = lambda: async_db_session
        try:
            payload = {
                "farm": {
                    "farm_size_acres": 3.0,
                    "district": "Meerut",
                    "state": "Uttar Pradesh",
                    "irrigation_source": "Tubewell",
                    "soil_type": "Sandy Loam",
                    "primary_goal": "max_profit",
                    "budget_inr": 60000.0,
                    "previous_crop": "Paddy (धान)",
                    "season": "Rabi",
                },
                "soil": {
                    "ph": 7.2,
                    "ec": 0.45,
                    "organic_carbon": 0.58,
                    "nitrogen_kg_ha": 270.0,
                    "phosphorus_kg_ha": 19.0,
                    "potassium_kg_ha": 220.0,
                },
            }
            res = await async_client.post("/api/v1/crop-intelligence/recommend", json=payload)
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "success"
            assert len(data["recommended_crops"]) >= 4
            assert data["best_crop_choice"]["crop_name"] in ["Wheat", "Mustard", "Potato", "Chickpea", "Green Pea"]
        finally:
            app.dependency_overrides.pop(get_db, None)

    @pytest.mark.asyncio
    async def test_cultivation_plan_api(self, async_client: httpx.AsyncClient):
        payload = {
            "crop_id": "wheat",
            "farm_size_acres": 2.5,
            "soil": {
                "ph": 7.1,
                "ec": 0.4,
                "organic_carbon": 0.65,
                "nitrogen_kg_ha": 290.0,
                "phosphorus_kg_ha": 20.0,
                "potassium_kg_ha": 230.0,
            },
        }
        res = await async_client.post("/api/v1/crop-intelligence/cultivation-plan", json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "success"
        assert len(data["stages"]) == 6
        assert "seed_rate_recommendation" in data

    @pytest.mark.asyncio
    async def test_voice_summary_api(self, async_client: httpx.AsyncClient):
        payload = {
            "top_crop_name_hindi": "गेहूं",
            "suitability_score": 94,
            "expected_profit_acre_inr": 34500.0,
            "total_profit_farm_inr": 103500.0,
        }
        res = await async_client.post("/api/v1/crop-intelligence/voice-summary", json=payload)
        assert res.status_code == 200
        assert res.content.startswith(b"RIFF")
        assert "x-response-text" in res.headers
