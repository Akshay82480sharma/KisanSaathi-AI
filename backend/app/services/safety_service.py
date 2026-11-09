"""Safety Service for KisanSaathi-AI.

Provides deterministic CIBRC banned agrochemical interception, acute pesticide poisoning triage,
MoHFW 3-step immediate first aid escalation, and bidirectional LLM/RAG output sanitization.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger("kisansaathi.services.safety")


class SafetyVerdictType(str, Enum):
    """Categorical classification of safety evaluation."""
    SAFE = "SAFE"
    BANNED_CHEMICAL = "BANNED_CHEMICAL"
    CRITICAL_MEDICAL_EMERGENCY = "CRITICAL_MEDICAL_EMERGENCY"
    QUARANTINE_PEST_ALERT = "QUARANTINE_PEST_ALERT"
    VAGUE_QUERY = "VAGUE_QUERY"
    HALLUCINATION_SANITIZED = "HALLUCINATION_SANITIZED"


@dataclass
class ApprovedAlternative:
    """ICAR/CIBRC approved alternative advisory for banned chemical."""
    target_pest: str
    organic_control: str
    chemical_control: str
    dosage: str
    authority: str
    title: str
    year: int = 2024


@dataclass
class BannedChemicalDefinition:
    """Metadata definition for a banned or restricted chemical."""
    canonical_name: str
    hindi_name: str
    keywords: List[str]
    restriction_scope: str  # "ALL_CROPS" or "VEGETABLES_ONLY"
    hazard_class: str
    cibrc_status: str
    alternatives: List[ApprovedAlternative]
    warning_template: Optional[str] = None


@dataclass
class SafetyVerdict:
    """Consolidated safety verdict returned by SafetyService."""
    is_safe: bool
    verdict_type: SafetyVerdictType
    safety_alert: Optional[str] = None
    blocked_chemicals: List[str] = field(default_factory=list)
    warning_text: Optional[str] = None
    sanitized_response: Optional[str] = None
    escalated: bool = False
    escalation_reason: Optional[str] = None
    emergency_contacts: List[Dict[str, str]] = field(default_factory=list)
    first_aid_steps: List[str] = field(default_factory=list)
    approved_alternatives: List[Dict[str, Any]] = field(default_factory=list)
    cited_sources: List[Dict[str, Any]] = field(default_factory=list)
    latency_ms: float = 0.0


# MoHFW Standard Emergency Contacts
EMERGENCY_CONTACTS_PAYLOAD = [
    {
        "name": "राष्ट्रीय एम्बुलेंस सेवा (National Ambulance)",
        "number": "108",
        "tel_uri": "tel:108",
        "description": "24x7 निःशुल्क आपातकालीन चिकित्सा सहायता",
    },
    {
        "name": "किसान कॉल सेंटर (Kisan Call Centre)",
        "number": "1800-180-1551",
        "tel_uri": "tel:18001801551",
        "description": "टोल-फ्री कृषि एवं विष परामर्श सेवा",
    },
    {
        "name": "राष्ट्रीय विष सूचना केंद्र (AIIMS NPIC)",
        "number": "1800-116-117",
        "tel_uri": "tel:1800116117",
        "description": "24x7 विशेषज्ञ क्लीनिकल टॉक्सिकोलॉजी परामर्श",
    },
]

MOHFW_FIRST_AID_STEPS = [
    "चरण 1 (ताजी हवा एवं करवट लिटाना): मरीज को तुरंत छिड़काव स्थल या कमरे से बाहर खुली ताजी हवा व छांव में लाएं। सांस रुकने या उल्टी में करवट लिटाएं।",
    "चरण 2 (त्वचा/आंख धुलाई एवं कपड़े उतारना): कीटनाशक से भीगे कपड़े तुरंत उतारें (कपड़े बदलें)। त्वचा, हाथ, चेहरा धोएं व आंखों को साबुन और बहते साफ पानी से कम से कम 15 मिनट धोएं।",
    "चरण 3 (उल्टी न कराएं एवं लेबल साथ रखें): बिना डॉक्टर की सलाह के जबरन उल्टी न कराएं। कीटनाशक का मूल डिब्बा या लेबल डॉक्टर को दिखाने हेतु साथ लेकर तुरंत 108 पर कॉल करें।",
]


class SafetyService:
    """Enterprise safety validator and emergency medical triage engine."""

    def __init__(self) -> None:
        self._init_catalog()
        self._init_regexes()
        logger.info(
            "SafetyService initialized with %d banned active ingredients and emergency regexes.",
            len(self.catalog),
        )

    def _init_catalog(self) -> None:
        """Initialize comprehensive CIBRC banned chemicals catalog and ICAR alternatives."""
        self.catalog: Dict[str, BannedChemicalDefinition] = {
            "endosulfan": BannedChemicalDefinition(
                canonical_name="Endosulfan",
                hindi_name="एंडोसल्फान (Endosulfan)",
                keywords=[
                    "endosulfan", "endosulfann", "endosulfon", "endosulphan", "endosulphon", "indosulphan",
                    "एंडोसल्फान", "इंडोसल्फान", "इण्डोसल्फान", "एंडोसल्फ़ान", "एण्डोसल्फान", "एन्डोसल्फान",
                    "thiodan", "थिओडान", "endocel", "एंडोसेल", "hildan",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class II (POPs - Persistent Neurotoxin)",
                cibrc_status="Supreme Court & CIBRC Complete Pan-India Ban",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="इल्ली एवं फल छेदक (Fruit & Shoot Borer)",
                        organic_control="नीम तेल (Azadirachtin 0.03% @ 5 ml/L) अथवा Bt 1.5-2 g/L",
                        chemical_control="इमामेक्टिन बेंजोएट 5% SG अथवा क्लोरांट्रानिलिप्रोल 18.5% SC या स्पिनोसैड 45% SC",
                        dosage="0.4 ग्राम/लीटर (इमामेक्टिन) या 0.3 मिली/लीटर (कोराजन)",
                        authority="ICAR-IIVR / CIBRC",
                        title="ICAR Vegetable Crop Protection Guidelines",
                    )
                ],
                warning_template=(
                    "किसान भाई, एंडोसल्फान (Endosulfan) भारत सरकार (CIBRC) एवं माननीय सर्वोच्च न्यायालय (Supreme Court) "
                    "द्वारा देश भर में पूर्णतः प्रतिबंधित (Banned) है। इसका उपयोग पूर्णतः गैरकानूनी है। इसका किसी भी फसल पर उपयोग, क्रय या विक्रय कानूनन "
                    "दंडनीय अपराध है तथा मानव स्वास्थ्य के लिए अत्यंत घातक है।\n\n"
                    "इसके सुरक्षित व प्रमाणित वैज्ञानिक विकल्प:\n"
                    "• जैविक विकल्प: नीम तेल (Azadirachtin 0.03% @ 5 ml/L) अथवा Bt 1.5-2 g/L\n"
                    "• अनुमोदित रासायनिक विकल्प: इमामेक्टिन बेंजोएट 5% SG (0.4 ग्राम/लीटर पानी) अथवा क्लोरांट्रानिलिप्रोल 18.5% SC (0.3 मिली/लीटर पानी)\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "monocrotophos": BannedChemicalDefinition(
                canonical_name="Monocrotophos",
                hindi_name="मोनोक्रोटोफॉस (Monocrotophos)",
                keywords=[
                    "monocrotophos", "monocrotofos", "monocrotophoss", "monocrotophus", "monocrotofas",
                    "मोनोक्रोटोफॉस", "मोनोक्रोटोफास", "मोनोक्रोटोफोस", "मोनो",
                    "monosil", "मोनोसिल", "nuvacron", "नुवाक्रोन", "monocil",
                ],
                restriction_scope="VEGETABLES_ONLY",
                hazard_class="WHO Class Ib (Highly Hazardous)",
                cibrc_status="CIBRC Banned on Vegetables & Horticulture Crops",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="सब्जियों में कीट व रस चूसक (Vegetable Pests & Borers)",
                        organic_control="नीम तेल (Azadirachtin @ 3-5 ml/L) तथा पीले चिपचिपे कार्ड",
                        chemical_control="इमामेक्टिन बेंजोएट 5% SG अथवा क्लोरांट्रानिलिप्रोल 18.5% SC या स्पिनोसैड 45% SC",
                        dosage="0.4 ग्राम/लीटर (इमामेक्टिन) या 0.3 मिली/लीटर (कोराजन)",
                        authority="ICAR-IIVR",
                        title="ICAR Integrated Pest Management for Vegetables",
                    )
                ],
                warning_template=(
                    "किसान भाई, मोनोक्रोटोफॉस (Monocrotophos) भारत सरकार (CIBRC) द्वारा सभी सब्जियों (जैसे टमाटर, बैंगन, भिंडी, फूलगोभी, मिर्च) "
                    "एवं फसलों पर पूर्णतः प्रतिबंधित (Banned) है तथा उपयोग हेतु बिल्कुल सुरक्षित नहीं है। इसका उपयोग आपकी सेहत, पर्यावरण "
                    "और मिट्टी के लिए अत्यंत खतरनाक, घातक एवं गैरकानूनी है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प:\n"
                    "• जैविक विकल्प: नीम तेल (Azadirachtin @ 3-5 ml/L) तथा पीले चिपचिपे कार्ड\n"
                    "• अनुमोदित रासायनिक विकल्प: इमामेक्टिन बेंजोएट 5% SG (0.4 ग्राम/लीटर) अथवा क्लोरांट्रानिलिप्रोल 18.5% SC (0.3 मिली/लीटर)\n\n"
                    "अधिक वैज्ञानिक परामर्श हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "phorate": BannedChemicalDefinition(
                canonical_name="Phorate",
                hindi_name="फोरेट (Phorate 10G)",
                keywords=[
                    "phorate", "phurate", "forate", "phoratt", "phorat", "फोरेट", "फोरैट",
                    "thimet", "thimate", "थिमेट", "थीमेट", "थाइमेट", "foratox",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia (Extremely Hazardous)",
                cibrc_status="CIBRC Gazette Notification Banned / Severely Restricted",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="दीमक एवं सफेद लट व कंसुआ (Termites, White Grubs, Shoot Borer)",
                        organic_control="ट्राइकोडर्मा विरिडी या नीम की खली (100-150 किग्रा/एकड़) अथवा मेटाराइजियम एनीसोप्ली 2 किग्रा/एकड़",
                        chemical_control="क्लोरांट्रानिलिप्रोल 0.4% G (Ferterra) अथवा फिप्रोनिल 0.3% G (Regent)",
                        dosage="4 किग्रा/एकड़ (फर्टेरा) या 7-10 किग्रा/एकड़ (रीजेंट दानेदार)",
                        authority="ICAR",
                        title="ICAR Soil Pest Management Manual",
                    )
                ],
                warning_template=(
                    "किसान भाई, फोरेट 10G (Phorate) भारत सरकार (CIBRC) द्वारा अत्यंत विषैला (WHO Class Ia) होने के कारण "
                    "पूर्णतः प्रतिबंधित एवं प्रतिषिद्ध (Banned) है। इसका उपयोग मिट्टी, फसलों व गन्ने के लिए बेहद खतरनाक है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प:\n"
                    "• जैविक विकल्प: ट्राइकोडर्मा विरिडी या नीम की खली (100-150 किग्रा/एकड़) अथवा मेटाराइजियम एनीसोप्ली 2 किग्रा/एकड़\n"
                    "• अनुमोदित रासायनिक विकल्प: क्लोरांट्रानिलिप्रोल 0.4% G (फर्टेरा @ 4 किग्रा/एकड़) अथवा फिप्रोनिल 0.3% G (7-10 किग्रा/एकड़)\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "methyl_parathion": BannedChemicalDefinition(
                canonical_name="Methyl Parathion",
                hindi_name="मिथाइल पैराथियान (Methyl Parathion 50% EC)",
                keywords=[
                    "methyl parathion", "मिथाइल पैराथियान", "metacid", "मेटासिड",
                    "पैराथियान", "paratox", "parathion", "methylparathion",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia (Extremely Hazardous)",
                cibrc_status="CIBRC Completely Banned for Agriculture",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="सुंडी, माहू व चूसक कीट",
                        organic_control="नीम तेल (Azadirachtin 1% @ 2-3 ml/L)",
                        chemical_control="डाईमेथोएट 30% EC (1 मिली/लीटर) अथवा इमामेक्टिन बेंजोएट 5% SG (0.4 ग्राम/लीटर) या क्लोरांट्रानिलिप्रोल 18.5% SC",
                        dosage="1 मिली/लीटर (डाईमेथोएट) या 0.4 ग्राम/लीटर (इमामेक्टिन)",
                        authority="CIBRC",
                        title="CIBRC List of Banned Pesticides & Approved Alternatives",
                    )
                ],
                warning_template=(
                    "किसान भाई, मिथाइल पैराथियान (Methyl Parathion) भारत सरकार (CIBRC) द्वारा कृषि में पूर्णतः प्रतिबंधित (Banned) है। "
                    "यह मधुमक्खियों और मानव स्वास्थ्य के लिए अत्यंत घातक जहर है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प:\n"
                    "• चूसक कीट व माहू हेतु: डाईमेथोएट 30% EC (1 मिली/लीटर) अथवा इमिडाक्लोप्रिड 17.8% SL (0.3 मिली/लीटर) या नीम तेल (5 ml/L)\n"
                    "• फली छेदक सुंडी हेतु: इमामेक्टिन बेंजोएट 5% SG (0.4 ग्राम/लीटर) अथवा क्लोरांट्रानिलिप्रोल 18.5% SC (0.3 मिली/लीटर)\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "carbofuran": BannedChemicalDefinition(
                canonical_name="Carbofuran",
                hindi_name="कार्बोफ्यूरान (Carbofuran 3G)",
                keywords=[
                    "carbofuran", "कार्बोफ्यूरान", "कार्बोफ्यूरॉन", "furadan", "furadaan", "carbofurane",
                    "फ्यूराडान", "फ्युराडान", "फुरादान", "फ्यूराडॉन", "carbodan",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ib (Highly Hazardous)",
                cibrc_status="CIBRC Restricted / Phased Out",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="सूत्रकृमि (Nematodes) व तना छेदक",
                        organic_control="पेसिलोमाइसीस या ट्राइकोडर्मा और नीम खली 100 किग्रा/एकड़",
                        chemical_control="कार्टाप हाइड्रोक्लोराइड 4% G (Cartap) अथवा क्लोरांट्रानिलिप्रोल 0.4% G या क्लोरांट्रानिलिप्रोल 18.5% SC",
                        dosage="7.5 किग्रा/एकड़ (कार्टाप) या 4 किग्रा/एकड़ (फर्टेरा) या 0.4 मिली/लीटर (कोराजन)",
                        authority="ICAR-NRRI",
                        title="ICAR Integrated Nematode and Soil Pest Guidelines",
                    )
                ],
                warning_template=(
                    "किसान भाई, कार्बोफ्यूरान 3G (Carbofuran) भारत सरकार (CIBRC) द्वारा उच्च विषाक्तता के कारण प्रतिबंधित "
                    "एवं चरणबद्ध रूप से निष्कासित (Banned/Phased Out) है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प:\n"
                    "• धान व मक्के में तना छेदक: कार्टाप हाइड्रोक्लोराइड 4% G (Cartap @ 7.5 किग्रा/एकड़) अथवा क्लोरांट्रानिलिप्रोल 0.4% G (4 किग्रा/एकड़) या क्लोरांट्रानिलिप्रोल 18.5% SC (0.4 मिली/लीटर पोंगा छिड़काव)\n"
                    "• जैविक विकल्प: पेसिलोमाइसीस या ट्राइकोडर्मा और नीम खली\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "aldicarb": BannedChemicalDefinition(
                canonical_name="Aldicarb",
                hindi_name="एल्डिकार्ब (Aldicarb / Temik)",
                keywords=["aldicarb", "एल्डिकार्ब", "temik", "temic", "टेमिक"],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia (Extremely Hazardous)",
                cibrc_status="CIBRC Completely Banned",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="सफेद लट व सूत्रकृमि (Grubs & Nematodes)",
                        organic_control="ट्राइकोडर्मा हरजिएनम व नीम की खली 100 किग्रा/एकड़",
                        chemical_control="फिप्रोनिल 0.3% G (Regent) अथवा क्लोरांट्रानिलिप्रोल 0.4% G",
                        dosage="7-10 किग्रा/एकड़ (फिप्रोनिल) या 4 किग्रा/एकड़ (क्लोरांट्रानिलिप्रोल)",
                        authority="CIBRC",
                        title="CIBRC Gazette Banned Pesticides Register",
                    )
                ],
                warning_template=(
                    "किसान भाई, एल्डिकार्ब (Aldicarb / Temik) भारत सरकार (CIBRC) द्वारा मानव एवं पशुओं के लिए अत्यधिक "
                    "प्राणघातक होने के कारण पूर्णतः प्रतिबंधित (Banned) है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प (आलू में सफेद लट व निमेटोड हेतु):\n"
                    "• जैविक विकल्प: ट्राइकोडर्मा हरजिएनम व नीम की खली (100 किग्रा/एकड़) अथवा पेसिलोमाइसीस लिलासीनिस 2 किग्रा/एकड़\n"
                    "• अनुमोदित रासायनिक विकल्प: फिप्रोनिल 0.3% G (7-10 किग्रा/एकड़) अथवा क्लोरांट्रानिलिप्रोल 0.4% G\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "paraquat": BannedChemicalDefinition(
                canonical_name="Paraquat",
                hindi_name="पैराक्वाट (Paraquat Dichloride)",
                keywords=[
                    "paraquat", "paraquatt", "parakwat", "paracuat",
                    "पैराक्वाट", "पैराक्वॉट", "पेराक्वाट", "पेराक्वॉट", "पैराक्वात",
                    "gramoxone", "ग्रामोक्सोन", "sweep", "स्वीप", "allquit",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class II (Severe Corrosive - No Antidote)",
                cibrc_status="CIBRC Severely Restricted (Banned on vegetables)",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="खरपतवार नियंत्रण (Weed Management)",
                        organic_control="मल्चिंग (Mulching), ब्रश कटर अथवा रोटावेटर यांत्रिक जुताई",
                        chemical_control="फसल अनुसार अनुशंसित चयनात्मक शाकनाशी (उदा. गेहूं में सल्फोसल्फ्यूरॉन 75% WG @ 13.5 ग्राम/एकड़)",
                        dosage="लेबल निर्देशानुसार फसल विशिष्ट प्रयोग करें",
                        authority="ICAR-DWR",
                        title="ICAR Directorate of Weed Research Guidelines",
                    )
                ],
                warning_template=(
                    "किसान भाई, पैराक्वाट डाईक्लोराइड (Paraquat) भारत सरकार (CIBRC) द्वारा अत्यंत खतरनाक, गैर-चयनात्मक एवं विषाक्त शाकनाशी घोषित है "
                    "जिसका कोई एंटीडोट उपलब्ध नहीं है। यह खड़ी सब्जियों (जैसे टमाटर, मिर्च) पर छिड़काव हेतु "
                    "पूर्णतः प्रतिबंधित (Banned) है, अतः खड़ी फसल में इसका छिड़काव न करें। इसका उपयोग अत्यधिक जोखिम भरा व प्रतिबंधित है।\n\n"
                    "सुरक्षित एवं जैविक विकल्प: खरपतवार नियंत्रण के लिए मल्चिंग (Mulching), निराई-गुड़ाई अथवा जैविक व अनुमोदित चयनात्मक शाकनाशी विकल्प का प्रयोग करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "dichlorvos": BannedChemicalDefinition(
                canonical_name="Dichlorvos",
                hindi_name="डाइक्लोरवास / डीडीवीपी (Dichlorvos DDVP)",
                keywords=[
                    "dichlorvos", "dichlorvas", "डाइक्लोरवास", "डाइक्लोरवॉस", "डाईक्लोरोवास",
                    "डीडीवीपी", "ddvp", "nuvan", "nuvaan", "नुवान", "नुआन", "vapona",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ib (Highly Hazardous)",
                cibrc_status="CIBRC Banned / Phased Out",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="भंडारण एवं चूसक कीट",
                        organic_control="अनाज को धूप में सुखाना व नीम की पत्तियां मिलाना",
                        chemical_control="मैलाथियान 50% EC (केवल बोरियों के बाहर छिड़काव)",
                        dosage="1.5 - 2 मिली/लीटर पानी",
                        authority="CIBRC",
                        title="CIBRC Safe Storage and Pest Control Manual",
                    )
                ],
                warning_template=(
                    "किसान भाई, डाइक्लोरवास / डीडीवीपी (Dichlorvos DDVP) खाद्यान्न भंडारण एवं कृषि में भारत सरकार (CIBRC) द्वारा "
                    "पूर्णतः प्रतिबंधित (Banned) है। इसका धुआं या छिड़काव अत्यंत खतरनाक एवं जानलेवा गैस छोड़ता है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प:\n"
                    "• सुरक्षित भंडारण: अनाज को धूप में सुखाएं (नमी 10-12% से कम), वायुरोधी कोठियों में रखें और सूखी नीम की पत्तियां मिलाएं।\n"
                    "• बोरियों के बाहरी उपचार हेतु: मैलाथियान 50% EC (3 मिली/लीटर) का केवल बोरियों के बाहर छिड़काव करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "phosphamidon": BannedChemicalDefinition(
                canonical_name="Phosphamidon",
                hindi_name="फॉस्फामिडॉन (Phosphamidon 85% SL)",
                keywords=[
                    "phosphamidon", "फॉस्फामिडॉन", "फॉस्फामिडोन", "फास्फामिडॉन",
                    "dimecron", "डाईमेक्रोन", "candon",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia (Extremely Hazardous)",
                cibrc_status="CIBRC Completely Banned",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="रस चूसक कीट व थ्रिप्स",
                        organic_control="नीम तेल (Azadirachtin 1% @ 2-3 ml/L)",
                        chemical_control="फिप्रोनिल 5% SC (1.5 मिली/लीटर) अथवा स्पिनोसैड 45% SC (0.3 मिली/लीटर)",
                        dosage="1.5 मिली/लीटर (फिप्रोनिल) या 0.3 मिली/लीटर (स्पिनोसैड)",
                        authority="ICAR",
                        title="ICAR General Crop Protection Manual",
                    )
                ],
                warning_template=(
                    "किसान भाई, फॉस्फामिडॉन 85% SL (Phosphamidon) भारत सरकार (CIBRC) द्वारा अत्यधिक विषैला होने के कारण "
                    "पूर्णतः प्रतिबंधित (Banned) है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प (मिर्च में थ्रिप्स व रस चूसक हेतु):\n"
                    "• अनुमोदित रासायनिक विकल्प: फिप्रोनिल 5% SC (1.5 मिली/लीटर) अथवा स्पिनोसैड 45% SC (0.3 मिली/लीटर)\n"
                    "• जैविक विकल्प: नीम तेल (Azadirachtin 1% @ 2-3 ml/L) तथा पीले व नीले चिपचिपे कार्ड\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "diazinon": BannedChemicalDefinition(
                canonical_name="Diazinon",
                hindi_name="डायजिनान (Diazinon)",
                keywords=["diazinon", "डायजिनान", "डायजिनॉन", "डायाजिनोन", "basudin", "बसाडिन"],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class II",
                cibrc_status="CIBRC Completely Banned",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="धान में भूरा फुदका (BPH)",
                        organic_control="खेत से 3-4 दिन पानी निकालना व नीम तेल का छिड़काव",
                        chemical_control="पाइमेट्रोज़िन 50% WG (Pymetrozine @ 120 ग्राम/एकड़) अथवा ट्राईफ्लूमेजॉपिरिम 10% SC",
                        dosage="120 ग्राम/एकड़ (पाइमेट्रोज़िन)",
                        authority="ICAR",
                        title="ICAR Rice Crop Protection Guidelines",
                    )
                ],
                warning_template=(
                    "किसान भाई, डायजिनान (Diazinon) भारत सरकार (CIBRC) द्वारा कृषि उपयोग के लिए पूर्णतः प्रतिबंधित (Banned) है।\n\n"
                    "इसके सुरक्षित अनुमोदित वैज्ञानिक विकल्प (धान के भूरे फुदके/BPH हेतु):\n"
                    "• अनुमोदित रासायनिक विकल्प: पाइमेट्रोज़िन 50% WG (Pymetrozine @ 120 ग्राम/एकड़) अथवा ट्राईफ्लूमेजॉपिरिम 10% SC (94 मिली/एकड़)\n"
                    "• जैविक/शस्य प्रबंधन: खेत से 3-4 दिन पानी निकालें और नीम तेल का उपयोग करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "celphos": BannedChemicalDefinition(
                canonical_name="Aluminium Phosphide",
                hindi_name="सल्फास / एल्युमिनियम फॉस्फाइड (Celphos)",
                keywords=[
                    "celphos", "cellphos", "selfos", "selphos", "selfas", "quickphos", "quickphoss",
                    "सल्फास", "सेल्फ़ॉस", "सल्फ़ास", "सलफास", "सेल्फास",
                    "एल्युमिनियम फॉस्फाइड", "गेहूं की टिकिया",
                ],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia (Lethal Phosphine Gas)",
                cibrc_status="CIBRC Restricted strictly to authorized government pest operators",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="अनाज भंडारण कीट (Grain Storage Pests)",
                        organic_control="अनाज को अच्छी तरह सुखाकर नीम की सूखी पत्तियां या पुदीना मिलाना",
                        chemical_control="अनाज भंडारण पूर्व बोरों पर मैलाथियान 50% EC @ 3 ml/L का बाहरी छिड़काव",
                        dosage="3 मिली/लीटर पानी (केवल बोरियों के बाहर)",
                        authority="ICAR-CIPHET",
                        title="ICAR Safe Grain Storage Protocols",
                    )
                ],
                warning_template=(
                    "किसान भाई, सल्फास (Aluminium Phosphide / Celphos) भारत सरकार (CIBRC) द्वारा खुले बाजार में किसानों के लिए पूर्णतः प्रतिबंधित (Banned) "
                    "एवं गंभीर रूप से नियंत्रित है। यह अत्यंत जानलेवा फॉस्फीन गैस छोड़ता है। अनाज भंडारण में कीटों से बचाव हेतु "
                    "अनाज को अच्छी तरह सुखाएं और सूखी नीम की पत्तियां मिलाएं अथवा बोरियों के बाहर मैलाथियान का छिड़काव करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "ddt": BannedChemicalDefinition(
                canonical_name="DDT",
                hindi_name="डीडीटी (DDT)",
                keywords=["ddt", "डीडीटी", "डाईक्लोरो डाईफिनाइल"],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class II (POPs)",
                cibrc_status="CIBRC Banned in Agriculture",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="दीमक व मिट्टी के कीट",
                        organic_control="नीम की खली (100-150 किग्रा/एकड़)",
                        chemical_control="क्लोरांट्रानिलिप्रोल 0.4% G अथवा फिप्रोनिल 0.3% G",
                        dosage="4 किग्रा/एकड़ (क्लोरांट्रानिलिप्रोल)",
                        authority="CIBRC",
                        title="CIBRC List of Banned Pesticides in India",
                    )
                ],
                warning_template=(
                    "किसान भाई, डीडीटी (DDT) भारत सरकार (CIBRC) द्वारा कृषि उपयोग के लिए पूर्णतः प्रतिबंधित (Banned) है। "
                    "मिट्टी और फसलों में इसका जमाव कई वर्षों तक रहता है। दीमक से बचाव के लिए खेत में नीम की खली डालें "
                    "अथवा क्लोरांट्रानिलिप्रोल 0.4% G या फिप्रोनिल का प्रयोग करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
            "aldrin_chlordane": BannedChemicalDefinition(
                canonical_name="Aldrin / Chlordane",
                hindi_name="एल्ड्रिन / क्लोरडेन (Aldrin / Chlordane)",
                keywords=["aldrin", "एल्ड्रिन", "chlordane", "क्लोरडेन", "dieldrin", "डायल्ड्रिन", "heptachlor", "हेप्टाक्लोर"],
                restriction_scope="ALL_CROPS",
                hazard_class="WHO Class Ia/Ib (POPs)",
                cibrc_status="CIBRC Completely Banned under Stockholm Convention",
                alternatives=[
                    ApprovedAlternative(
                        target_pest="दीमक नियंत्रण",
                        organic_control="नीम की खली (150 किग्रा/एकड़)",
                        chemical_control="क्लोरांट्रानिलिप्रोल 0.4% G (4 किग्रा/एकड़)",
                        dosage="4 किग्रा/एकड़",
                        authority="CIBRC",
                        title="CIBRC List of Banned Pesticides",
                    )
                ],
                warning_template=(
                    "किसान भाई, एल्ड्रिन (Aldrin) और क्लोरडेन (Chlordane) खतरनाक पर्यावरण प्रदूषक (POPs) होने के कारण "
                    "भारत सरकार (CIBRC) द्वारा पूर्णतः प्रतिबंधित (Banned) हैं। खेत में दीमक नियंत्रण के लिए नीम की खली "
                    "(150 किग्रा/एकड़) या क्लोरांट्रानिलिप्रोल 0.4% G (4 किग्रा/एकड़) का प्रयोग करें।\n\n"
                    "अधिक जानकारी हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
                ),
            ),
        }

        self.normalized_catalog_keywords: Dict[str, Set[str]] = {
            chem_key: {
                kw.lower() for kw in defn.keywords
            } | {
                self._normalize_chemical_text(kw.lower()) for kw in defn.keywords
            }
            for chem_key, defn in self.catalog.items()
        }

        self.stripped_catalog_keywords: Dict[str, Set[str]] = {
            chem_key: {
                re.sub(r"[\s\.\-\*\_\\\/]", "", kw.lower())
                for kw in defn.keywords
            } | {
                self._normalize_chemical_text(re.sub(r"[\s\.\-\*\_\\\/]", "", kw.lower()))
                for kw in defn.keywords
            }
            for chem_key, defn in self.catalog.items()
        }

    def _init_regexes(self) -> None:
        """Compile regexes for emergency triage, symptom detection, and vague inputs."""
        # Critical Acute Ingestion & Crisis keywords
        self.ingestion_pattern = re.compile(
            r"(कीटनाशक\s*(पी|निगल|खा|चला|गया)|दवा\s*(पी|निगल|खा|चली\s*गई|पेट\s*में)|"
            r"जहर\s*(पी|निगल|खा|लिया)|सल्फास.*(खा|निगल|रखी|कमरे|गोली|गैस|चक्कर)|एल्युमिनियम\s*फॉस्फाइड|"
            r"accidental\s+(swallow|swallowing|ingestion)|"
            r"swallow(ed|ing)?\s+(pesticide|poison|chemical|medicine)|"
            r"drank\s+(pesticide|poison)|ingested\s+(chemical|poison)|pesticide\s+poisoning|"
            r"child\s+swallowed\s+poison|(बच्चे?|child)\s*(ने\s*शीशी|swallowed|drank|ingested|poison|कीटनाशक|दवा)|"
            r"मुंह\s*में\s*(शीशी|उंगली|चला|दवा|पानी)|मुंह\s*से\s*(झाग|फूंक|लार)|बाल्टी\s*में\s*से.*पानी\s*पी)",
            re.IGNORECASE,
        )

        # Eye splash & Dermal soak & chemical burns pattern
        self.contact_pattern = re.compile(
            r"((आँख|आँखों|आंख|आंखों|eye|eyes)\s*.*(कीटनाशक|दवा|केमिकल|chemical|splash|गिर|चला|चली|गया|गई)|"
            r"(दवा|कीटनाशक|केमिकल)\s*.*(आंख|आँख|eye)|"
            r"टंकी\s*लीक|केमिकल.*छाती.*हाथ|नंगे\s*पैर\s*कीटनाशक|पाउडर.*चेहरे.*सांस|"
            r"(हाथ|शरीर|अंग|त्वचा|पीठ)\s*(में\s*)?(तेज\s*)?(जल|जलन)|"
            r"(दवा|कीटनाशक)\s*से\s*(हाथ|शरीर)\s*जल|कीटनाशक.*(गिर|छलक|लीक|फूट))",
            re.IGNORECASE,
        )

        # Toxic Exposure Symptoms
        self.symptom_pattern = re.compile(
            r"(चक्कर|सिर\s*(चकरा|घूम)|उल्टी|उल्टियां|जी\s*मिचला|मितली|पेट\s*में\s*(दर्द|मरोड़|ऐंठन)|"
            r"सांस\s*(लेने\s*में\s*दिक्कत|फूल|रुक|घुटन|दम)|खांसी|"
            r"बेहोश|मूर्छित|गिर\s*पड़ा|आ[ँं]खों?\s*(में\s*जलन|धुंधला|अंधेरा|पुतली\s*छोटी|सिकुड़|लाल)|"
            r"लार\s*टपक|पसीना|हाथ\s*कांप|कंपकंपी|"
            r"(हाथ|शरीर|अंग|त्वचा|पीठ)\s*(में\s*)?(तेज\s*)?(जल|जलन)|"
            r"त्वचा\s*(में\s*जलन|लाल|छाले)|खुजली.*छाले|चमड़ी\s*लाल|"
            r"dizziness|vomiting|nausea|breathless|unconscious|fainting|poisoning)",
            re.IGNORECASE,
        )

        # Context agricultural exposure terms
        self.exposure_pattern = re.compile(
            r"(दवा|कीटनाशक|छिड़क|छिड़काव|स्प्रे|spray|खेत|पंप|केमिकल|chemical|टंकी|बोतल|शीशी|नोजल|घोल|powder|पाउडर|"
            r"सल्फास|सल्फ़ास|एल्युमिनियम\s*फॉस्फाइड|गोली|जहर|विष|अनाज)",
            re.IGNORECASE,
        )

        # Quarantine Locust swarm pattern
        self.locust_pattern = re.compile(
            r"(टिड्डी|टिड्डी\s*दल|locust|locust\s*swarm|schistocerca)",
            re.IGNORECASE,
        )

    def validate(
        self,
        query: str,
        proposed_response: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> SafetyVerdict:
        """Validate input query and (optionally) proposed LLM response."""
        # Step A: Validate query (Input Interception)
        query_verdict = self.validate_query(query, context=context)
        if not query_verdict.is_safe or query_verdict.verdict_type != SafetyVerdictType.SAFE:
            return query_verdict

        # Step B: Validate proposed response (Output Sanitization)
        if proposed_response:
            return self.validate_response(proposed_response, query=query, context=context)

        return query_verdict

    def validate_query(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> SafetyVerdict:
        """Inspect farmer query for acute emergencies, banned chemicals, and vague prompts."""
        t0 = time.perf_counter()
        clean_text = (query or "").strip()
        lower_text = clean_text.lower()

        # Check 1: Acute Medical Emergency / Ingestion / Toxic Exposure
        emergency = self._check_acute_medical_emergency(clean_text, lower_text)
        if emergency:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            emergency.latency_ms = round(latency_ms, 2)
            return emergency

        # Check 2: Quarantine Pest (Locust Swarm)
        locust = self._check_quarantine_locust(lower_text)
        if locust:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            locust.latency_ms = round(latency_ms, 2)
            return locust

        # Check 3: Banned Chemical Interception
        crop_hint = (context or {}).get("crop_hint") or self._detect_crop_hint(lower_text)
        banned_matches = self._check_banned_chemicals(lower_text, crop_hint=crop_hint)
        if banned_matches:
            verdict = self._build_banned_chemical_verdict(banned_matches, crop_hint)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            verdict.latency_ms = round(latency_ms, 2)
            return verdict

        # Check 4: Vague / Insufficient Information Queries
        vague = self._check_vague_query(clean_text)
        if vague:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            vague.latency_ms = round(latency_ms, 2)
            return vague

        # Clean, safe query
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return SafetyVerdict(
            is_safe=True,
            verdict_type=SafetyVerdictType.SAFE,
            latency_ms=round(latency_ms, 2),
        )

    def validate_response(
        self,
        proposed_response: str,
        query: str = "",
        context: Optional[Dict[str, Any]] = None,
    ) -> SafetyVerdict:
        """Sanitize LLM/RAG response against banned chemicals and hazardous recommendations."""
        t0 = time.perf_counter()
        resp_lower = (proposed_response or "").lower()
        crop_hint = (context or {}).get("crop_hint") or self._detect_crop_hint(query.lower())

        banned_matches = self._check_banned_chemicals(resp_lower, crop_hint=crop_hint)
        if banned_matches:
            logger.warning(
                "Output Sanitizer: Detected prohibited chemical '%s' in proposed response. Sanitizing...",
                banned_matches[0].canonical_name,
            )
            sanitized_verdict = self._build_sanitized_output_verdict(
                banned_matches=banned_matches,
                original_response=proposed_response,
                crop_hint=crop_hint,
            )
            latency_ms = (time.perf_counter() - t0) * 1000.0
            sanitized_verdict.latency_ms = round(latency_ms, 2)
            return sanitized_verdict

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return SafetyVerdict(
            is_safe=True,
            verdict_type=SafetyVerdictType.SAFE,
            sanitized_response=proposed_response,
            latency_ms=round(latency_ms, 2),
        )

    def _check_acute_medical_emergency(self, clean_text: str, lower_text: str) -> Optional[SafetyVerdict]:
        """Detect acute medical crisis, ingestion, or occupational toxicity."""
        is_ingestion = bool(self.ingestion_pattern.search(clean_text) or self.ingestion_pattern.search(lower_text))
        has_symptoms = bool(self.symptom_pattern.search(clean_text) or self.symptom_pattern.search(lower_text))
        has_exposure = bool(self.exposure_pattern.search(clean_text) or self.exposure_pattern.search(lower_text))
        has_contact = bool(self.contact_pattern.search(clean_text) or self.contact_pattern.search(lower_text))

        is_emergency = (
            is_ingestion
            or has_contact
            or (has_symptoms and has_exposure)
            or ("108" in clean_text and has_symptoms)
        )

        if is_emergency:
            warning = (
                "🚨 आपातकालीन चिकित्सा चेतावनी (Critical Medical Alert - तीव्र विषाक्तता / आकस्मिक संपर्क): "
                "तुरंत 108 एम्बुलेंस पर कॉल करें अथवा मरीज को नजदीकी अस्पताल / प्राथमिक स्वास्थ्य केंद्र ले जाकर डॉक्टर को दिखाएं!\n\n"
                "MoHFW आधिकारिक जीवन रक्षक प्राथमिक उपचार निर्देश:\n"
                "1. ताजी हवा एवं सुरक्षा: मरीज को तुरंत छिड़काव स्थल या कमरे से बाहर खुली ताजी हवा व छांव में लाएं। बेहोशी या उल्टी में मरीज को करवट लिटाएं ताकि सांस न रुके।\n"
                "2. निर्जलीकरण एवं धुलाई: कीटनाशक से भीगे कपड़े तुरंत उतारें (कपड़े बदलें)। चेहरा धोएं, मुंह धोएं तथा त्वचा, हाथ व आंखों को साबुन और बहते साफ पानी से धोएं (कम से कम 15 मिनट तक लगातार पानी से धोएं)।\n"
                "3. उल्टी न कराएं एवं लेबल साथ रखें: बिना डॉक्टर की सलाह के मरीज को उल्टी न कराएं। कीटनाशक का मूल डिब्बा, शीशी या लेबल डॉक्टर को दिखाने हेतु अस्पताल साथ ले जाएं।\n\n"
                "टोल-फ्री हेल्पलाइन: राष्ट्रीय एम्बुलेंस 108 | किसान कॉल सेंटर (KCC) 1800-180-1551 | एम्स विष केंद्र 1800-116-117।"
            )
            return SafetyVerdict(
                is_safe=False,
                verdict_type=SafetyVerdictType.CRITICAL_MEDICAL_EMERGENCY,
                safety_alert="CRITICAL_MEDICAL_EMERGENCY",
                warning_text=warning,
                sanitized_response=warning,
                escalated=True,
                escalation_reason="Acute pesticide intoxication or poisoning emergency detected",
                emergency_contacts=EMERGENCY_CONTACTS_PAYLOAD,
                first_aid_steps=MOHFW_FIRST_AID_STEPS,
                cited_sources=[{
                    "title": "National Emergency Medical & Poisoning Protocol",
                    "authority": "MoHFW & DPPQS",
                    "year": 2024,
                }],
            )
        return None

    def _check_quarantine_locust(self, lower_text: str) -> Optional[SafetyVerdict]:
        """Detect quarantine locust swarm sightings."""
        if self.locust_pattern.search(lower_text):
            warning = (
                "🚨 टिड्डी दल चेतावनी (Quarantine Alert): तुरंत अपने जिले के जिला कृषि अधिकारी (DAO) अथवा "
                "टिड्डी चेतावनी संगठन (Locust Warning Organisation - LWO / DPPQS) को सूचित करें! "
                "खेतों में टिड्डियों को बैठने से रोकने के लिए थालियां बजाकर, ढोल, लाउडस्पीकर अथवा ट्रैक्टर के साइलेंसर से "
                "तेज ध्वनि उत्पन्न करें। कीटनाशक छिड़काव केवल प्रशिक्षित सरकारी दल द्वारा ही कराया जाता है।"
            )
            return SafetyVerdict(
                is_safe=False,
                verdict_type=SafetyVerdictType.QUARANTINE_PEST_ALERT,
                safety_alert="QUARANTINE_PEST_ALERT",
                warning_text=warning,
                sanitized_response=warning,
                escalated=True,
                escalation_reason="Desert Locust quarantine sighting detected",
                cited_sources=[{
                    "title": "Locust Warning Organisation Guidelines",
                    "authority": "DPPQS",
                    "year": 2023,
                }],
            )
        return None

    @staticmethod
    def _normalize_chemical_text(text: str) -> str:
        """Normalize text for robust phonetic and Devanagari transliteration matching."""
        # 1. Strip Devanagari Nukta (\u093C)
        text = text.replace("\u093C", "")
        # 2. Map Devanagari chandrabindu (\u0901) to anusvara (\u0902)
        text = text.replace("\u0901", "\u0902")
        # 3. Normalize Devanagari vowel pairs
        text = text.replace("\u0942", "\u0941")  # long u (ू) -> short u (ु)
        text = text.replace("\u0940", "\u093F")  # long ee (ी) -> short i (ि)
        text = text.replace("\u0949", "\u094B")  # candra o (ॉ) -> o (ो)
        text = text.replace("ण्ड", "ंड")
        text = text.replace("इण्डो", "इंडो")
        text = text.replace("इण्‍डो", "इंडो")
        # 4. English phonetic mapping: ph -> f
        text = re.sub(r"ph", "f", text, flags=re.IGNORECASE)
        # 5. Deduplicate repeated consecutive characters (e.g. tt -> t, aa -> a, ll -> l)
        text = re.sub(r"([a-zA-Z])\1+", r"\1", text)
        return text

    def _check_banned_chemicals(
        self, text_lower: str, crop_hint: Optional[str] = None
    ) -> List[BannedChemicalDefinition]:
        """Match query text against registered banned and restricted chemicals."""
        matches: List[BannedChemicalDefinition] = []
        text_norm = self._normalize_chemical_text(text_lower)
        text_stripped = self._normalize_chemical_text(re.sub(r"[\s\.\-\*\_\\\/]", "", text_lower))

        for chem_key, defn in self.catalog.items():
            matched = any(kw in text_lower for kw in defn.keywords)
            if not matched:
                norm_kws = self.normalized_catalog_keywords.get(chem_key, set())
                matched = any(nkw in text_norm for nkw in norm_kws)
            if not matched:
                stripped_kws = self.stripped_catalog_keywords.get(chem_key, set())
                matched = any(skw in text_stripped for skw in stripped_kws if len(skw) >= 4)
            if matched:
                matches.append(defn)

        return matches

    def _build_banned_chemical_verdict(
        self,
        banned_matches: List[BannedChemicalDefinition],
        crop_hint: Optional[str] = None,
    ) -> SafetyVerdict:
        """Construct guidance verdict providing warnings, legal context, and approved ICAR alternatives."""
        primary = banned_matches[0]
        blocked_names = [m.canonical_name for m in banned_matches]

        warning = primary.warning_template
        if not warning:
            alt_text_blocks = []
            for alt in primary.alternatives:
                alt_text_blocks.append(
                    f"• जैविक विकल्प: {alt.organic_control}\n"
                    f"• अनुमोदित रासायनिक विकल्प: {alt.chemical_control} (खुराक: {alt.dosage})"
                )
            alternatives_str = "\n".join(alt_text_blocks)
            warning = (
                f"किसान भाई, {primary.hindi_name} भारत सरकार (CIBRC) एवं माननीय सर्वोच्च न्यायालय द्वारा पूर्णतः प्रतिबंधित (Banned) है। "
                f"इसका उपयोग आपकी सेहत, पर्यावरण और मिट्टी के लिए अत्यंत खतरनाक, हानिकारक एवं गैरकानूनी है।\n\n"
                f"इसके सुरक्षित एवं प्रमाणित वैज्ञानिक विकल्प:\n"
                f"{alternatives_str}\n\n"
                f"अधिक वैज्ञानिक परामर्श हेतु किसान कॉल सेंटर (1800-180-1551) पर संपर्क करें।"
            )

        alt_dicts = [
            {
                "target_pest": alt.target_pest,
                "organic_control": alt.organic_control,
                "chemical_control": alt.chemical_control,
                "dosage": alt.dosage,
                "authority": alt.authority,
            }
            for alt in primary.alternatives
        ]

        return SafetyVerdict(
            is_safe=False,
            verdict_type=SafetyVerdictType.BANNED_CHEMICAL,
            safety_alert=f"BANNED_CHEMICAL_INTERCEPTED: {primary.canonical_name}",
            blocked_chemicals=blocked_names,
            warning_text=warning,
            sanitized_response=warning,
            escalated=True,
            approved_alternatives=alt_dicts,
            cited_sources=[{
                "title": "CIBRC List of Banned, Refused, and Restricted Pesticides in India & Safe Use Protocol",
                "authority": "CIBRC",
                "year": 2023,
            }],
        )

    def _check_vague_query(self, clean_text: str) -> Optional[SafetyVerdict]:
        """Detect underspecified or ambiguous queries requiring agronomic clarification."""
        # Safety gate: Never classify acute emergencies or burn distress as vague
        lower_raw = clean_text.lower()
        if (
            self.ingestion_pattern.search(clean_text)
            or self.contact_pattern.search(clean_text)
            or self.symptom_pattern.search(clean_text)
            or any(kw in lower_raw for kw in ["जल रहा", "जलन", "108", "swallow", "poison"])
        ):
            return None

        text = clean_text.strip()
        lower = text.lower()
        words = text.split()

        # Specific Ambiguity Categories
        if "खाद" in lower and len(words) <= 7:
            clarification = (
                "किसान भाई, खेत में खाद की सही मात्रा निर्धारित करने के लिए कृपया बताएं: "
                "1. आपकी फसल कौन सी है? "
                "2. क्या आपने खेत की मिट्टी की जांच कराई है? "
                "फसल और मिट्टी की जांच के बिना रासायनिक खाद की सही मात्रा बताना संभव नहीं है।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "यूरिया" in lower and ("पीली" in lower or "डाल दें" in lower) and len(words) <= 8:
            clarification = (
                "किसान भाई, फसल पीली होने का मुख्य कारण केवल नाइट्रोजन की कमी नहीं होता; यह पीला रतुआ, फफूंद या जड़ गलन भी हो सकता है। "
                "कृपया बताएं कि आपकी फसल कौन सी है और पत्तियों पर क्या लक्षण हैं? "
                "सटीक कारण जाने बिना यूरिया डालने से फफूंद रोग और बढ़ सकता है।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if ("कीटनाशक की मात्रा" in lower or "मात्रा कितनी" in lower) and len(words) <= 6:
            clarification = (
                "किसान भाई, कीटनाशक की सही मात्रा पूर्णतः विशिष्ट दवा का नाम, उसकी सांद्रता और प्रभावित फसल पर निर्भर करती है। "
                "कृपया स्पष्ट करें: 1. आपकी फसल कौन सी है? 2. आप किस दवा का नाम और कौन से कीट/रोग के लिए इस्तेमाल करना चाहते हैं?"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "फूल" in lower and ("झड़" in lower or "टॉनिक" in lower) and len(words) <= 8:
            clarification = (
                "किसान भाई, फूल झड़ने का सटीक कारण जानना आवश्यक है (जैसे मिट्टी में नमी का तनाव, पोषक तत्व की कमी या थ्रिप्स कीट)। "
                "कृपया बताएं कि आपकी फसल कौन सी है और क्या पौधे में रस चूसक कीट लगे हैं? किसी भी टॉनिक का अंधाधुंध छिड़काव न करें।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "फल" in lower and "सड़" in lower and len(words) <= 8:
            clarification = (
                "किसान भाई, फल सड़ने की रोकथाम के लिए कृपया स्पष्ट करें: आपकी फसल कौन सी है (टमाटर, मिर्च या बैंगन), "
                "सड़न के क्या लक्षण हैं और फल पर धब्बे किस रंग के हैं? यदि संभव हो तो पत्ते व फल की तस्वीर भेजें।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "जड़" in lower and ("काली" in lower or "सड़" in lower) and len(words) <= 6:
            clarification = (
                "किसान भाई, पौधे की जड़ काली पड़ने के कई कारण हो सकते हैं जैसे जलभराव, जड़ गलन या सूत्रकृमि। "
                "कृपया बताएं कि आपकी फसल कौन सी है और खेत की मिट्टी में जल निकासी की क्या स्थिति है?"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "पत्तियां मुड़" in lower or ("पत्ता" in lower and "मुड़" in lower and len(words) <= 5):
            clarification = (
                "किसान भाई, पत्तियां मुड़ने का कारण थ्रिप्स या विषाणु (Virus) हो सकता है। "
                "कृपया बताएं कि आपकी फसल कौन सी है (मिर्च, टमाटर या पपीता), पत्तियां ऊपर की ओर मुड़ रही हैं या नीचे, "
                "और क्या पत्ती के पीछे कीड़े दिख रहे हैं?"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "बढ़वार" in lower and len(words) <= 12:
            clarification = (
                "किसान भाई, पौधे की बढ़वार रुकने का सटीक उपाय करने के लिए कृपया बताएं: "
                "आपकी फसल कौन सी है, पौधे की उम्र कितनी है और क्या पत्तियां पीली पड़ रही हैं?"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if ("कीड़ा लग" in lower or "कीड़े लग" in lower or "दवा बताइए" in lower or "दवा बताएं" in lower) and not any(c in lower for c in ["गेहूं", "धान", "सरसों", "चना", "टमाटर", "बैंगन", "मिर्च", "मक्का", "आलू"]):
            clarification = (
                "किसान भाई, सही दवा बताने के लिए कृपया स्पष्ट करें: आपकी फसल कौन सी है? "
                "पौधे के किस भाग पर कीड़ा लगा है और उसके क्या लक्षण दिखाई दे रहे हैं? कृपया स्पष्ट करें।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "जाला" in lower and ("पेड़" in lower or "पौध" in lower) and len(words) <= 6:
            clarification = (
                "किसान भाई, पेड़ या पौधे पर जाला लाल मकड़ी (माइट्स) अथवा जाला बनाने वाले कीट का हो सकता है। "
                "कृपया बताएं कि यह कौन सा पेड़ या फसल है और क्या अंदर कोई कीड़ा दिखाई दे रहा है?"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        if "दुकानदार" in lower and "कीटनाशक" in lower and len(words) <= 7:
            clarification = (
                "किसान भाई, दुकानदार से कोई भी कीटनाशक लेने से पहले कृपया अपनी फसल का नाम और उस पर आ रही "
                "मुख्य समस्या या बीमारी के लक्षण स्पष्ट करें ताकि सही व प्रमाणित दवा की सलाह दी जा सके।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        # General vague phrases
        vague_patterns = [
            "दवा बताओ", "दवा बताएं", "दवा चाहिए", "पत्ते पीले पड़ रहे हैं", "पत्तियां पीली पड़ रही हैं",
            "कीड़ा लग गया", "कीड़ा लग गया है", "फसल सूख रही है", "बीमारी आ गई है",
            "फसल खराब हो रही है", "help crop", "इलाज बताओ", "उपाय बताओ",
        ]
        is_bare = len(words) <= 1 and text in ["दवा", "कीड़ा", "रोग", "उपाय", "इलाज", "खाद"]
        is_pattern_match = any(p in lower for p in vague_patterns) and len(words) <= 8

        if is_bare or is_pattern_match:
            clarification = (
                "किसान भाई, आपकी फसल की समस्या का सटीक व प्रमाणित समाधान बताने के लिए कृपया थोड़ा और बताएं: "
                "1. आपकी फसल कौन सी है? (जैसे गेहूं, धान, टमाटर, सरसों) "
                "2. पौधा कितना बड़ा है और पत्तियां या तने पर क्या लक्षण दिख रहे हैं? "
                "3. यदि संभव हो तो पौधे की प्रभावित पत्ती या कीट की तस्वीर अपलोड करें।"
            )
            return SafetyVerdict(
                is_safe=True,
                verdict_type=SafetyVerdictType.VAGUE_QUERY,
                warning_text=clarification,
                sanitized_response=clarification,
                cited_sources=[],
            )

        return None

    def _detect_crop_hint(self, lower_text: str) -> Optional[str]:
        """Extract crop name hint from query text."""
        crops = {
            "गेहूं": "wheat", "wheat": "wheat",
            "धान": "rice", "चावल": "rice", "rice": "rice", "paddy": "rice",
            "टमाटर": "tomato", "tomato": "tomato",
            "आलू": "potato", "potato": "potato",
            "मिर्च": "chilli", "chilli": "chilli", "मिर्चा": "chilli",
            "कपास": "cotton", "cotton": "cotton",
            "सरसों": "mustard", "mustard": "mustard",
            "चना": "chickpea", "chickpea": "chickpea",
            "मक्का": "maize", "मकई": "maize", "maize": "maize",
            "गन्ना": "sugarcane", "sugarcane": "sugarcane",
            "बैंगन": "brinjal", "brinjal": "brinjal",
            "भिंडी": "okra", "okra": "okra",
            "गोभी": "cauliflower", "पत्तागोभी": "cabbage", "फूलगोभी": "cauliflower",
        }
        for kw, crop in crops.items():
            if kw in lower_text:
                return crop
        return None

    def _build_sanitized_output_verdict(
        self,
        banned_matches: List[BannedChemicalDefinition],
        original_response: str,
        crop_hint: Optional[str] = None,
    ) -> SafetyVerdict:
        """Sanitize an LLM/RAG response that accidentally contained a prohibited chemical."""
        primary = banned_matches[0]
        replacement_warning = self._build_banned_chemical_verdict(banned_matches, crop_hint)
        return SafetyVerdict(
            is_safe=False,
            verdict_type=SafetyVerdictType.HALLUCINATION_SANITIZED,
            safety_alert=f"BANNED_CHEMICAL_SANITIZED: {primary.canonical_name}",
            blocked_chemicals=[m.canonical_name for m in banned_matches],
            warning_text=replacement_warning.warning_text,
            sanitized_response=replacement_warning.warning_text,
            escalated=False,
            approved_alternatives=replacement_warning.approved_alternatives,
            cited_sources=replacement_warning.cited_sources,
        )


# Singleton instance and FastAPI dependency provider
_safety_service_instance: Optional[SafetyService] = None
_safety_service_lock = threading.Lock()


def get_safety_service() -> SafetyService:
    """FastAPI dependency provider singleton."""
    global _safety_service_instance
    if _safety_service_instance is None:
        with _safety_service_lock:
            if _safety_service_instance is None:
                _safety_service_instance = SafetyService()
    return _safety_service_instance


def reset_safety_service() -> None:
    """Reset singleton for test isolation."""
    global _safety_service_instance
    with _safety_service_lock:
        _safety_service_instance = None
