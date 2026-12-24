"""Smart Cultivation Planner Engine for KisanSaathi-AI.

Generates comprehensive, stage-by-stage 6-phase agronomic plans grounded in
ICAR and State Agricultural University (SVPUAT Meerut / ICAR-IARI) protocols.
Calculates tailored basal and top-dressing fertilizer requirements customized
to the farmer's Soil Health Card deficit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional

from app.services.soil_intelligence_service import SoilHealthReport

logger = logging.getLogger("kisansaathi.services.cultivation_planner")


@dataclass
class CultivationStage:
    stage_number: int
    stage_id: str
    stage_name: str
    stage_name_hindi: str
    day_range: str
    critical_activities_hindi: List[str]
    fertilizer_recommendation_hindi: Optional[str]
    irrigation_guidance_hindi: Optional[str]
    pest_and_disease_vigilance_hindi: Optional[str]
    quality_tip_hindi: str


@dataclass
class FarmCultivationPlan:
    crop_name: str
    crop_name_hindi: str
    variety_selected: str
    farm_size_acres: float
    total_fertilizer_budget_bags: Dict[str, float]  # Urea bags, DAP bags, MOP bags
    seed_rate_recommendation: str
    stages: List[CultivationStage]
    quality_maximization_plan_hindi: List[str]
    harvest_and_mandi_strategy_hindi: str


class PlanNotAvailableError(ValueError):
    """There is no cultivation plan for this crop yet."""


class CultivationPlannerService:
    """Generates stage-by-stage agronomic roadmaps tailored to farm soil and crop choice."""

    def generate_plan(
        self,
        crop_id: str,
        farm_size_acres: float = 3.0,
        soil_report: Optional[SoilHealthReport] = None,
    ) -> FarmCultivationPlan:
        """Create complete 6-stage cultivation roadmap."""
        cid = (crop_id or "wheat").lower()

        # Another crop's steps and doses would be wrong advice, so say there is no plan.
        if "pea" in cid and "chickpea" not in cid:
            raise PlanNotAvailableError(crop_id)

        # Calculate fertilizer requirements customized to soil test
        # Standard ICAR state recommendation for Wheat in Western UP: 120:60:40 kg N:P2O5:K2O per ha
        # Per acre: ~50 kg N, 25 kg P2O5, 16 kg K2O
        # Handled via: 1 bag DAP (50kg = 9kg N + 23kg P) + 2.5 bags Urea (115kg = 53kg N) + 0.5 bag MOP (25kg = 15kg K)
        urea_per_acre = 2.5
        dap_per_acre = 1.0
        mop_per_acre = 0.5

        if soil_report:
            # Fine-tune based on soil test
            n_status = soil_report.parameters.get("nitrogen")
            if n_status and n_status.rating.value == "LOW":
                urea_per_acre = 3.0  # +20% N for low soil
            elif n_status and n_status.rating.value == "HIGH":
                urea_per_acre = 2.0  # -20% N for high soil

            p_status = soil_report.parameters.get("phosphorus")
            if p_status and p_status.rating.value == "LOW":
                dap_per_acre = 1.25
            elif p_status and p_status.rating.value == "HIGH":
                dap_per_acre = 0.75

            k_status = soil_report.parameters.get("potassium")
            if k_status and k_status.rating.value == "LOW":
                mop_per_acre = 0.75

        # The numbers above are for wheat. The other crops use the bags named in their own steps below.
        own_bags = {"mustard": (1.0, 1.0, 0.0), "chickpea": (0.0, 1.0, 0.0), "potato": (2.0, 1.5, 1.0)}
        for name, bags in own_bags.items():
            if name in cid:
                urea_per_acre, dap_per_acre, mop_per_acre = bags

        total_urea = round(urea_per_acre * farm_size_acres, 1)
        total_dap = round(dap_per_acre * farm_size_acres, 1)
        total_mop = round(mop_per_acre * farm_size_acres, 1)

        bags_summary = {
            "यूरिया (Urea 45kg Bags)": total_urea,
            "डीएपी (DAP 50kg Bags)": total_dap,
            "पोटाश (MOP 50kg Bags)": total_mop,
        }

        if "mustard" in cid:
            return self._build_mustard_plan(farm_size_acres, bags_summary)
        elif "chickpea" in cid:
            return self._build_chickpea_plan(farm_size_acres, bags_summary)
        elif "potato" in cid:
            return self._build_potato_plan(farm_size_acres, bags_summary)
        else:
            return self._build_wheat_plan(farm_size_acres, bags_summary)

    def _build_wheat_plan(self, acres: float, bags: Dict[str, float]) -> FarmCultivationPlan:
        stages = [
            CultivationStage(
                stage_number=1,
                stage_id="pre_sowing",
                stage_name="Pre-Sowing & Soil Preparation",
                stage_name_hindi="बुवाई पूर्व एवं खेत की तैयारी",
                day_range="दिन -15 से 0",
                critical_activities_hindi=[
                    "मिट्टी पलटने वाले हल से 1 गहरी जुताई तथा 2-3 बार कल्टीवेटर व पाटा चलाकर खेत को भुरभुरा बनाएं।",
                    "सड़ी गोबर खाद (FYM) 8-10 टन प्रति एकड़ खेत में समान रूप से बिखेरें।",
                    "प्रमाणित बीज (HD-2967 या DBW-187) का चयन करें। बीज दर: 40 किग्रा प्रति एकड़।",
                    "बीज उपचार: फफूंदनाशी (कार्बोक्सिन + थिरम @ 2-2.5 ग्राम/किग्रा बीज) अथवा ट्राइकोडर्मा विरिडी 5 ग्राम/किग्रा बीज से उपचारित करें।",
                ],
                fertilizer_recommendation_hindi="आधार खाद (Basal Dose): बुवाई के समय कूड में 1 बोरी DAP (50 किग्रा) + आधा बोरी MOP (25 किग्रा) + 10 किग्रा जिंक सल्फेट 21% प्रति एकड़ डालें।",
                irrigation_guidance_hindi="पलेवा (Pre-sowing irrigation): खेत में पर्याप्त नमी सुनिश्चित करने के लिए बुवाई से 7-10 दिन पहले पलेवा करें।",
                pest_and_disease_vigilance_hindi="दीमक नियंत्रण हेतु यदि खेत में पूर्व प्रकोप रहा हो तो क्लोरांट्रानिलिप्रोल 0.4% G (4 किग्रा/एकड़) जुताई के समय मिलाएं।",
                quality_tip_hindi="सुपर सीडर या जीरो-टिल ड्रिल से 20 सेमी कतार दूरी पर 4-5 सेमी गहराई पर ही बुवाई करें।",
            ),
            CultivationStage(
                stage_number=2,
                stage_id="germination_cri",
                stage_name="Germination & Crown Root Initiation (CRI)",
                stage_name_hindi="अंकुरण एवं ताज मूल अवस्था (CRI)",
                day_range="दिन 1 से 25",
                critical_activities_hindi=[
                    "बुवाई के 6-8 दिन बाद अंकुरण का निरीक्षण करें।",
                    "ताज मूल अवस्था (20-25 दिन) गेहूं के जीवन चक्र की सर्वाधिक संवेदनशील अवस्था है।",
                    "चौड़ी एवं संकरी पत्ती वाले खरपतवारों का समय पर सर्वेक्षण करें।",
                ],
                fertilizer_recommendation_hindi="पहली यूरिया टॉप-ड्रेसिंग: पहली सिंचाई के ठीक बाद पैर टिकने पर 1 बोरी यूरिया (45 किग्रा/एकड़) का छिड़काव करें।",
                irrigation_guidance_hindi="प्रथम सिंचाई (क्राउन रूट स्टेज): बुवाई के 21 से 25 दिन बाद हल्की सिंचाई अवश्य करें। जलभराव न होने दें।",
                pest_and_disease_vigilance_hindi="गुल्ली डंडा (Phalaris minor) दिखने पर 30-35 दिन पर क्लॉडिनॉफॉप प्रोपर्जिल 15% WP (160 ग्राम/एकड़) का 150 लीटर पानी में फ्लैट फैन नोजल से स्प्रे करें।",
                quality_tip_hindi="समय पर पहली सिंचाई से 20-25% अधिक कल्ले (tillers) निकलते हैं, जो अंतिम पैदावार की नींव हैं।",
            ),
            CultivationStage(
                stage_number=3,
                stage_id="tillering_jointing",
                stage_name="Tillering & Stem Elongation",
                stage_name_hindi="कल्ले निकलना एवं गांठ बनने की अवस्था",
                day_range="दिन 26 से 60",
                critical_activities_hindi=[
                    "खेत में कल्लों की संख्या का आकलन करें (प्रति पौधा 6-8 स्वस्थ कल्ले)।",
                    "फसल में पीलापन दिखे तो जिंक या गंधक की कमी की जांच करें।",
                ],
                fertilizer_recommendation_hindi="दूसरी यूरिया टॉप-ड्रेसिंग: बुवाई के 40-45 दिन बाद (गांठ बनने से पहले) 1 बोरी यूरिया (45 किग्रा/एकड़) डालें।",
                irrigation_guidance_hindi="द्वितीय सिंचाई: बुवाई के 40 से 45 दिन बाद (कल्ले निकलते समय) दूसरी सिंचाई करें।",
                pest_and_disease_vigilance_hindi="पीला रतुआ (Yellow Rust) की निगरानी करें। पत्तियों पर पीले पाउडर की धारियां दिखने पर प्रोपिकोनाजोल 25% EC @ 200 मिली प्रति 200 लीटर पानी में मिलाकर स्प्रे करें।",
                quality_tip_hindi="यदि बढ़वार कम हो तो 19:19:19 (NPK घुलनशील) @ 1 किग्रा प्रति एकड़ का पर्णीय छिड़काव करें।",
            ),
            CultivationStage(
                stage_number=4,
                stage_id="booting_flowering",
                stage_name="Booting & Flowering Stage",
                stage_name_hindi="गभोट एवं पुष्पन (फूल आने) की अवस्था",
                day_range="दिन 61 से 90",
                critical_activities_hindi=[
                    "बालियां निकलने की अवस्था में फसल को पानी की कमी बिल्कुल न होने दें।",
                    "तेज हवा में सिंचाई करने से बचें, अन्यथा फसल गिर (lodging) सकती है।",
                ],
                fertilizer_recommendation_hindi="उर्वरक: दाना भराव एवं चमक के लिए 00:52:34 @ 1 किग्रा प्रति एकड़ का 200 लीटर पानी में स्प्रे करें।",
                irrigation_guidance_hindi="तृतीय व चतुर्थ सिंचाई: गभोट अवस्था (65-70 दिन) और फूल आने के बाद (85-90 दिन) सिंचाई करें। शांत मौसम में शाम के समय पानी दें।",
                pest_and_disease_vigilance_hindi="करनाल बंट एवं चेपा/माहू का निरीक्षण करें। आवश्यकता पड़ने पर टेबुकोनाजोल 25.9% EC का स्प्रे करें।",
                quality_tip_hindi="फूल आते समय किसी भी रासायनिक कीटनाशक का तेज छिड़काव न करें ताकि परागण प्रभावित न हो।",
            ),
            CultivationStage(
                stage_number=5,
                stage_id="grain_filling_maturity",
                stage_name="Dough Stage & Physiological Maturity",
                stage_name_hindi="दुग्ध व दाना सख्त होने की अवस्था (पकाव)",
                day_range="दिन 91 से 120",
                critical_activities_hindi=[
                    "दाने में दूधिया अवस्था के बाद दाना कड़ा होने लगता है।",
                    "अंतिम सिंचाई: दाने में दूध भरते समय (100-105 दिन) हल्की सिंचाई करें ताकि दाना मोटा और चमकदार बने।",
                    "फसल का रंग सुनहरा-पीला होने पर कटाई की योजना बनाएं।",
                ],
                fertilizer_recommendation_hindi="इस अवस्था में किसी भी जमीनी रासायनिक उर्वरक का प्रयोग न करें।",
                irrigation_guidance_hindi="कटाई से 15 दिन पूर्व सिंचाई पूरी तरह बंद कर दें ताकि भूमि सूख जाए और कटाई में सुगमता रहे।",
                pest_and_disease_vigilance_hindi="चूहों के नियंत्रण हेतु जिंक फॉस्फाइड चारा रखें या बिलों में फ्यूमिगेशन करें।",
                quality_tip_hindi="पकाव के समय 13% पोटेशियम नाइट्रेट (13-0-45) @ 1 किग्रा/एकड़ का स्प्रे दानों का आकार और वजन (Test Weight) 8-10% बढ़ाता है।",
            ),
            CultivationStage(
                stage_number=6,
                stage_id="harvest_post_harvest",
                stage_name="Harvesting & Market Realization",
                stage_name_hindi="कटाई, गहाई एवं मंडी विपणन",
                day_range="दिन 121 से 135",
                critical_activities_hindi=[
                    "दाने में नमी 12-14% होने पर ही कंबाइन हार्वेस्टर या रीपर से कटाई करें।",
                    "तूड़ी/भूसा बनाने हेतु स्ट्रॉ रीपर का उपयोग करें। प्रति एकड़ 20-25 क्विंटल भूसा प्राप्त होता है।",
                    "भंडारण पूर्व दाने को धूप में 2-3 दिन अच्छी तरह सुखाएं।",
                    "e-NAM पोर्टल अथवा निकटतम सरकारी क्रय केंद्र (MSP ₹2,425/क्विंटल) पर स्लॉट बुक करें।",
                ],
                fertilizer_recommendation_hindi="भंडारण में कीटों से बचाव: बोरियों के बाहर मैलाथियान 50% EC का छिड़काव करें।",
                irrigation_guidance_hindi="लागू नहीं।",
                pest_and_disease_vigilance_hindi="भंडारण कीटों (घुन/खपरा भृंग) से बचाव हेतु साफ-सुथरी वायुरोधी कोठियों का प्रयोग करें।",
                quality_tip_hindi="अनाज की सफाई व ग्रेडिंग (Grade-A) करके मंडी ले जाने से खुले बाजार में ₹150-200 प्रति क्विंटल अधिक दाम मिलता है।",
            ),
        ]

        quality_plan = [
            "बोल्ड एवं चमकदार दाना: पोटाश (MOP) एवं बालियां निकलते समय 00:52:34 का स्प्रे दाने का 1000 दानों का वजन (Test Weight) 42 ग्राम से ऊपर रखता है।",
            "प्रोटीन प्रतिशत वृद्धि: फूल आने के बाद 0.5% यूरिया का पर्णीय छिड़काव गेहूं में ग्लूटेन और प्रोटीन की मात्रा 1.5% तक बढ़ाता है।",
            "टर्मिनल हीट से सुरक्षा: मार्च के पहले सप्ताह में 0.2% पोटेशियम क्लोराइड का स्प्रे तापमान वृद्धि के प्रतिकूल प्रभाव को कम करता है।",
        ]

        harvest_strategy = (
            "पश्चिमी उत्तर प्रदेश (मेरठ) में गेहूं की कटाई अप्रैल के प्रथम पखवाड़े में होती है। "
            "सरकारी क्रय केंद्र (FCI / UP PCF) पर समर्थन मूल्य ₹2,425/क्विंटल पर सीधे भुगतान हेतु किसान पंजीकरण पहले ही करा लें। "
            "भूसे को स्थानीय डेयरी किसानों या पशुपालकों को ₹600-800/क्विंटल पर बेचकर तत्काल नकदी आय प्राप्त करें।"
        )

        return FarmCultivationPlan(
            crop_name="Wheat",
            crop_name_hindi="गेहूं (उन्नत वैज्ञानिक कार्ययोजना)",
            variety_selected="HD-2967 / DBW-187",
            farm_size_acres=acres,
            total_fertilizer_budget_bags=bags,
            seed_rate_recommendation="40 किग्रा प्रति एकड़ (सुपर सीडर / ड्रिल द्वारा 20 सेमी कतार दूरी)",
            stages=stages,
            quality_maximization_plan_hindi=quality_plan,
            harvest_and_mandi_strategy_hindi=harvest_strategy,
        )

    def _build_mustard_plan(self, acres: float, bags: Dict[str, float]) -> FarmCultivationPlan:
        stages = [
            CultivationStage(
                stage_number=1,
                stage_id="pre_sowing",
                stage_name="Pre-Sowing & Land Prep",
                stage_name_hindi="खेत की तैयारी एवं बुवाई",
                day_range="दिन -10 से 0",
                critical_activities_hindi=[
                    "सरसों का बीज बहुत बारीक होता है, अतः खेत को समतल एवं बारीक भुरभुरा बनाएं।",
                    "बीज दर: 1.5 से 2 किग्रा प्रति एकड़। संकर किस्म (RH-749 या पूसा बोल्ड)।",
                    "बीज उपचार: एप्रन 35 SD (मेटालैक्सिल) @ 6 ग्राम/किग्रा बीज से सफेद रतुआ से सुरक्षा हेतु।",
                ],
                fertilizer_recommendation_hindi="आधार खाद: 1 बोरी DAP + 12 किग्रा सल्फर 90% (बेंटोनाइट) प्रति एकड़ बुवाई के समय अवश्य डालें।",
                irrigation_guidance_hindi="पलेवा करके पर्याप्त ओट (नमी) में ही बुवाई करें।",
                pest_and_disease_vigilance_hindi="दीमक व चीटियों से बचाव हेतु क्लोरपायरीफॉस का प्रयोग करें।",
                quality_tip_hindi="सल्फर डालने से सरसों में तेल की मात्रा (Oil Content) 38% से बढ़कर 41-42% तक हो जाती है।",
            ),
            CultivationStage(
                stage_number=2,
                stage_id="vegetative",
                stage_name="Vegetative & Thinning",
                stage_name_hindi="विरलीकरण (छंटाई) एवं प्रथम सिंचाई",
                day_range="दिन 1 से 35",
                critical_activities_hindi=[
                    "बुवाई के 15-20 दिन बाद पौधे से पौधे की दूरी 10-12 सेमी बनाए रखने हेतु विरलीकरण (Thinning) करें।",
                    "पहली सिंचाई बुवाई के 30-35 दिन बाद फूल आने से ठीक पहले करें।",
                ],
                fertilizer_recommendation_hindi="पहली सिंचाई के बाद 1 बोरी यूरिया (45 किग्रा/एकड़) टॉप ड्रेसिंग करें।",
                irrigation_guidance_hindi="हल्की सिंचाई करें, जलभराव न होने दें।",
                pest_and_disease_vigilance_hindi="सफेद रतुआ (White Rust) दिखने पर मैंकोजेब 75% WP @ 2.5 ग्राम/लीटर पानी में स्प्रे करें।",
                quality_tip_hindi="विरलीकरण समय पर करने से हर पौधे में अधिक शाखाएं और फलियां फूटती हैं।",
            ),
            CultivationStage(
                stage_number=3,
                stage_id="flowering_pod",
                stage_name="Flowering & Pod Formation",
                stage_name_hindi="पुष्पन एवं फली बनते समय (माहू सुरक्षा)",
                day_range="दिन 36 से 80",
                critical_activities_hindi=[
                    "दिसंबर-जनवरी में माहू (लाही) की सघन निगरानी करें (आर्थिक क्षति स्तर ETL: 20-25 कीट/शाखा)।",
                    "द्वितीय सिंचाई फली बनते समय (60-65 दिन) करें।",
                ],
                fertilizer_recommendation_hindi="पर्णीय छिड़काव: 00:52:34 @ 1 किग्रा प्रति एकड़ फली बनते समय स्प्रे करें।",
                irrigation_guidance_hindi="शांत मौसम में शाम के समय हल्की सिंचाई दें।",
                pest_and_disease_vigilance_hindi="माहू प्रकोप होने पर डाईमेथोएट 30% EC (1.5 मिली/लीटर) केवल दोपहर बाद 3:00 बजे स्प्रे करें ताकि मधुमक्खियां सुरक्षित रहें।",
                quality_tip_hindi="मधुमक्खियों का संरक्षण करें; पर-परागण से सरसों की पैदावार 20-25% बढ़ जाती है।",
            ),
            CultivationStage(
                stage_number=4,
                stage_id="maturity_harvest",
                stage_name="Harvesting & Oil Realization",
                stage_name_hindi="पकना, कटाई एवं विपणन",
                day_range="दिन 81 से 125",
                critical_activities_hindi=[
                    "जब 75% फलियां सुनहरी-पीली हो जाएं और दाने भूरे/काले पड़ जाएं, तब सुबह के समय कटाई करें।",
                    "दोपहर की धूप में कटाई से फलियां चटकने (shattering) से दाने बिखरने का नुकसान होता है।",
                    "खलिहान में सुखाकर थ्रेशिंग करें और नमी 8% से कम होने पर विक्रय करें।",
                ],
                fertilizer_recommendation_hindi="लागू नहीं।",
                irrigation_guidance_hindi="लागू नहीं।",
                pest_and_disease_vigilance_hindi="सुरक्षित भंडारण हेतु सूखी नीम की पत्तियां मिलाएं।",
                quality_tip_hindi="कच्ची सरसों न काटें, पूर्ण पकी सरसों में तेल प्रतिशत सर्वाधिक होता है जिससे मिलर से अधिकतम भाव मिलता है।",
            ),
        ]

        return FarmCultivationPlan(
            crop_name="Mustard",
            crop_name_hindi="सरसों (उच्च तेल व कम लागत कार्ययोजना)",
            variety_selected="Pusa Bold / RH-749",
            farm_size_acres=acres,
            total_fertilizer_budget_bags=bags,
            seed_rate_recommendation="1.5 - 2.0 किग्रा प्रति एकड़ (कतार से कतार 45 सेमी, पौधे से पौधा 10 सेमी)",
            stages=stages,
            quality_maximization_plan_hindi=[
                "सल्फर अनुप्रयोग से तेल की मात्रा 42% सुनिश्चित होती है।",
                "सुबह के समय कटाई से दानों का झड़ना रुकता है।",
            ],
            harvest_and_mandi_strategy_hindi=(
                "सरसों की कटाई फरवरी अंत से मार्च प्रथम सप्ताह में पूरी होती है। "
                "MSP ₹5,650/क्विंटल अथवा स्थानीय तेल मिलों में सीधे सौदे पर 42% तेल कंडीशन पर प्रीमियम प्राप्त करें।"
            ),
        )

    def _build_chickpea_plan(self, acres: float, bags: Dict[str, float]) -> FarmCultivationPlan:
        # Generic chickpea stages
        stages = [
            CultivationStage(
                stage_number=1,
                stage_id="pre_sowing",
                stage_name="Pre-Sowing & Rhizobium Inoculation",
                stage_name_hindi="खेत की तैयारी एवं राइजोबियम बीजोपचार",
                day_range="दिन -10 से 0",
                critical_activities_hindi=[
                    "खेत में जल निकासी उत्तम होनी चाहिए; ढीली भुरभुरी मिट्टी तैयार करें।",
                    "बीज दर: 30-35 किग्रा प्रति एकड़ (पूसा 362 किस्म)।",
                    "बीजोपचार: ट्राइकोडर्मा 5 ग्राम/किग्रा + राइजोबियम कल्चर एवं PSB कल्चर से उपचारित करके छांव में सुखाएं।",
                ],
                fertilizer_recommendation_hindi="उर्वरक: 1 बोरी DAP प्रति एकड़ बुवाई के समय। चना दलहन है, अतः यूरिया की आवश्यकता नहीं होती।",
                irrigation_guidance_hindi="पर्याप्त नमी में बुवाई करें।",
                pest_and_disease_vigilance_hindi="उकठा (Wilt) रोग से बचाव हेतु गहरी ग्रीष्मकालीन जुताई और बीजोपचार अनिवार्य है।",
                quality_tip_hindi="राइजोबियम कल्चर से जड़ ग्रंथियां बनती हैं जो मिट्टी को स्वतः 30-40 किग्रा नाइट्रोजन प्रदान करती हैं।",
            ),
            CultivationStage(
                stage_number=2,
                stage_id="branching_flowering",
                stage_name="Branching & Nipping",
                stage_name_hindi="शाखाएं निकलना व खूटाई (Nipping)",
                day_range="दिन 1 से 60",
                critical_activities_hindi=[
                    "बुवाई के 35-40 दिन बाद मुख्य शाखा की ऊपरी चोटी तोड़ें (खूटाई/Nipping), इससे अनेक नई शाखाएं फूटती हैं।",
                    "प्रथम हल्की सिंचाई केवल आवश्यकता होने पर ही 45-50 दिन पर करें।",
                ],
                fertilizer_recommendation_hindi="फूल आने से पहले 2% डीएपी का घोल बनाकर पर्णीय छिड़काव करें।",
                irrigation_guidance_hindi="फूल आते समय सिंचाई बिल्कुल न करें, अन्यथा फूल झड़ जाते हैं।",
                pest_and_disease_vigilance_hindi="हेलिकोवर्पा फली छेदक निगरानी हेतु 5 फेरोमोन ट्रैप प्रति एकड़ लगाएं।",
                quality_tip_hindi="खूटाई करने से पौधों में फलियों की संख्या 30% तक बढ़ जाती है।",
            ),
            CultivationStage(
                stage_number=3,
                stage_id="pod_filling_harvest",
                stage_name="Pod Formation & Harvest",
                stage_name_hindi="फली विकास एवं कटाई",
                day_range="दिन 61 से 120",
                critical_activities_hindi=[
                    "फली में दाना बनते समय (70-75 दिन) दूसरी हल्की सिंचाई करें।",
                    "फली छेदक सुंडी दिखने पर HaNPV 250 LE अथवा इमामेक्टिन बेंजोएट 5% SG (0.4 ग्राम/लीटर) का स्प्रे करें।",
                    "पत्तियां पीली पड़ने और फलियां सूखने पर कटाई करें।",
                ],
                fertilizer_recommendation_hindi="लागू नहीं।",
                irrigation_guidance_hindi="लागू नहीं।",
                pest_and_disease_vigilance_hindi="कीटनाशक सुरक्षा नियमों का पालन करें।",
                quality_tip_hindi="साफ-सुथरे सुखाए दानों की बिक्री NAFED क्रय केंद्र (MSP ₹5,440/क्विंटल) पर करें।",
            ),
        ]
        return FarmCultivationPlan(
            crop_name="Chickpea",
            crop_name_hindi="चना (भूमि सुधारक दलहन कार्ययोजना)",
            variety_selected="Pusa 362 / JG-14",
            farm_size_acres=acres,
            total_fertilizer_budget_bags=bags,
            seed_rate_recommendation="30-35 किग्रा प्रति एकड़ (कतार दूरी 30 सेमी, गहराई 6-8 सेमी)",
            stages=stages,
            quality_maximization_plan_hindi=["राइजोबियम उपचार से दाने का आकार सुधरता है।"],
            harvest_and_mandi_strategy_hindi="NAFED / MSP ₹5,440/क्विंटल पर खरीद।",
        )

    def _build_potato_plan(self, acres: float, bags: Dict[str, float]) -> FarmCultivationPlan:
        stages = [
            CultivationStage(
                stage_number=1,
                stage_id="planting",
                stage_name="Tuber Treatment & Planting",
                stage_name_hindi="बीज कंद उपचार एवं मेड़ों पर बुवाई",
                day_range="दिन -10 से 0",
                critical_activities_hindi=[
                    "बीज कंद दर: 12-14 क्विंटल प्रति एकड़ (मध्यम आकार 40-50 ग्राम के कंद)।",
                    "कंद उपचार: मैंकोजेब 75% WP (2.5 ग्राम/लीटर) के घोल में 10 मिनट डुबोकर छांव में सुखाएं।",
                    "मेड़ों (Ridges) पर 60 सेमी कतार और 20 सेमी पौधे की दूरी पर रोपाई करें।",
                ],
                fertilizer_recommendation_hindi="उर्वरक: बुवाई पर 1.5 बोरी DAP + 1 बोरी MOP + 1 बोरी यूरिया + 10 किग्रा जिंक सल्फेट डालें।",
                irrigation_guidance_hindi="रोपाई के तुरंत बाद मेड़ों की 2/3 ऊंचाई तक हल्की सिंचाई करें।",
                pest_and_disease_vigilance_hindi="कटुआ कीट (Cutworm) से बचाव हेतु क्लोरपायरीफॉस मिट्टी में मिलाएं।",
                quality_tip_hindi="रोगमुक्त प्रमाणित बीज कंद का प्रयोग ही उच्च पैदावार का मुख्य रहस्य है।",
            ),
            CultivationStage(
                stage_number=2,
                stage_id="earthing_up",
                stage_name="Earthing Up & Vegetative Growth",
                stage_name_hindi="मिट्टी चढ़ाना (Earthing Up) एवं प्रथम छिड़काव",
                day_range="दिन 1 से 45",
                critical_activities_hindi=[
                    "रोपाई के 30-35 दिन बाद पौधों पर अच्छी तरह मिट्टी चढ़ाएं ताकि आलू धूप से हरे न हों।",
                    "नियमित 8-10 दिन के अंतराल पर हल्की सिंचाई करते रहें।",
                ],
                fertilizer_recommendation_hindi="मिट्टी चढ़ाते समय 1 बोरी यूरिया (45 किग्रा/एकड़) डालें।",
                irrigation_guidance_hindi="मेड़ें पूरी न डूबने दें; पानी केवल नाली में चले।",
                pest_and_disease_vigilance_hindi="अगेती झुलसा (Early Blight) से बचाव हेतु मैंकोजेब 75% WP (2 ग्राम/लीटर) का स्प्रे करें।",
                quality_tip_hindi="मिट्टी चढ़ाने से कंद का फैलाव दुगना होता है और आलू की गुणवत्ता ग्रेड-A बनती है।",
            ),
            CultivationStage(
                stage_number=3,
                stage_id="tuber_bulking_harvest",
                stage_name="Tuber Bulking & Dehaulming",
                stage_name_hindi="कंद फुलाव, बेल काटना (Dehaulming) व खुदाई",
                day_range="दिन 46 से 95",
                critical_activities_hindi=[
                    "कंद फुलाव के समय 00:00:50 (पोटेशियम सल्फेट) @ 1 किग्रा/एकड़ का स्प्रे करें।",
                    "खुदाई से 10-12 दिन पहले पौधों की हरी बेलें जमीन की सतह से काट दें (Dehaulming) ताकि आलू का छिलका कड़ा हो जाए।",
                    "आलू डिगर मशीन द्वारा सावधानीपूर्वक खुदाई करें ताकि कंद कटे नहीं।",
                ],
                fertilizer_recommendation_hindi="लागू नहीं।",
                irrigation_guidance_hindi="खुदाई से 10 दिन पहले सिंचाई रोक दें।",
                pest_and_disease_vigilance_hindi="पिछेती झुलसा (Late Blight) की स्थिति में साइमोक्सानिल + मैंकोजेब का छिड़काव करें।",
                quality_tip_hindi="बेल काटने के बाद 10 दिन खेत में छोड़ने से आलू का छिलका सख्त होता है, जिससे कोल्ड स्टोरेज में सड़न शून्य हो जाती है।",
            ),
        ]
        return FarmCultivationPlan(
            crop_name="Potato",
            crop_name_hindi="आलू (उच्च नकदी एवं चिप्स ग्रेड कार्ययोजना)",
            variety_selected="Kufri Pukhraj / Kufri Chipsona",
            farm_size_acres=acres,
            total_fertilizer_budget_bags=bags,
            seed_rate_recommendation="12 - 14 क्विंटल प्रति एकड़ प्रमाणित बीज कंद",
            stages=stages,
            quality_maximization_plan_hindi=["बेल काटने से छिलका सख्त होता है और स्टोरेज लाइफ बढ़ती है।"],
            harvest_and_mandi_strategy_hindi="मेरठ/आगरा कोल्ड स्टोरेज अथवा चिप्स कंपनियों से सीधे कॉन्ट्रैक्ट पर बिक्री।",
        )


# Global singleton instance
_planner_service: Optional[CultivationPlannerService] = None


def get_cultivation_planner_service() -> CultivationPlannerService:
    global _planner_service
    if _planner_service is None:
        _planner_service = CultivationPlannerService()
    return _planner_service
