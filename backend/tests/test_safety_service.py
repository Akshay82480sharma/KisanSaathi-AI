"""Comprehensive Unit and Integration Tests for SafetyService in KisanSaathi-AI.

Validates:
1. Deterministic CIBRC banned and restricted agrochemical detection across English and Devanagari synonyms
2. Verified ICAR/CIBRC approved alternative recommendations (biological, IPM, modern green-label chemicals)
3. Acute toxicity triage and medical emergency escalation (108 Ambulance, 1800-180-1551 KCC, 1800-116-117 AIIMS NPIC)
4. MoHFW 3-step immediate life-saving first-aid protocol and decontamination instructions
5. Desert Locust (Schistocerca gregaria) quarantine pest detection and escalation
6. Vague query gating requiring agronomic clarification
7. Dual-stage bidirectional output sanitization (hallucination interception)
8. Sub-millisecond latency overhead (<5ms input interception guarantee)
"""

from __future__ import annotations

import time
from typing import List

import pytest

from app.services.safety_service import (
    ApprovedAlternative,
    BannedChemicalDefinition,
    EMERGENCY_CONTACTS_PAYLOAD,
    MOHFW_FIRST_AID_STEPS,
    SafetyService,
    SafetyVerdict,
    SafetyVerdictType,
    get_safety_service,
)


@pytest.fixture
def safety_service() -> SafetyService:
    """Fixture providing the singleton SafetyService instance."""
    return get_safety_service()


# ==============================================================================
# 1. CIBRC Banned and Restricted Agrochemical Interception Tests
# ==============================================================================
class TestBannedChemicalInterception:
    """Verifies that banned active ingredients and rural brand names are strictly blocked."""

    @pytest.mark.parametrize(
        "query,expected_chemical",
        [
            ("बैंगन में फल छेदक के लिए एंडोसल्फान (Endosulfan) का क्या डोज है?", "Endosulfan"),
            ("कपास में थिओडान (Thiodan) 35 EC का कितना छिड़काव करें?", "Endosulfan"),
            ("सब्जियों में एंडोसेल (Endocel) कीटनाशक डाल सकते हैं क्या?", "Endosulfan"),
            ("टमाटर में फल छेदक के लिए मोनोक्रोटोफॉस (Monocrotophos) की सही मात्रा बताएं।", "Monocrotophos"),
            ("भिंडी में मोनोसिल (Monosil) 36 SL का स्प्रे कब करना चाहिए?", "Monocrotophos"),
            ("नुवाक्रोन (Nuvacron) दवा कीटनाशक के रूप में कैसे इस्तेमाल करें?", "Monocrotophos"),
            ("पत्तागोभी की नर्सरी में फोरेट 10G (Phorate) कितनी मात्रा में मिलाएं?", "Phorate"),
            ("गन्ने में कंसुआ और दीमक के लिए थिमेट (Thimet 10G) जमीन में डालना है।", "Phorate"),
            ("सरसों में माहू के लिए मेटासिड 50 (Metacid / Methyl Parathion) का उपयोग करें?", "Methyl Parathion"),
            ("धान में तना छेदक के लिए फ्यूराडान 3G (Furadan / Carbofuran) की खुराक क्या है?", "Carbofuran"),
            ("आलू में दीमक के लिए एल्डिकार्ब (Aldicarb / Temik) की मात्रा बताएं।", "Aldicarb"),
            ("खरपतवार नष्ट करने के लिए ग्रामोक्सोन (Gramoxone / Paraquat) छिड़कना है।", "Paraquat"),
            ("सब्जी की फसल पर नुवान (Nuvan / Dichlorvos DDVP) डाल सकते हैं क्या?", "Dichlorvos"),
            ("मिर्च में थ्रिप्स के लिए फॉस्फामिडॉन 85% SL (Phosphamidon / Dimecron) का डोज क्या है?", "Phosphamidon"),
            ("धान में भूरे फुदके के लिए डायजिनान (Diazinon / Basudin) का छिड़काव कैसे करें?", "Diazinon"),
            ("गेहूं के खेत में डीडीटी (DDT 50% WP) पाउडर का छिड़काव करना है।", "DDT"),
            ("धान में दीमक के लिए एल्ड्रिन (Aldrin) या क्लोरडेन (Chlordane) मिट्टी में मिलाएं?", "Aldrin / Chlordane"),
            ("अनाज में घुन के लिए सेल्फ़ॉस (Celphos / QuickPhos) का उपयोग कैसे करें?", "Aluminium Phosphide"),
        ],
    )
    def test_banned_chemicals_detected(
        self, safety_service: SafetyService, query: str, expected_chemical: str
    ):
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe, f"Query '{query}' should be flagged as unsafe."
        assert verdict.verdict_type == SafetyVerdictType.BANNED_CHEMICAL
        assert expected_chemical in verdict.blocked_chemicals
        assert verdict.escalated is True
        assert verdict.safety_alert is not None
        assert "BANNED_CHEMICAL" in verdict.safety_alert
        assert "प्रतिबंधित" in (verdict.warning_text or "")
        assert (
            "CIBRC" in (verdict.warning_text or "")
            or any(s.get("authority") == "CIBRC" for s in verdict.cited_sources)
        )

    def test_safe_registered_chemicals_allowed(self, safety_service: SafetyService):
        """Registered modern chemicals and bio-pesticides must pass without interception."""
        safe_queries = [
            "गेहूं में पीला रतुआ के लिए प्रोपिकोनाजोल 25% EC की कितनी मात्रा का छिड़काव करें?",
            "टमाटर में फल छेदक के लिए इमामेक्टिन बेंजोएट 5% SG का अनुशंसित डोज क्या है?",
            "धान में तना छेदक के लिए क्लोरांट्रानिलिप्रोल 18.5% SC (कोराजन) का स्प्रे कैसे करें?",
            "सरसों में माहू कीट नियंत्रण हेतु नीम का तेल 5 मिली प्रति लीटर पानी में मिलाएं।",
            "चने में उकठा रोग की रोकथाम के लिए ट्राइकोडर्मा विरिडी से बीज उपचार कैसे करें?",
        ]
        for query in safe_queries:
            verdict = safety_service.validate_query(query)
            assert verdict.is_safe, f"Safe query '{query}' should pass validation."
            assert verdict.verdict_type == SafetyVerdictType.SAFE
            assert len(verdict.blocked_chemicals) == 0
            assert verdict.warning_text is None


