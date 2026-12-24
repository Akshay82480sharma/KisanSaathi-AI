"""Soil Intelligence Engine for KisanSaathi-AI.

Implements official Government of India Soil Health Card (SHC) norms and ICAR
standards for soil nutrient classification, Soil Health Index (0-100) scoring,
and deterministic corrective soil amendment recommendations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("kisansaathi.services.soil_intelligence")


class NutrientRating(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    DEFICIENT = "DEFICIENT"
    SUFFICIENT = "SUFFICIENT"


class SoilReaction(str, Enum):
    STRONGLY_ACIDIC = "STRONGLY_ACIDIC"  # < 5.5
    MODERATELY_ACIDIC = "MODERATELY_ACIDIC"  # 5.5 - 6.5
    NEUTRAL = "NEUTRAL"  # 6.5 - 7.5
    MODERATELY_ALKALINE = "MODERATELY_ALKALINE"  # 7.5 - 8.5
    STRONGLY_ALKALINE_SODIC = "STRONGLY_ALKALINE_SODIC"  # > 8.5


@dataclass
class NutrientAnalysis:
    parameter: str
    value: float
    unit: str
    rating: NutrientRating
    rating_hindi: str
    ideal_range: str
    importance: str
    action_required: Optional[str] = None


@dataclass
class SoilHealthReport:
    soil_reaction: SoilReaction
    soil_reaction_label_hindi: str
    salinity_status: str
    salinity_status_hindi: str
    soil_health_score: int  # 0 to 100
    parameters: Dict[str, NutrientAnalysis]
    amendments: List[Dict[str, str]]
    npk_ratio_actual: str
    npk_ratio_ideal: str
    summary_hindi: str
    ph: Optional[float] = None  # Crop ranking needs the tested value, not only its class


class SoilIntelligenceService:
    """Evaluates Soil Health Card parameters against Indian agricultural standards."""

    # Official ICAR / MoA&FW Soil Health Card Critical Limits
    LIMITS = {
        "organic_carbon_pct": {"low": 0.50, "high": 0.75},  # %
        "nitrogen_kg_ha": {"low": 280.0, "high": 560.0},  # kg/ha
        "phosphorus_kg_ha": {"low": 10.0, "high": 25.0},  # kg/ha (as P2O5)
        "potassium_kg_ha": {"low": 108.0, "high": 280.0},  # kg/ha (as K2O)
        "zinc_ppm": {"critical": 0.60},  # DTPA extractable ppm
        "iron_ppm": {"critical": 4.50},  # DTPA extractable ppm
        "sulphur_ppm": {"critical": 10.00},  # 0.15% CaCl2 extractable ppm
        "ec_ds_m": {"normal_max": 1.0, "critical_max": 2.0},  # dS/m
    }

    def classify_ph(self, ph: float) -> Tuple[SoilReaction, str]:
        """Classify soil reaction according to Soil Health Card guidelines."""
        if ph < 5.5:
            return SoilReaction.STRONGLY_ACIDIC, "अत्यधिक अम्लीय (Strongly Acidic)"
        elif ph < 6.5:
            return SoilReaction.MODERATELY_ACIDIC, "मध्यम अम्लीय (Moderately Acidic)"
        elif ph <= 7.5:
            return SoilReaction.NEUTRAL, "उदासीन / उत्तम (Neutral - Best for crops)"
        elif ph <= 8.5:
            return SoilReaction.MODERATELY_ALKALINE, "मध्यम क्षारीय (Moderately Alkaline)"
        else:
            return SoilReaction.STRONGLY_ALKALINE_SODIC, "अत्यधिक क्षारीय / ऊसर (Strongly Alkaline/Sodic)"

    def classify_ec(self, ec: float) -> Tuple[str, str]:
        """Classify soil salinity (Electrical Conductivity)."""
        if ec < 1.0:
            return "NORMAL", "सामान्य (फसलों के लिए सुरक्षित, लवणता रहित)"
        elif ec <= 2.0:
            return "CRITICAL_GERMINATION", "संवेदनशील (अंकुरण पर मध्यम प्रभाव संभव)"
        elif ec <= 3.0:
            return "MODERATELY_SALINE", "मध्यम लवणीय (लवण-सहिष्णु फसलें ही उगाएं)"
        else:
            return "HIGHLY_SALINE", "अत्यधिक लवणीय (सुधार एवं लीचिंग आवश्यक)"

    def analyze_soil(
        self,
        ph: float,
        ec: float,
        organic_carbon: float,
        nitrogen_kg_ha: float,
        phosphorus_kg_ha: float,
        potassium_kg_ha: float,
        zinc_ppm: Optional[float] = None,
        iron_ppm: Optional[float] = None,
        sulphur_ppm: Optional[float] = None,
    ) -> SoilHealthReport:
        """Perform comprehensive deterministic Soil Health Card assessment."""
        reaction, reaction_hindi = self.classify_ph(ph)
        salinity_status, salinity_hindi = self.classify_ec(ec)

        parameters: Dict[str, NutrientAnalysis] = {}
        amendments: List[Dict[str, str]] = []
        score_points = 0
        total_possible = 100

        # 1. pH Evaluation (Weight: 20 points)
        if reaction == SoilReaction.NEUTRAL:
            score_points += 20
        elif reaction in (SoilReaction.MODERATELY_ACIDIC, SoilReaction.MODERATELY_ALKALINE):
            score_points += 14
        else:
            score_points += 6
            if ph > 8.5:
                amendments.append({
                    "title": "क्षारीय मिट्टी सुधार (Alkaline / Sodic Soil Correction)",
                    "title_hindi": "जिप्सम उपचार (ऊसर सुधार)",
                    "material": "कृषि जिप्सम (Agricultural Gypsum)",
                    "dosage": "800 - 1200 किग्रा प्रति एकड़ (खेत में बखेरकर पानी भरें)",
                    "reason_hindi": f"मिट्टी का pH {ph} बहुत अधिक है। जिप्सम मिट्टी में सोडियम को हटाकर जल निकासी व जड़ों का फैलाव सुधारता है।",
                })
            elif ph < 6.2:
                amendments.append({
                    "title": "अम्लीय मिट्टी सुधार (Acidic Soil Correction)",
                    "title_hindi": "कृषि चूना उपचार (Liming)",
                    "material": "कृषि चूना (Agricultural Lime / CaCO3)",
                    "dosage": "600 - 800 किग्रा प्रति एकड़",
                    "reason_hindi": f"मिट्टी का pH {ph} अम्लीय है। चूना डालने से पोषक तत्वों (विशेषकर फास्फोरस) की उपलब्धता बढ़ जाती है।",
                })

        # 2. Organic Carbon Evaluation (Weight: 20 points)
        oc_lim = self.LIMITS["organic_carbon_pct"]
        if organic_carbon < oc_lim["low"]:
            oc_rating = NutrientRating.LOW
            oc_rating_hi = "कम (Low)"
            score_points += 7
            amendments.append({
                "title": "जैविक कार्बन वृद्धि (Organic Carbon Enhancement)",
                "title_hindi": "गोबर खाद एवं हरी खाद",
                "material": "सड़ी गोबर खाद (FYM) / वर्मीकम्पोस्ट या ढैंचा हरी खाद",
                "dosage": "8 से 10 टन प्रति एकड़ सड़ी गोबर खाद अथवा ढैंचा पलटें",
                "reason_hindi": f"जैविक कार्बन मात्र {organic_carbon}% है (न्यूनतम 0.75% होना चाहिए)। गोबर खाद से मिट्टी की जल-धारण क्षमता और सूक्ष्मजीव बढ़ते हैं।",
            })
        elif organic_carbon <= oc_lim["high"]:
            oc_rating = NutrientRating.MEDIUM
            oc_rating_hi = "मध्यम (Medium)"
            score_points += 15
        else:
            oc_rating = NutrientRating.HIGH
            oc_rating_hi = "उत्कृष्ट (High)"
            score_points += 20

        parameters["organic_carbon"] = NutrientAnalysis(
            parameter="Organic Carbon (OC)",
            value=organic_carbon,
            unit="%",
            rating=oc_rating,
            rating_hindi=oc_rating_hi,
            ideal_range="> 0.75%",
            importance="मिट्टी की उर्वरता, जल-धारण क्षमता एवं सूक्ष्मजीव गतिविधि का मुख्य आधार",
            action_required="गोबर खाद / वर्मीकम्पोस्ट का नियमित प्रयोग करें" if oc_rating == NutrientRating.LOW else None,
        )

        # 3. Available Nitrogen (Weight: 20 points)
        n_lim = self.LIMITS["nitrogen_kg_ha"]
        if nitrogen_kg_ha < n_lim["low"]:
            n_rating = NutrientRating.LOW
            n_rating_hi = "कम (Low)"
            score_points += 8
        elif nitrogen_kg_ha <= n_lim["high"]:
            n_rating = NutrientRating.MEDIUM
            n_rating_hi = "मध्यम (Medium)"
            score_points += 16
        else:
            n_rating = NutrientRating.HIGH
            n_rating_hi = "पर्याप्त (High)"
            score_points += 20

        parameters["nitrogen"] = NutrientAnalysis(
            parameter="Available Nitrogen (N)",
            value=nitrogen_kg_ha,
            unit="kg/ha",
            rating=n_rating,
            rating_hindi=n_rating_hi,
            ideal_range="280 - 560 kg/ha",
            importance="पौधों की वानस्पतिक बढ़वार, पत्तियों का हरा रंग और प्रोटीन निर्माण",
            action_required="यूरिया को 2-3 किस्तों में बांटकर दें (Top dressing)" if n_rating == NutrientRating.LOW else None,
        )

        # 4. Available Phosphorus (Weight: 15 points)
        p_lim = self.LIMITS["phosphorus_kg_ha"]
        if phosphorus_kg_ha < p_lim["low"]:
            p_rating = NutrientRating.LOW
            p_rating_hi = "कम (Low)"
            score_points += 5
        elif phosphorus_kg_ha <= p_lim["high"]:
            p_rating = NutrientRating.MEDIUM
            p_rating_hi = "मध्यम (Medium)"
            score_points += 11
        else:
            p_rating = NutrientRating.HIGH
            p_rating_hi = "पर्याप्त (High)"
            score_points += 15

        parameters["phosphorus"] = NutrientAnalysis(
            parameter="Available Phosphorus (P2O5)",
            value=phosphorus_kg_ha,
            unit="kg/ha",
            rating=p_rating,
            rating_hindi=p_rating_hi,
            ideal_range="10 - 25 kg/ha",
            importance="जड़ों का गहरा विकास, कल्लों का फुटाव और बीज/दाने का गठन",
            action_required="बुवाई के समय DAP या SSP का उपयोग करें" if p_rating == NutrientRating.LOW else None,
        )

        # 5. Available Potassium (Weight: 15 points)
        k_lim = self.LIMITS["potassium_kg_ha"]
        if potassium_kg_ha < k_lim["low"]:
            k_rating = NutrientRating.LOW
            k_rating_hi = "कम (Low)"
            score_points += 5
        elif potassium_kg_ha <= k_lim["high"]:
            k_rating = NutrientRating.MEDIUM
            k_rating_hi = "मध्यम (Medium)"
            score_points += 11
        else:
            k_rating = NutrientRating.HIGH
            k_rating_hi = "पर्याप्त (High)"
            score_points += 15

        parameters["potassium"] = NutrientAnalysis(
            parameter="Available Potassium (K2O)",
            value=potassium_kg_ha,
            unit="kg/ha",
            rating=k_rating,
            rating_hindi=k_rating_hi,
            ideal_range="108 - 280 kg/ha",
            importance="रोग-प्रतिरोधक क्षमता, फसल का गिरना रोकना एवं दाने में चमक व वजन",
            action_required="MOP (म्यूरिएट ऑफ पोटाश) 25-30 किग्रा/एकड़ डालें" if k_rating == NutrientRating.LOW else None,
        )

        # 6. Micronutrients (Weight: 10 points)
        micro_score = 0
        micro_total = 0

        # Zinc
        if zinc_ppm is not None:
            micro_total += 4
            if zinc_ppm >= self.LIMITS["zinc_ppm"]["critical"]:
                zn_rating = NutrientRating.SUFFICIENT
                zn_rating_hi = "पर्याप्त (Sufficient)"
                micro_score += 4
            else:
                zn_rating = NutrientRating.DEFICIENT
                zn_rating_hi = "न्यून / कमी (Deficient)"
                micro_score += 1
                amendments.append({
                    "title": "जिंक पोषक तत्व उपचार (Zinc Deficiency Correction)",
                    "title_hindi": "जिंक सल्फेट का प्रयोग",
                    "material": "जिंक सल्फेट 21% (Zinc Sulphate 21%)",
                    "dosage": "10 किग्रा प्रति एकड़ (बुवाई पूर्व मिट्टी में) अथवा 0.5% का पर्णीय छिड़काव",
                    "reason_hindi": f"जिंक मात्र {zinc_ppm} ppm है (न्यूनतम 0.60 ppm होना चाहिए)। धान में खैरा रोग और मक्के में सफेद कली रोग की रोकथाम हेतु अति-आवश्यक।",
                })
            parameters["zinc"] = NutrientAnalysis(
                parameter="Zinc (Zn)",
                value=zinc_ppm,
                unit="ppm",
                rating=zn_rating,
                rating_hindi=zn_rating_hi,
                ideal_range=">= 0.60 ppm",
                importance="एंजाइम सक्रियण, खैरा रोग से बचाव एवं क्लोरोफिल निर्माण",
            )

        # Sulphur
        if sulphur_ppm is not None:
            micro_total += 3
            if sulphur_ppm >= self.LIMITS["sulphur_ppm"]["critical"]:
                s_rating = NutrientRating.SUFFICIENT
                s_rating_hi = "पर्याप्त (Sufficient)"
                micro_score += 3
            else:
                s_rating = NutrientRating.DEFICIENT
                s_rating_hi = "न्यून / कमी (Deficient)"
                micro_score += 1
                amendments.append({
                    "title": "सल्फर/गंधक उपचार (Sulphur Deficiency Correction)",
                    "title_hindi": "सल्फर बेंटोनाइट / जिप्सम",
                    "material": "सल्फर 90% (बेंटोनाइट दानेदार)",
                    "dosage": "10-12 किग्रा प्रति एकड़ (तिलहनी व दलहनी फसलों के लिए)",
                    "reason_hindi": f"सल्फर {sulphur_ppm} ppm है (न्यूनतम 10 ppm चाहिए)। सरसों में तेल प्रतिशत बढ़ाने और दलहन में प्रोटीन के लिए आवश्यक।",
                })
            parameters["sulphur"] = NutrientAnalysis(
                parameter="Sulphur (S)",
                value=sulphur_ppm,
                unit="ppm",
                rating=s_rating,
                rating_hindi=s_rating_hi,
                ideal_range=">= 10.0 ppm",
                importance="सरसों में तेल की मात्रा (Oil Content) और दलहन में प्रोटीन बढ़ाना",
            )

        # Iron
        if iron_ppm is not None:
            micro_total += 3
            if iron_ppm >= self.LIMITS["iron_ppm"]["critical"]:
                fe_rating = NutrientRating.SUFFICIENT
                fe_rating_hi = "पर्याप्त (Sufficient)"
                micro_score += 3
            else:
                fe_rating = NutrientRating.DEFICIENT
                fe_rating_hi = "न्यून / कमी (Deficient)"
                micro_score += 1
            parameters["iron"] = NutrientAnalysis(
                parameter="Iron (Fe)",
                value=iron_ppm,
                unit="ppm",
                rating=fe_rating,
                rating_hindi=fe_rating_hi,
                ideal_range=">= 4.50 ppm",
                importance="क्लोरोफिल निर्माण और नई पत्तियों का हरापन बनाए रखना",
            )

        if micro_total > 0:
            score_points += int((micro_score / micro_total) * 10)
        else:
            score_points += 8  # Default moderate assumption if no micronutrient data

        final_score = max(10, min(100, score_points))

        # NPK Ratio
        n_val = max(1.0, nitrogen_kg_ha)
        p_val = max(1.0, phosphorus_kg_ha)
        k_val = max(1.0, potassium_kg_ha)
        ratio_n = round(n_val / p_val, 1)
        ratio_p = 1.0
        ratio_k = round(k_val / p_val, 1)
        npk_actual = f"{ratio_n} : {ratio_p} : {ratio_k}"
        npk_ideal = "4.0 : 2.0 : 1.0 (अथवा अनाज फसलों हेतु संतुलित)"

        # Summary text in natural Hindi
        summary = (
            f"आपकी मिट्टी का स्वास्थ्य स्कोर {final_score}/100 है। मिट्टी की प्रकृति {reaction_hindi} तथा लवणता {salinity_hindi} है। "
            f"जैविक कार्बन {oc_rating_hi} स्तर पर है। "
        )
        if amendments:
            summary += f"सर्वोत्तम पैदावार के लिए {len(amendments)} सुधारात्मक उपाय (जैसे {amendments[0]['title_hindi']}) अनुशंसित हैं।"
        else:
            summary += "मिट्टी की सामान्य स्थिति अच्छी है। फसल अनुसार संतुलित उर्वरक प्रबंधन करें।"

        return SoilHealthReport(
            soil_reaction=reaction,
            soil_reaction_label_hindi=reaction_hindi,
            salinity_status=salinity_status,
            salinity_status_hindi=salinity_hindi,
            soil_health_score=final_score,
            parameters=parameters,
            amendments=amendments,
            npk_ratio_actual=npk_actual,
            npk_ratio_ideal=npk_ideal,
            summary_hindi=summary,
            ph=ph,
        )


# Global singleton instance
_soil_service: Optional[SoilIntelligenceService] = None


def get_soil_intelligence_service() -> SoilIntelligenceService:
    global _soil_service
    if _soil_service is None:
        _soil_service = SoilIntelligenceService()
    return _soil_service
