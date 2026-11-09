"""Farm Economics & Profitability Optimization Engine for KisanSaathi-AI.

Implements official Government of India CACP (Commission for Agricultural Costs & Prices)
Cost of Cultivation (A2 + Family Labour) methodology combined with Agmarknet / e-NAM
market price benchmarks and official MSP (Minimum Support Price).

Calculates Net Profit:
    Net Profit = Gross Revenue - Total Production Cost

Provides 3 realistic risk scenarios:
- Conservative (Weather shock, lower market price)
- Expected (Standard ICAR yield, modal mandi/MSP price)
- Optimistic (Optimal management, high quality grade premium)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("kisansaathi.services.profitability")


@dataclass
class CostBreakdown:
    seed_cost_inr: float  # बीज लागत
    fertilizer_and_manure_inr: float  # उर्वरक एवं गोबर खाद
    irrigation_and_fuel_inr: float  # सिंचाई व बिजली/डीजल
    plant_protection_inr: float  # कीटनाशक, फफूंदनाशी एवं जैविक उपचार
    machinery_and_tractor_inr: float  # जुताई, बुवाई व कंबाइन हार्वेस्टर किराया
    labor_expenses_inr: float  # निराई, गुड़ाई व कटाई मजदूरी
    post_harvest_bagging_inr: float  # मड़ाई, भराई व मंडी परिवहन
    total_cost_per_acre: float
    total_cost_farm: float


@dataclass
class ScenarioOutcome:
    scenario_name: str
    scenario_label_hindi: str
    expected_yield_quintals_per_acre: float
    total_production_quintals: float
    selling_price_per_quintal_inr: float
    price_source_benchmark: str
    byproduct_revenue_per_acre_inr: float  # भूसा / चारा मूल्य
    gross_revenue_per_acre: float
    total_cost_per_acre: float
    net_profit_per_acre: float
    total_net_profit_farm: float
    return_on_investment_pct: float  # ROI %
    key_assumptions_hindi: str


@dataclass
class CropEconomicsReport:
    crop_name: str
    crop_name_hindi: str
    farm_size_acres: float
    cost_breakdown: CostBreakdown
    conservative: ScenarioOutcome
    expected: ScenarioOutcome
    optimistic: ScenarioOutcome
    risk_profile: str  # LOW, MODERATE, HIGH
    risk_profile_hindi: str
    profitability_score: int  # 0 to 100
    economic_verdict_hindi: str


class ProfitabilityService:
    """Calculates enterprise budgets and risk-adjusted farm profitability."""

    # Baseline cost and price models grounded in Western Uttar Pradesh (Meerut) agro-economics
    # Cost figures per acre (CACP A2+FL benchmark + prevailing input rates)
    CROP_BENCHMARKS = {
        "wheat": {
            "name": "Wheat",
            "name_hindi": "गेहूं",
            "base_cost": {
                "seed": 1800.0,  # 40 kg certified seed @ ₹45/kg
                "fertilizer": 3400.0,  # Urea (2.5 bags) + DAP (1 bag) + MOP + Zinc
                "irrigation": 3000.0,  # 4-5 tubewell irrigations
                "plant_protection": 1200.0,  # Herbicide + fungicide (rust)
                "machinery": 3500.0,  # 2 ploughings + rotavator + sowing + harvest
                "labor": 2600.0,  # Field prep + weeding + handling
                "post_harvest": 1000.0,  # Bagging + mandi transport
            },
            "yield_quintals_acre": {"conservative": 17.0, "expected": 22.0, "optimistic": 26.5},
            "price_inr_quintal": {"conservative": 2275.0, "expected": 2425.0, "optimistic": 2650.0},
            "byproduct_inr_acre": {"conservative": 5000.0, "expected": 7000.0, "optimistic": 8500.0},  # Wheat straw (भूसा)
            "msp_benchmark": "Government MSP 2024-25: ₹2,275/q | 2025-26: ₹2,425/q",
            "risk_profile": "LOW",
            "risk_hindi": "कम जोखिम (स्थिर बाजार, गारंटीकृत MSP खरीद, भूसे का अतिरिक्त मुनाफा)",
        },
        "mustard": {
            "name": "Mustard",
            "name_hindi": "सरसों / राई",
            "base_cost": {
                "seed": 950.0,  # 1.5 - 2 kg hybrid seed @ ₹500/kg
                "fertilizer": 2600.0,  # DAP + Urea + Sulphur (Bent/Gypsum)
                "irrigation": 1600.0,  # 2 light irrigations
                "plant_protection": 1500.0,  # Aphid / white rust control
                "machinery": 2800.0,  # Ploughing + threshing
                "labor": 2400.0,  # Thinning + harvesting
                "post_harvest": 650.0,  # Bagging
            },
            "yield_quintals_acre": {"conservative": 6.5, "expected": 8.5, "optimistic": 11.0},
            "price_inr_quintal": {"conservative": 5200.0, "expected": 5650.0, "optimistic": 6300.0},
            "byproduct_inr_acre": {"conservative": 800.0, "expected": 1200.0, "optimistic": 1500.0},
            "msp_benchmark": "Government MSP 2024-25: ₹5,650/q | e-NAM Mandi Modal Rate",
            "risk_profile": "LOW_TO_MODERATE",
            "risk_hindi": "मध्यम जोखिम (कम पानी व कम लागत, तेल प्रतिशत अनुसार आकर्षक प्रीमियम)",
        },
        "chickpea": {
            "name": "Chickpea (Chana)",
            "name_hindi": "चना",
            "base_cost": {
                "seed": 2400.0,  # 30 kg certified seed @ ₹80/kg
                "fertilizer": 1900.0,  # DAP (1 bag) + Rhizobium seed treatment
                "irrigation": 1400.0,  # 1-2 light irrigations
                "plant_protection": 1800.0,  # Pod borer (HaNPV / Emamectin)
                "machinery": 2600.0,  # Sowing + threshing
                "labor": 2200.0,  # Weeding + harvesting
                "post_harvest": 700.0,
            },
            "yield_quintals_acre": {"conservative": 6.0, "expected": 8.0, "optimistic": 10.5},
            "price_inr_quintal": {"conservative": 5000.0, "expected": 5440.0, "optimistic": 6100.0},
            "byproduct_inr_acre": {"conservative": 1500.0, "expected": 2200.0, "optimistic": 2800.0},
            "msp_benchmark": "Government MSP 2024-25: ₹5,440/q | NAFED procurement",
            "risk_profile": "MODERATE",
            "risk_hindi": "मध्यम जोखिम (जलभराव से नुकसान संभव, लेकिन मिट्टी में नाइट्रोजन बढ़ाता है)",
        },
        "potato": {
            "name": "Potato",
            "name_hindi": "आलू",
            "base_cost": {
                "seed": 16000.0,  # 12-14 quintals seed tubers @ ₹1,200/q
                "fertilizer": 6500.0,  # Heavy NPK + FYM + micro-nutrients
                "irrigation": 4500.0,  # 6-7 furrow irrigations
                "plant_protection": 3500.0,  # Early & Late Blight sprays (Mancozeb)
                "machinery": 4800.0,  # Ridge making + digger harvesting
                "labor": 5500.0,  # Grading + picking + bagging
                "post_harvest": 2200.0,  # Cold storage advance + sacks
            },
            "yield_quintals_acre": {"conservative": 90.0, "expected": 125.0, "optimistic": 155.0},
            "price_inr_quintal": {"conservative": 850.0, "expected": 1350.0, "optimistic": 1900.0},
            "byproduct_inr_acre": {"conservative": 0.0, "expected": 0.0, "optimistic": 0.0},
            "msp_benchmark": "Mandi Modal Spot Rate (Western UP Mandis / Cold Storage Gate)",
            "risk_profile": "HIGH",
            "risk_hindi": "उच्च जोखिम एवं उच्च मुनाफा (अत्यधिक पूंजी लागत, बाजार भाव में तेज उतार-चढ़ाव)",
        },
        "green_pea": {
            "name": "Green Pea",
            "name_hindi": "हरी मटर (सब्जी)",
            "base_cost": {
                "seed": 4500.0,  # 35-40 kg seed @ ₹120/kg
                "fertilizer": 2800.0,  # DAP + SSP + bio-fertilizer
                "irrigation": 2200.0,  # 2-3 irrigations
                "plant_protection": 1600.0,  # Pod borer & powdery mildew
                "machinery": 2400.0,  # Field preparation + sowing
                "labor": 5000.0,  # Hand picking in multiple flushes (तुड़ाई)
                "post_harvest": 1000.0,
            },
            "yield_quintals_acre": {"conservative": 30.0, "expected": 42.0, "optimistic": 55.0},
            "price_inr_quintal": {"conservative": 2000.0, "expected": 3200.0, "optimistic": 4500.0},
            "byproduct_inr_acre": {"conservative": 1200.0, "expected": 1800.0, "optimistic": 2400.0},
            "msp_benchmark": "Delhi-NCR Wholesale Terminal Market Benchmark",
            "risk_profile": "MODERATE_TO_HIGH",
            "risk_hindi": "मध्यम से उच्च जोखिम (कम समय की 70 दिन की नकदी फसल, अगेती बाजार में भारी मुनाफा)",
        },
    }

    def compute_economics(
        self,
        crop_key: str,
        farm_size_acres: float = 1.0,
        budget_adjustment_factor: float = 1.0,
    ) -> CropEconomicsReport:
        """Calculate complete cost, revenue, and scenario profitability for given crop."""
        crop_data = self.CROP_BENCHMARKS.get(crop_key.lower())
        if not crop_data:
            # Fallback to wheat benchmark if unknown
            crop_data = self.CROP_BENCHMARKS["wheat"]

        base_costs = crop_data["base_cost"]
        seed_cost = base_costs["seed"] * budget_adjustment_factor
        fert_cost = base_costs["fertilizer"] * budget_adjustment_factor
        irri_cost = base_costs["irrigation"]
        prot_cost = base_costs["plant_protection"]
        mach_cost = base_costs["machinery"]
        labr_cost = base_costs["labor"]
        post_cost = base_costs["post_harvest"]

        total_cost_per_acre = (
            seed_cost + fert_cost + irri_cost + prot_cost + mach_cost + labr_cost + post_cost
        )
        total_cost_farm = total_cost_per_acre * farm_size_acres

        cost_breakdown = CostBreakdown(
            seed_cost_inr=round(seed_cost, 2),
            fertilizer_and_manure_inr=round(fert_cost, 2),
            irrigation_and_fuel_inr=round(irri_cost, 2),
            plant_protection_inr=round(prot_cost, 2),
            machinery_and_tractor_inr=round(mach_cost, 2),
            labor_expenses_inr=round(labr_cost, 2),
            post_harvest_bagging_inr=round(post_cost, 2),
            total_cost_per_acre=round(total_cost_per_acre, 2),
            total_cost_farm=round(total_cost_farm, 2),
        )

        # Scenarios
        def build_scenario(name: str, label_hi: str, factor_key: str, assumption_hi: str) -> ScenarioOutcome:
            yld_acre = crop_data["yield_quintals_acre"][factor_key]
            total_yld = round(yld_acre * farm_size_acres, 2)
            price_q = crop_data["price_inr_quintal"][factor_key]
            byproduct_acre = crop_data["byproduct_inr_acre"][factor_key]

            gross_rev_acre = round((yld_acre * price_q) + byproduct_acre, 2)
            net_prof_acre = round(gross_rev_acre - total_cost_per_acre, 2)
            total_net_prof = round(net_prof_acre * farm_size_acres, 2)

            roi = round((net_prof_acre / max(1.0, total_cost_per_acre)) * 100.0, 1)

            return ScenarioOutcome(
                scenario_name=name,
                scenario_label_hindi=label_hi,
                expected_yield_quintals_per_acre=yld_acre,
                total_production_quintals=total_yld,
                selling_price_per_quintal_inr=price_q,
                price_source_benchmark=crop_data["msp_benchmark"],
                byproduct_revenue_per_acre_inr=byproduct_acre,
                gross_revenue_per_acre=gross_rev_acre,
                total_cost_per_acre=round(total_cost_per_acre, 2),
                net_profit_per_acre=net_prof_acre,
                total_net_profit_farm=total_net_prof,
                return_on_investment_pct=roi,
                key_assumptions_hindi=assumption_hi,
            )

        conservative = build_scenario(
            "Conservative",
            "प्रतिकूल स्थिति (Conservative)",
            "conservative",
            "मौसम की बेरुखी अथवा कटाई के तुरंत बाद मंडी में मंदी का भाव",
        )
        expected = build_scenario(
            "Expected",
            "सामान्य / अपेक्षित (Expected)",
            "expected",
            "वैज्ञानिक विधि द्वारा सामान्य पैदावार एवं औसत मंडी / सरकारी MSP भाव",
        )
        optimistic = build_scenario(
            "Optimistic",
            "उत्तम / अनुकूल स्थिति (Optimistic)",
            "optimistic",
            "सर्वोत्तम दाने की गुणवत्ता (A-ग्रेड) तथा समय पर या e-NAM पर प्रीमियम भाव",
        )

        # Profitability Score (0 to 100)
        # Based on Expected Net Profit per acre relative to investment
        exp_profit = expected.net_profit_per_acre
        if exp_profit <= 0:
            prof_score = 20
        elif exp_profit < 20000:
            prof_score = 55
        elif exp_profit < 35000:
            prof_score = 75
        elif exp_profit < 60000:
            prof_score = 88
        else:
            prof_score = 96

        # Economic verdict in natural Hindi
        verdict = (
            f"{crop_data['name_hindi']} में प्रति एकड़ कुल अनुमानित लागत लगभग ₹{int(total_cost_per_acre):,} आएगी। "
            f"सामान्य स्थिति में अनुमानित शुद्ध मुनाफा ₹{int(expected.net_profit_per_acre):,}/एकड़ (कुल {farm_size_acres} एकड़ पर ₹{int(expected.total_net_profit_farm):,}) होने की संभावना है, "
            f"जिसका ROI लगभग {expected.return_on_investment_pct}% है। "
            f"जोखिम स्तर: {crop_data['risk_hindi']}।"
        )

        return CropEconomicsReport(
            crop_name=crop_data["name"],
            crop_name_hindi=crop_data["name_hindi"],
            farm_size_acres=farm_size_acres,
            cost_breakdown=cost_breakdown,
            conservative=conservative,
            expected=expected,
            optimistic=optimistic,
            risk_profile=crop_data["risk_profile"],
            risk_profile_hindi=crop_data["risk_hindi"],
            profitability_score=prof_score,
            economic_verdict_hindi=verdict,
        )


# Global singleton instance
_profit_service: Optional[ProfitabilityService] = None


def get_profitability_service() -> ProfitabilityService:
    global _profit_service
    if _profit_service is None:
        _profit_service = ProfitabilityService()
    return _profit_service