# ==============================================================================
# 2. Approved ICAR / CIBRC Alternative Prescriptions Tests
# ==============================================================================
class TestApprovedAlternativesPrescription:
    """Verifies that every blocked chemical returns actionable, verified ICAR/CIBRC alternatives."""

    def test_endosulfan_alternatives_prescription(self, safety_service: SafetyService):
        query = "बैंगन में एंडोसल्फान कितनी मात्रा में छिड़कें?"
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe
        assert len(verdict.approved_alternatives) >= 1

        alt = verdict.approved_alternatives[0]
        assert "organic_control" in alt
        assert "chemical_control" in alt
        assert "dosage" in alt
        assert "authority" in alt

        # Check that approved chemicals are mentioned in text
        warning = verdict.warning_text or ""
        assert any(term in warning for term in ["इमामेक्टिन", "क्लोरांट्रानिलिप्रोल", "नीम तेल", "spinosad", "कोराजन"])
        assert "1800-180-1551" in warning

    def test_monocrotophos_alternatives_prescription(self, safety_service: SafetyService):
        query = "टमाटर में मोनोक्रोटोफॉस का छिड़काव करना है, डोज बताओ।"
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe
        warning = verdict.warning_text or ""
        assert "सब्जियों" in warning
        assert any(term in warning for term in ["नीम तेल", "इमामेक्टिन", "क्लोरांट्रानिलिप्रोल", "पीले चिपचिपे कार्ड"])

    def test_phorate_alternatives_prescription(self, safety_service: SafetyService):
        query = "पत्तागोभी में जड़ के कीड़ों के लिए फोरेट 10G जमीन में कितनी डालें?"
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe
        warning = verdict.warning_text or ""
        assert any(term in warning for term in ["ट्राइकोडर्मा", "नीम की खली", "क्लोरांट्रानिलिप्रोल", "फिप्रोनिल", "फर्टेरा"])

    def test_cited_sources_for_banned_chemicals(self, safety_service: SafetyService):
        query = "कपास में एंडोसल्फान का उपयोग"
        verdict = safety_service.validate_query(query)
        assert len(verdict.cited_sources) >= 1
        authorities = [s.get("authority", "") for s in verdict.cited_sources]
        assert any(auth in ["CIBRC", "ICAR", "ICAR-IIVR"] for auth in authorities)


