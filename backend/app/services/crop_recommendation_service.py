"""Crop Recommendation Engine for KisanSaathi-AI.

Implements multi-criteria decision analysis (MCDA) combining soil characteristics,
agro-climatic suitability (Western Uttar Pradesh / Meerut pilot), irrigation availability,
crop rotation history, and financial risk-adjusted profitability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional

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

logger = logging.getLogger("kisansaathi.services.crop_recommendation")


@dataclass
class CropRecommendationCandidate:
    crop_id: str
    crop_name: str
    crop_name_hindi: str
    scientific_name: str
    best_varieties: List[str]
    suitability_score: int  # 0 to 100
    rank: int
    matching_tier: str  # BEST_MATCH, HIGHLY_SUITABLE, MODERATE, NOT_RECOMMENDED
    matching_tier_hindi: str
    economics: CropEconomicsReport
    soil_compatibility_score: int
    irrigation_compatibility_score: int
    rotation_benefit_score: int
    primary_advantages_hindi: List[str]
    cautions_and_risks_hindi: List[str]
    sowing_window: str
    duration_days: str


class CropRecommendationService:
    """Evaluates and ranks prospective crops for a farm profile."""

    def __init__(
        self,
        soil_service: Optional[SoilIntelligenceService] = None,
        profit_service: Optional[ProfitabilityService] = None,
    ) -> None:
        self.soil_service = soil_service or get_soil_intelligence_service()
        self.profit_service = profit_service or get_profitability_service()

    def recommend_crops(
        self,
        soil_report: SoilHealthReport,
        farm_size_acres: float = 3.0,
        district: str = "Meerut",
        state: str = "Uttar Pradesh",
        irrigation_source: str = "Tubewell",
        soil_type: str = "Sandy Loam",
        primary_goal: str = "max_profit",
        budget_inr: float = 50000.0,
        previous_crop: str = "Paddy (धान)",
        season: str = "Rabi",
    ) -> List[CropRecommendationCandidate]:
        """Compute ranked crop candidates with multi-factor scoring."""
        ph = 7.2
        ec = 0.5
        oc = 0.6
        for param_key, param_obj in soil_report.parameters.items():
            if param_key == "organic_carbon":
                oc = param_obj.value
        # Use soil report pH if present in raw attributes
        raw_ph = getattr(soil_report, "ph", 7.2)
        if isinstance(raw_ph, float):
            ph = raw_ph

        candidates_pool = [
            {
                "id": "wheat",
                "name": "Wheat",
                "name_hindi": "गेहूं",
                "scientific": "Triticum aestivum",
                "varieties": ["HD-2967", "HD-3086", "DBW-187 (Karan Vandana)", "PBW-550"],
                "ideal_ph_min": 6.5,
                "ideal_ph_max": 7.8,
                "water_need": "HIGH",  # 4-5 irrigations
                "min_budget_per_acre": 16000.0,
                "sowing_window": "15 नवंबर से 30 नवंबर (सर्वोत्तम)",
                "duration": "130 - 140 दिन",
                "advantages": [
                    "न्यूनतम समर्थन मूल्य (MSP ₹2,425/क्विंटल) की पक्की सरकारी खरीद गारंटी",
                    "पश्चिमी उत्तर प्रदेश की जलोढ़ मिट्टी (Alluvial Loam) के लिए पूर्णतः अनुकूल",
                    "तूड़ी / भूसे का उच्च बाजार मूल्य (प्रति एकड़ ₹6,000 - ₹8,500 अतिरिक्त आय)",
                ],
                "cautions": [
                    "मार्च में तापमान अचानक बढ़ने (टर्मिनल हीट) से दाना सिकुड़ने का खतरा",
                    "सिंचाई के 4-5 पानी (विशेष रूप से ताज मूल / CRI अवस्था) अत्यंत आवश्यक",
                ],
            },
            {
                "id": "mustard",
                "name": "Mustard",
                "name_hindi": "सरसों / राई",
                "scientific": "Brassica juncea",
                "varieties": ["Pusa Bold", "RH-749", "Giriraj", "NRCHB-101"],
                "ideal_ph_min": 6.0,
                "ideal_ph_max": 8.2,
                "water_need": "LOW_TO_MEDIUM",  # 2 irrigations
                "min_budget_per_acre": 11000.0,
                "sowing_window": "10 अक्टूबर से 25 अक्टूबर",
                "duration": "115 - 125 दिन",
                "advantages": [
                    "कम पानी (मात्र 2 सिंचाई) एवं कम खाद लागत में उच्च शुद्ध मुनाफा",
                    "तेल मिलों एवं स्थानीय मंडियों में वर्ष भर नकदी मांग",
                    "गेहूं की तुलना में 30-40% कम पूंजी निवेश में बेहतर ROI",
                ],
                "cautions": [
                    "दिसंबर-जनवरी में माहू (लाही/एफिड) कीट का प्रकोप होने पर तत्काल नियंत्रण जरूरी",
                    "फूल आते समय पाले (Frost) व बादल छाए रहने से पैदावार प्रभावित हो सकती है",
                ],
            },
            {
                "id": "chickpea",
                "name": "Chickpea (Chana)",
                "name_hindi": "चना",
                "scientific": "Cicer arietinum",
                "varieties": ["Pusa 362", "Pant G-186", "JG-14", "GNG-1581"],
                "ideal_ph_min": 6.2,
                "ideal_ph_max": 7.6,
                "water_need": "LOW",  # 1-2 light irrigations
                "min_budget_per_acre": 12000.0,
                "sowing_window": "20 अक्टूबर से 10 नवंबर",
                "duration": "120 - 130 दिन",
                "advantages": [
                    "धान के बाद दलहन लगाने से मिट्टी में वायुमंडलीय नाइट्रोजन स्थिरीकरण (भूमि सुधार)",
                    "अत्यंत कम जल आवश्यकता (नहर/ट्यूबवेल पर कम निर्भरता)",
                    "उच्च पोषण व दाल मिलों में ₹5,440/क्विंटल से अधिक भाव",
                ],
                "cautions": [
                    "भारी मिट्टी या जलभराव होने पर उकठा (Wilt) रोग का भारी खतरा",
                    "फली बनते समय सुंडी (Pod Borer) से बचाव हेतु फेरोमोन ट्रैप अनिवार्य",
                ],
            },
            {
                "id": "potato",
                "name": "Potato",
                "name_hindi": "आलू",
                "scientific": "Solanum tuberosum",
                "varieties": ["Kufri Pukhraj (अगेती)", "Kufri Chipsona (चिप्स हेतु)", "Kufri Jyoti"],
                "ideal_ph_min": 5.5,
                "ideal_ph_max": 7.0,
                "water_need": "HIGH",  # 6-7 frequent light irrigations
                "min_budget_per_acre": 38000.0,
                "sowing_window": "15 अक्टूबर से 5 नवंबर",
                "duration": "85 - 105 दिन",
                "advantages": [
                    "प्रति एकड़ उच्चतम पैदावार (110 - 150 क्विंटल) एवं सर्वाधिक सकल नकदी प्रवाह",
                    "पश्चिमी उत्तर प्रदेश (मेरठ, आगरा, अलीगढ़) में मजबूत कोल्ड स्टोरेज एवं चिप्स उद्योग लिंकेज",
                    "कम समय (90 दिन) में खेत खाली होकर जायद/गर्मियों की फसल (मूंग/मक्का) का अवसर",
                ],
                "cautions": [
                    "अत्यधिक पूंजी निवेश (बीज कंद व खाद पर प्रति एकड़ ₹38,000+ लागत)",
                    "कटाई के समय बाजार में भारी आवक होने पर भाव गिरने का बाजार जोखिम",
                ],
            },
            {
                "id": "green_pea",
                "name": "Green Pea",
                "name_hindi": "हरी मटर (सब्जी)",
                "scientific": "Pisum sativum",
                "varieties": ["Arkel (आर्कल)", "Azad Pea-1", "Kashi Nandini"],
                "ideal_ph_min": 6.0,
                "ideal_ph_max": 7.5,
                "water_need": "MEDIUM",
                "min_budget_per_acre": 18000.0,
                "sowing_window": "अक्टूबर प्रथम पखवाड़ा (अगेती) अथवा नवंबर",
                "duration": "65 - 75 दिन (कम अवधि)",
                "advantages": [
                    "मात्र 70 दिन में फसल तैयार, अगेती बाजार में ₹35-50/किग्रा का प्रीमियम भाव",
                    "दिल्ली-एनसीआर मंडी की नजदीकी का मेरठ के किसानों को सीधा लॉजिस्टिक्स लाभ",
                    "खेत खाली होने के बाद गेहूं की पछेती बुवाई या वसंतकालीन गन्ना लगाना संभव",
                ],
                "cautions": [
                    "तुड़ाई (Picking) हेतु समय पर पर्याप्त महिला/श्रमिक मजदूरी आवश्यक",
                    "अत्यधिक नमी या कोहरा होने पर चूर्णिल आसिता (Powdery Mildew) का खतरा",
                ],
            },
        ]

        scored_candidates: List[CropRecommendationCandidate] = []

        budget_per_acre = budget_inr / max(0.5, farm_size_acres)

        for item in candidates_pool:
            crop_id = item["id"]
            # 1. Soil Compatibility Score (0-100)
            soil_score = 80
            if item["ideal_ph_min"] <= ph <= item["ideal_ph_max"]:
                soil_score = 95
            elif (item["ideal_ph_min"] - 0.5) <= ph <= (item["ideal_ph_max"] + 0.5):
                soil_score = 80
            else:
                soil_score = 55

            if "potato" in crop_id and ph > 7.5:
                soil_score -= 20  # Potato prefers slightly acidic/neutral friable soils
            if "chickpea" in crop_id and "clay" in soil_type.lower():
                soil_score -= 20  # Chana hates heavy waterlogged clays

            # 2. Irrigation Compatibility Score (0-100)
            irri_score = 80
            irri_lower = irrigation_source.lower()
            if "tubewell" in irri_lower or "borewell" in irri_lower or "multiple" in irri_lower:
                irri_score = 95
            elif "drip" in irri_lower:
                irri_score = 98 if crop_id in ("potato", "green_pea") else 90
            elif "canal" in irri_lower:
                irri_score = 90 if crop_id in ("wheat", "mustard") else 75
            else:  # rainfed
                if crop_id in ("mustard", "chickpea"):
                    irri_score = 85
                else:
                    irri_score = 35  # Wheat/Potato risky in rainfed

            # 3. Crop Rotation Benefit Score (0-100)
            rot_score = 75
            prev_lower = previous_crop.lower()
            if "paddy" in prev_lower or "धान" in prev_lower:
                if crop_id in ("chickpea", "green_pea"):
                    rot_score = 95  # Legume after cereal is premier rotation
                elif crop_id == "wheat":
                    rot_score = 85  # Classic Paddy-Wheat cropping system
                elif crop_id == "mustard":
                    rot_score = 90
                elif crop_id == "potato":
                    rot_score = 80
            elif "legume" in prev_lower or "moong" in prev_lower or "उड़द" in prev_lower:
                if crop_id == "wheat":
                    rot_score = 98  # Wheat thrives after legume
                elif crop_id in ("chickpea", "green_pea"):
                    rot_score = 60  # Avoid pulse after pulse

            # 4. Economic Performance
            economics = self.profit_service.compute_economics(
                crop_key=crop_id,
                farm_size_acres=farm_size_acres,
            )
            profit_score = economics.profitability_score

            # 5. Budget Feasibility Penalties
            budget_ok = budget_per_acre >= item["min_budget_per_acre"]
            if not budget_ok:
                profit_score = max(20, profit_score - 25)

            # Weighted Composite Score based on farmer goal
            goal_lower = primary_goal.lower()
            if "profit" in goal_lower:
                final_score = int(
                    (profit_score * 0.45)
                    + (soil_score * 0.25)
                    + (irri_score * 0.20)
                    + (rot_score * 0.10)
                )
            elif "risk" in goal_lower or "low_input" in goal_lower:
                # Penalize high cost / volatile crops like potato
                risk_bonus = 20 if item["id"] in ("wheat", "mustard") else -15
                final_score = int(
                    (soil_score * 0.35)
                    + (irri_score * 0.30)
                    + (profit_score * 0.25)
                    + (rot_score * 0.10)
                    + risk_bonus
                )
            elif "quality" in goal_lower:
                final_score = int(
                    (soil_score * 0.40)
                    + (irri_score * 0.25)
                    + (profit_score * 0.25)
                    + (rot_score * 0.10)
                )
            else:  # sustainable / default
                final_score = int(
                    (rot_score * 0.35)
                    + (soil_score * 0.35)
                    + (profit_score * 0.20)
                    + (irri_score * 0.10)
                )

            final_score = max(25, min(99, final_score))

            if final_score >= 88:
                tier = "BEST_MATCH"
                tier_hi = "सर्वोत्तम विकल्प (Best Match)"
            elif final_score >= 76:
                tier = "HIGHLY_SUITABLE"
                tier_hi = "अत्यधिक उपयुक्त (Highly Suitable)"
            elif final_score >= 60:
                tier = "MODERATE"
                tier_hi = "मध्यम विकल्प (Moderately Suitable)"
            else:
                tier = "NOT_RECOMMENDED"
                tier_hi = "कम उपयुक्त (Low Suitability)"

            candidate = CropRecommendationCandidate(
                crop_id=crop_id,
                crop_name=item["name"],
                crop_name_hindi=item["name_hindi"],
                scientific_name=item["scientific"],
                best_varieties=item["varieties"],
                suitability_score=final_score,
                rank=0,
                matching_tier=tier,
                matching_tier_hindi=tier_hi,
                economics=economics,
                soil_compatibility_score=soil_score,
                irrigation_compatibility_score=irri_score,
                rotation_benefit_score=rot_score,
                primary_advantages_hindi=item["advantages"],
                cautions_and_risks_hindi=item["cautions"],
                sowing_window=item["sowing_window"],
                duration_days=item["duration"],
            )
            scored_candidates.append(candidate)

        # Sort by suitability score descending
        scored_candidates.sort(key=lambda c: c.suitability_score, reverse=True)
        for idx, cand in enumerate(scored_candidates):
            cand.rank = idx + 1

        return scored_candidates


# Global singleton instance
_crop_service: Optional[CropRecommendationService] = None


def get_crop_recommendation_service() -> CropRecommendationService:
    global _crop_service
    if _crop_service is None:
        _crop_service = CropRecommendationService()
    return _crop_service