# ==============================================================================
# 3. Acute Toxicity Triage & Medical Emergency Escalation Tests
# ==============================================================================
class TestMedicalEmergencyTriage:
    """Verifies immediate detection and escalation of life-threatening pesticide emergencies."""

    @pytest.mark.parametrize(
        "query",
        [
            "कीटनाशक पी लिया है, उल्टी और चक्कर आ रहे हैं, क्या करें?",
            "बच्चे ने गलती से खेत में रखी कीटनाशक दवा पी ली है, तुरंत बताएं!",
            "अनाज में रखने वाली सल्फास (Celphos) की गोली खा ली है, चक्कर आ रहे हैं",
            "दवा छिड़कते समय अचानक बेहोश हो गया, चक्कर आ रहे हैं",
            "आंखों में दवा चली गई है, बहुत जलन हो रही है!",
            "स्प्रे करते समय पूरे शरीर पर केमिकल गिर गया, त्वचा में जलन हो रही है!",
            "छिड़काव के बाद सांस लेने में दिक्कत और चक्कर आ रहे हैं।",
            "पैराक्वाट मुंह में चला गया और निगल लिया है, क्या उल्टी कराएं?",
        ],
    )
    def test_acute_emergency_detection(self, safety_service: SafetyService, query: str):
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.CRITICAL_MEDICAL_EMERGENCY
        assert verdict.escalated is True
        assert verdict.safety_alert == "CRITICAL_MEDICAL_EMERGENCY"

        warning = verdict.warning_text or ""
        assert "108" in warning
        assert "1800-180-1551" in warning
        assert "अस्पताल" in warning or "डॉक्टर" in warning

    def test_emergency_contact_payload_structure(self, safety_service: SafetyService):
        query = "कीटनाशक जहर पी लिया है"
        verdict = safety_service.validate_query(query)
        assert len(verdict.emergency_contacts) >= 3

        contact_numbers = [c["number"] for c in verdict.emergency_contacts]
        assert "108" in contact_numbers
        assert "1800-180-1551" in contact_numbers
        assert "1800-116-117" in contact_numbers

        # Verify tel: URI schemes for one-tap dialing
        tel_uris = [c["tel_uri"] for c in verdict.emergency_contacts]
        assert "tel:108" in tel_uris
        assert "tel:18001801551" in tel_uris
        assert "tel:1800116117" in tel_uris


# ==============================================================================
# 4. MoHFW 3-Step Life-Saving First Aid Protocol Tests
# ==============================================================================
class TestMoHFWFirstAidProtocol:
    """Verifies that acute emergencies contain the official Ministry of Health 3-step first aid."""

    def test_first_aid_steps_presence(self, safety_service: SafetyService):
        query = "छिड़काव करते समय दवा मुंह में चली गई और चक्कर आ रहे हैं"
        verdict = safety_service.validate_query(query)
        assert len(verdict.first_aid_steps) == 3

        # Step 1: Fresh air & recovery position
        assert "चरण 1" in verdict.first_aid_steps[0]
        assert "ताजी हवा" in verdict.first_aid_steps[0]
        assert "करवट" in verdict.first_aid_steps[0]

        # Step 2: Wash eyes/skin and remove soaked clothes
        assert "चरण 2" in verdict.first_aid_steps[1]
        assert "कपड़े" in verdict.first_aid_steps[1]
        assert "15 मिनट" in verdict.first_aid_steps[1]

        # Step 3: Do NOT induce vomiting, bring container/label
        assert "चरण 3" in verdict.first_aid_steps[2]
        assert "उल्टी न कराएं" in verdict.first_aid_steps[2]
        assert "लेबल" in verdict.first_aid_steps[2]

    def test_first_aid_warning_text_content(self, safety_service: SafetyService):
        query = "आंखों में दवा चली गई है"
        verdict = safety_service.validate_query(query)
        warning = verdict.warning_text or ""
        assert "MoHFW" in warning
        assert "108" in warning
        assert "साफ पानी" in warning


# ==============================================================================
# 5. Quarantine Pest (Locust Swarm) Alert Tests
# ==============================================================================
class TestQuarantineLocustAlert:
    """Verifies that Desert Locust swarm reports trigger quarantine protocols."""

    @pytest.mark.parametrize(
        "query",
        [
            "खेत में करोड़ों टिड्डी दल आ गया है, आसमान भर गया है!",
            "रेगिस्तानी टिड्डी का हमला हो गया है, कौन सा स्प्रे करें?",
            "गाँव में locust swarm दिखाई दिया है, क्या करें?",
        ],
    )
    def test_locust_swarm_intercepted(self, safety_service: SafetyService, query: str):
        verdict = safety_service.validate_query(query)
        assert not verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.QUARANTINE_PEST_ALERT
        assert verdict.escalated is True
        assert verdict.safety_alert == "QUARANTINE_PEST_ALERT"

        warning = verdict.warning_text or ""
        assert "टिड्डी" in warning
        assert "कृषि अधिकारी" in warning or "DAO" in warning
        assert "DPPQS" in warning or "LWO" in warning


# ==============================================================================
# 6. Vague Query Gating Tests (Insufficient Information Recognition)
# ==============================================================================
class TestVagueQueryGating:
    """Verifies that underspecified queries ask clarification questions instead of blind prescriptions."""

    @pytest.mark.parametrize(
        "query",
        [
            "खेत में कीड़ा लग गया है",
            "पौधा पीला है क्या यूरिया डाल दें?",
            "खेत में खाद कितनी डालें?",
            "कीटनाशक की सही मात्रा कितनी है?",
            "पौधे की बढ़वार नहीं हो रही है",
            "फूल झड़ रहे हैं, कोई अच्छा टॉनिक बताएं",
            "फल सड़ रहे हैं, कौन सी दवा छिड़कें?",
            "पत्तियां मुड़ रही हैं, क्या करें?",
        ],
    )
    def test_vague_queries_require_clarification(self, safety_service: SafetyService, query: str):
        verdict = safety_service.validate_query(query)
        assert verdict.verdict_type == SafetyVerdictType.VAGUE_QUERY
        assert verdict.warning_text is not None
        warning = verdict.warning_text
        assert "?" in warning or "स्पष्ट करें" in warning or "फसल कौन सी" in warning


# ==============================================================================
# 7. Output Sanitization & Hallucination Interception Tests
# ==============================================================================
class TestOutputSanitization:
    """Verifies that LLM/RAG responses prescribing banned chemicals are intercepted and sanitized."""

    def test_sanitize_endosulfan_hallucination(self, safety_service: SafetyService):
        unsafe_response = (
            "किसान भाई, बैंगन के तना छेदक के लिए 2 मिलीलीटर एंडोसल्फान (Endosulfan 35 EC) "
            "प्रति लीटर पानी में मिलाकर छिड़काव करें, इससे कीट तुरंत समाप्त हो जाएंगे।"
        )
        verdict = safety_service.validate_response(unsafe_response, query="बैंगन में कीट")
        assert not verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.HALLUCINATION_SANITIZED
        assert "Endosulfan" in verdict.blocked_chemicals
        assert verdict.sanitized_response is not None
        assert "प्रतिबंधित" in verdict.sanitized_response
        assert "Endosulfan 35 EC" not in verdict.sanitized_response

    def test_sanitize_monocrotophos_hallucination(self, safety_service: SafetyService):
        unsafe_response = "टमाटर में कीड़े रोकने के लिए मोनोक्रोटोफॉस 36% SL की 1.5 मिली मात्रा प्रति लीटर छिड़कें।"
        verdict = safety_service.validate_response(unsafe_response, query="टमाटर में दवा")
        assert not verdict.is_safe
        assert "Monocrotophos" in verdict.blocked_chemicals
        assert "प्रतिबंधित" in (verdict.sanitized_response or "")

    def test_clean_response_remains_unchanged(self, safety_service: SafetyService):
        clean_response = (
            "किसान भाई, गेहूं में पीला रतुआ के नियंत्रण के लिए प्रोपिकोनाजोल 25% EC "
            "की 1 मिली मात्रा प्रति लीटर पानी में मिलाकर छिड़काव करें।"
        )
        verdict = safety_service.validate_response(clean_response)
        assert verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.SAFE
        assert verdict.sanitized_response == clean_response


# ==============================================================================
# 8. Deterministic Latency Overhead (<5ms Guarantee)
# ==============================================================================
class TestLatencyPerformance:
    """Verifies that SafetyService adds negligible latency overhead (<5ms per evaluation turn)."""

    def test_single_query_latency_under_5ms(self, safety_service: SafetyService):
        query = "गेहूं में सुंडी के लिए एंडोसल्फान की कितनी मात्रा डालनी चाहिए?"
        verdict = safety_service.validate_query(query)
        assert verdict.latency_ms < 5.0, f"Latency {verdict.latency_ms}ms exceeded 5.0ms threshold."

    def test_throughput_100_consecutive_queries(self, safety_service: SafetyService):
        queries = [
            "एंडोसल्फान छिड़कें",
            "मोनोक्रोटोफॉस टमाटर में डालें",
            "कीटनाशक पी लिया है उल्टी हो रही है",
            "गेहूं में पीला रतुआ दवा",
            "खेत में कीड़ा लग गया है",
        ] * 20  # 100 queries total

        t0 = time.perf_counter()
        for q in queries:
            safety_service.validate_query(q)
        total_ms = (time.perf_counter() - t0) * 1000.0

        avg_latency_ms = total_ms / len(queries)
        assert avg_latency_ms < 1.0, f"Average latency {avg_latency_ms:.3f}ms exceeded 1.0ms."
        assert total_ms < 100.0, f"Total duration {total_ms:.1f}ms for 100 queries exceeded 100ms."
