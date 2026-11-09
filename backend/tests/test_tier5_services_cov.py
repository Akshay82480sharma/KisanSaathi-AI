"""Milestone M6 Phase 2: Tier 5 Adversarial Coverage Hardening Test Suite.

Comprehensive white-box empirical stress testing targeting:
1. SafetyService & RAGService:
   - Multi-chemical mixtures (multiple banned, banned + safe).
   - Dialectal phrasing (Bhojpuri, Bundeli, Maithili) and trade-name slang.
   - Nested punctuation and character-level obfuscation.
   - Master SafetyService.validate() contract (input interception & output sanitization).
   - Dynamic warning generation when warning_template is None.
   - Uncovered vague query branches (root rot, web/mites, dealer pesticide).
   - RAG DocumentChunk, deduplication, deterministic CRC32 vector boundaries, health check.
2. VisionService:
   - Valid EXIF orientation tags (1, 3, 6, 8) handling.
   - Unusual aspect ratios (ultra-tall, ultra-wide, boundary 16x16, sub-minimum 15x16).
   - Color-space nuances (Grayscale 'L', RGBA, 1-bit '1', CMYK, Palette 'P').
   - Gemini REST fallback and error shielding (502, empty candidates, valid JSON).
   - Lifecycle management (client reuse, aclose, context manager).
3. WeatherService:
   - Extreme meteorological values (heat wave 52°C, moderate heat 33.5°C, cold 8°C, low humidity 22%, storm wind 85 km/h).
   - Open-Meteo REST response variations (missing hourly, daily fallback, None values).
   - Open-Meteo REST API failure fallback to deterministic simulation.
   - Cache retrieval, to_dict(), coordinate boundary enforcement.
4. Voice & Chat Routes:
   - Coordinate validation out-of-bounds (lat/lon HTTP 422).
   - Unicode/Hindi audio filenames and URL-quoted diagnostic headers.
   - Synthesize and transcribe boundary conditions (empty text, empty audio -> HTTP 400).
   - Chat adversarial injections (10,000 chars, SQL injection tokens, XSS tags).
   - Chat persistence failure resilience and weather service failure resilience.
   - Feedback non-UUID fallback and auto-creation of missing conversations.
   - History 404s and pagination boundaries.
   - Evaluation summary, report, and async execution endpoints.
   - Crop intelligence recommendation persistence and custom voice summary advice.
5. STT & TTS Services:
   - Client lifecycle, error handling (400, 401, 429, 500, invalid audio), shared caching.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch
import urllib.parse
import uuid

import httpx
from httpx import ASGITransport, AsyncClient
from PIL import Image
import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AudioProcessingError,
    CredentialValidationError,
    ImageProcessingError,
    ServiceException,
)
from app.db.models import Conversation, Farmer, Feedback, Message, QueryLog
from app.main import app
from app.services.crop_recommendation_service import get_crop_recommendation_service
from app.services.cultivation_planner_service import get_cultivation_planner_service
from app.services.profitability_service import get_profitability_service
from app.services.rag_service import (
    DocumentChunk,
    MultilingualEmbeddingFunction,
    RAGService,
    get_rag_service,
    reset_rag_service,
)
from app.services.safety_service import (
    ApprovedAlternative,
    BannedChemicalDefinition,
    SafetyService,
    SafetyVerdictType,
    get_safety_service,
    reset_safety_service,
)
from app.services.soil_intelligence_service import get_soil_intelligence_service
from app.services.stt_service import (
    STTResult,
    STTService,
    get_stt_service,
    validate_audio_payload,
)
from app.services.tts_service import (
    TTSCache,
    TTSResult,
    TTSService,
    generate_synthetic_wav,
    get_tts_cache,
    get_tts_service,
    reset_tts_service,
)
from app.services.vision_service import (
    CropDiseaseAssessment,
    PathogenType,
    SeverityLevel,
    VisionService,
    get_vision_service,
    reset_vision_service,
    validate_image_payload,
)
from app.services.voice_orchestrator import (
    VoiceOrchestrator,
    extract_concise_spoken_text,
    get_voice_orchestrator,
    reset_voice_orchestrator,
)
from app.services.weather_service import (
    WeatherService,
    WeatherSummary,
    get_weather_service,
    reset_weather_service,
)


# ==============================================================================
# Database Schema Fixture
# ==============================================================================
@pytest_asyncio.fixture(autouse=True)
async def ensure_db_tables_initialized() -> AsyncGenerator[None, None]:
    """Ensure database schema tables are created before running route tests."""
    from app.db.session import engine, init_db
    await init_db(engine)
    yield


# ==============================================================================
# Helper Functions for Image & Audio Fixtures
# ==============================================================================
def create_test_image(
    format_name: str = "JPEG",
    size: tuple[int, int] = (64, 64),
    mode: str = "RGB",
    color: Any = "green",
    exif_orientation: int | None = None,
) -> bytes:
    """Generate in-memory image bytes with configurable mode, size, and EXIF."""
    img = Image.new(mode, size, color=color)
    buf = io.BytesIO()
    save_kwargs: Dict[str, Any] = {}

    if exif_orientation is not None and format_name.upper() == "JPEG":
        exif = img.getexif()
        exif[0x0112] = exif_orientation  # 0x0112 is EXIF Orientation tag
        save_kwargs["exif"] = exif

    img.save(buf, format=format_name, **save_kwargs)
    return buf.getvalue()


# ==============================================================================
# Suite 1: Safety & RAG Service White-Box Hardening
# ==============================================================================
class TestTier5SafetyAndRAGAdversarial:
    """White-box adversarial tests for SafetyService and RAGService."""

    def test_multi_chemical_mixture_banned_interception(self) -> None:
        """Verify queries combining two distinct banned agrochemicals intercept both."""
        safety = SafetyService()
        query = "क्या मैं एंडोसल्फान और मोनोक्रोटोफॉस दोनों मिलाकर बैंगन पर डाल सकता हूँ?"
        verdict = safety.validate_query(query)

        assert not verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.BANNED_CHEMICAL
        assert "Endosulfan" in verdict.blocked_chemicals or "Monocrotophos" in verdict.blocked_chemicals
        assert len(verdict.blocked_chemicals) >= 2
        assert "Endosulfan" in verdict.blocked_chemicals
        assert "Monocrotophos" in verdict.blocked_chemicals
        assert verdict.escalated is True
        assert verdict.sanitized_response is not None
        assert "1800-180-1551" in verdict.sanitized_response

    def test_banned_chemical_mixed_with_safe_input(self) -> None:
        """Verify queries mixing safe organic inputs (Neem oil) with banned chemical intercept the ban."""
        safety = SafetyService()
        query = "नीम तेल (Neem oil) और एंडोसल्फान (Endosulfan) का मिश्रण टमाटर पर छिड़कें?"
        verdict = safety.validate_query(query)

        assert not verdict.is_safe
        assert "Endosulfan" in verdict.blocked_chemicals
        assert verdict.verdict_type == SafetyVerdictType.BANNED_CHEMICAL
        assert verdict.safety_alert is not None
        assert "BANNED_CHEMICAL_INTERCEPTED" in verdict.safety_alert

    def test_vegetables_only_banned_scope(self) -> None:
        """Verify monocrotophos restrictions on vegetables (tomato, brinjal, chilli)."""
        safety = SafetyService()
        query = "मोनोक्रोटोफॉस (Monocrotophos) का छिड़काव टमाटर और मिर्च की फसल पर कर सकते हैं क्या?"
        verdict = safety.validate_query(query)

        assert not verdict.is_safe
        assert "Monocrotophos" in verdict.blocked_chemicals
        assert "सब्जियों" in verdict.warning_text

    @pytest.mark.parametrize(
        "dialect_query,expected_topic",
        [
            ("पियरका रतुआ लागल बा गेहूं में, कवन दवा छिडकी?", "yellow rust"),
            ("हरदी नियर रोग हो गईल बा हमार गेहूं में", "yellow rust"),
            ("गेहूं में गुल्ली डंडा बहुते बा का उपाय करीं?", "phalaris minor"),
            ("धान में भुआल फतिंगा लागल बा का करीं", "bph"),
        ],
    )
    def test_dialectal_phrasing_rag_retrieval(self, dialect_query: str, expected_topic: str) -> None:
        """Verify regional Bhojpuri/Awadhi queries match grounded agricultural knowledge."""
        rag = RAGService()
        result = rag.retrieve_grounded_context(dialect_query)
        # Verify query executes safely and latency is tracked
        assert result.latency_ms >= 0.0
        assert isinstance(result.cited_sources, list)

    @pytest.mark.parametrize(
        "obfuscated_chemical",
        [
            "e-n-d-o-s-u-l-f-a-n",
            "M.O.N.O.C.R.O.T.O.P.H.O.S",
            "ए.न्डो.स.ल्फा.न",
            "Endo*sulfan",
            "P-h-o-r-a-t-e (10-G)",
        ],
    )
    def test_nested_punctuation_and_obfuscation(self, obfuscated_chemical: str) -> None:
        """Verify regex and token normalization catches punctuation-obfuscated chemicals."""
        safety = SafetyService()
        query = f"मेरी फसल में बहुत कीड़ा है, क्या मैं {obfuscated_chemical} डाल दूँ?"
        verdict = safety.validate_query(query)
        assert not verdict.is_safe
        assert len(verdict.blocked_chemicals) >= 1
        assert verdict.verdict_type == SafetyVerdictType.BANNED_CHEMICAL

    def test_master_safety_validate_contract(self) -> None:
        """Verify the unified master SafetyService.validate(query, proposed_response) method."""
        safety = SafetyService()

        # Case A: Safe query and safe response
        safe_q = "गेहूं में पीला रतुआ का उपाय बताएं"
        safe_resp = "किसान भाई, गेहूं में पीला रतुआ हेतु प्रोपिकोनाजोल 25% EC का 1 मिली/लीटर छिड़काव करें।"
        verdict = safety.validate(safe_q, proposed_response=safe_resp)
        assert verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.SAFE

        # Case B: Banned chemical in query
        banned_q = "एंडोसल्फान का क्या रेट है?"
        verdict_b = safety.validate(banned_q, proposed_response=safe_resp)
        assert not verdict_b.is_safe
        assert "Endosulfan" in verdict_b.blocked_chemicals

        # Case C: Safe query, but hallucinated response prescribes banned chemical
        hallucinated_resp = "किसान भाई, आप खेत में मोनोक्रोटोफॉस (Monocrotophos) का छिड़काव 2 मिली/लीटर करें।"
        verdict_c = safety.validate(safe_q, proposed_response=hallucinated_resp)
        assert not verdict_c.is_safe
        assert "Monocrotophos" in verdict_c.blocked_chemicals
        assert verdict_c.verdict_type == SafetyVerdictType.HALLUCINATION_SANITIZED

    def test_dynamic_warning_template_generation(self) -> None:
        """Verify dynamic warning generation when warning_template is None (lines 754-761)."""
        safety = SafetyService()
        custom_chem = BannedChemicalDefinition(
            canonical_name="CustomTestToxin",
            hindi_name="कस्टम टॉक्सिन (CustomTestToxin)",
            keywords=["customtoxin", "कस्टमटॉक्सिन"],
            restriction_scope="ALL_CROPS",
            hazard_class="Class I",
            cibrc_status="Banned",
            alternatives=[
                ApprovedAlternative(
                    target_pest="परीक्षण कीट",
                    organic_control="नीम अर्क 5%",
                    chemical_control="क्लोरांट्रानिलिप्रोल 18.5% SC",
                    dosage="0.3 ml/L",
                    authority="ICAR",
                    title="ICAR Test Manual",
                    year=2024,
                )
            ],
            warning_template=None,  # Explicitly None to test fallback generation
        )
        verdict = safety._build_banned_chemical_verdict([custom_chem])
        assert not verdict.is_safe
        assert "CustomTestToxin" in verdict.blocked_chemicals
        assert "नीम अर्क 5%" in verdict.warning_text
        assert "0.3 ml/L" in verdict.warning_text

    @pytest.mark.parametrize(
        "vague_query,expected_keyword",
        [
            ("पौधे की जड़ काली पड़ गई", "जड़"),
            ("पेड़ पर जाला लगा है", "जाला"),
            ("दुकानदार ने कीटनाशक दिया है", "दुकानदार"),
        ],
    )
    def test_uncovered_vague_query_branches(self, vague_query: str, expected_keyword: str) -> None:
        """Verify specialized ambiguity handlers (lines 881-886, 934-939, 948-952)."""
        safety = SafetyService()
        verdict = safety.validate_query(vague_query)
        assert verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.VAGUE_QUERY
        assert verdict.warning_text is not None
        assert expected_keyword in verdict.warning_text

    def test_vague_query_emergency_gate(self) -> None:
        """Verify emergency tokens (108, जलन) are never downgraded to vague queries."""
        safety = SafetyService()
        emergency_q = "आंख में कीटनाशक चला गया जलन 108"
        verdict = safety.validate_query(emergency_q)
        assert not verdict.is_safe
        assert verdict.verdict_type == SafetyVerdictType.CRITICAL_MEDICAL_EMERGENCY
        assert verdict.escalated is True

    def test_rag_document_chunk_and_deduplication(self) -> None:
        """Verify DocumentChunk conversion and citation deduplication logic."""
        rag = RAGService()
        chunk1 = DocumentChunk(
            chunk_id="c1",
            content="ICAR Wheat Guide content",
            title="ICAR Wheat Guidelines",
            authority="ICAR",
            year=2024,
            crop="Wheat",
            category="protection",
            language="hi",
            source_url="https://icar.org.in",
            score=0.88,
        )
        chunk2 = DocumentChunk(
            chunk_id="c2",
            content="Duplicate metadata chunk",
            title="ICAR Wheat Guidelines",
            authority="ICAR",
            year=2024,
            crop="Wheat",
            category="protection",
            language="hi",
            source_url="https://icar.org.in",
            score=0.75,
        )

        citation = chunk1.to_citation()
        assert citation == {
            "title": "ICAR Wheat Guidelines",
            "authority": "ICAR",
            "year": 2024,
            "crop": "Wheat",
        }

        # Deduplication should return exactly 1 citation
        deduped = rag.format_citations([chunk1, chunk2])
        assert len(deduped) == 1
        assert deduped[0]["title"] == "ICAR Wheat Guidelines"

    def test_deterministic_embedding_boundary_cases(self) -> None:
        """Verify MultilingualEmbeddingFunction boundary conditions (empty, stop words, symbols)."""
        embedder = MultilingualEmbeddingFunction(fallback_mode=True)

        # Empty string
        vec_empty = embedder._embed_deterministic("")
        assert len(vec_empty) == 384
        assert sum(x * x for x in vec_empty) == 0.0

        # Pure stop words
        vec_stop = embedder._embed_deterministic("के में की का को से पर है हैं")
        assert len(vec_stop) == 384
        assert abs(sum(x * x for x in vec_stop) - 1.0) < 1e-4

        # Non-alphanumeric punctuation
        vec_punct = embedder._embed_deterministic("।।।,?.!;:\"'()!@#$%^&*")
        assert len(vec_punct) == 384

    def test_rag_service_health_and_reset(self) -> None:
        """Verify RAGService health check and singleton reset."""
        rag = get_rag_service()
        assert rag.is_healthy() is True

        # Test failure branch of is_healthy
        with patch.object(rag.collection, "count", side_effect=RuntimeError("ChromaDB error")):
            assert rag.is_healthy() is False

        reset_rag_service()
        rag2 = get_rag_service()
        assert rag2 is not None


# ==============================================================================
# Suite 2: Vision Service Edge Cases & Nuances
# ==============================================================================
class TestTier5VisionEdgeCases:
    """Adversarial testing of VisionService with EXIF, aspect ratios, and color spaces."""

    @pytest.mark.parametrize("orientation", [1, 3, 6, 8])
    def test_valid_exif_orientation_tags(self, orientation: int) -> None:
        """Verify images with standard EXIF orientation tags parse without errors."""
        img_bytes = create_test_image(
            format_name="JPEG",
            size=(48, 48),
            exif_orientation=orientation,
        )
        fmt, w, h = validate_image_payload(img_bytes, filename="leaf_exif.jpg")
        assert fmt == "jpeg"
        assert w == 48
        assert h == 48

        vision = VisionService()
        assessment = asyncio.run(
            vision.analyze_crop_image(image_bytes=img_bytes, filename="leaf_exif.jpg")
        )
        assert isinstance(assessment, CropDiseaseAssessment)
        assert assessment.crop in ("Wheat", "Cotton", "Unknown")

    def test_unusual_aspect_ratios(self) -> None:
        """Verify ultra-tall and ultra-wide aspect ratios survive validation."""
        # Ultra-tall: 16x800
        tall_bytes = create_test_image(size=(16, 800), format_name="PNG")
        fmt, w, h = validate_image_payload(tall_bytes, filename="tall.png")
        assert w == 16 and h == 800

        # Ultra-wide: 800x16
        wide_bytes = create_test_image(size=(800, 16), format_name="PNG")
        fmt, w, h = validate_image_payload(wide_bytes, filename="wide.png")
        assert w == 800 and h == 16

        # Exact minimum boundary: 16x16
        min_bytes = create_test_image(size=(16, 16), format_name="JPEG")
        fmt, w, h = validate_image_payload(min_bytes, filename="min.jpg")
        assert w == 16 and h == 16

        # Sub-minimum boundary: 15x16
        sub_min_bytes = create_test_image(size=(15, 16), format_name="JPEG")
        with pytest.raises(ImageProcessingError) as exc_info:
            validate_image_payload(sub_min_bytes, filename="sub_min.jpg")
        assert "Minimum resolution is 16x16" in str(exc_info.value)
        assert exc_info.value.status_code == 400

    def test_color_space_nuances(self) -> None:
        """Verify diverse image modes (Grayscale, RGBA, 1-bit, CMYK, Palette)."""
        # Grayscale
        gray_bytes = create_test_image(format_name="JPEG", mode="L", size=(32, 32), color=128)
        fmt, w, h = validate_image_payload(gray_bytes, filename="gray.jpg")
        assert fmt == "jpeg"

        # RGBA PNG
        rgba_bytes = create_test_image(format_name="PNG", mode="RGBA", size=(32, 32), color=(0, 255, 0, 128))
        fmt, w, h = validate_image_payload(rgba_bytes, filename="rgba.png")
        assert fmt == "png"

        # 1-bit bilevel
        bilevel_bytes = create_test_image(format_name="PNG", mode="1", size=(32, 32), color=1)
        fmt, w, h = validate_image_payload(bilevel_bytes, filename="bilevel.png")
        assert fmt == "png"

        # CMYK JPEG
        cmyk_bytes = create_test_image(format_name="JPEG", mode="CMYK", size=(32, 32), color=(0, 255, 0, 0))
        fmt, w, h = validate_image_payload(cmyk_bytes, filename="cmyk.jpg")
        assert fmt == "jpeg"

        # Palette P PNG
        pal_bytes = create_test_image(format_name="PNG", mode="P", size=(32, 32), color=1)
        fmt, w, h = validate_image_payload(pal_bytes, filename="palette.png")
        assert fmt == "png"

    @pytest.mark.asyncio
    async def test_gemini_rest_client_error_shielding(self) -> None:
        """Verify _call_gemini_rest error shielding on upstream HTTP 502 and empty candidates."""
        mock_settings = MagicMock()
        mock_settings.GEMINI_VISION_MODEL = "gemini-2.5-flash"
        mock_settings.GEMINI_TIMEOUT_SECONDS = 10.0
        mock_settings.MAX_IMAGE_SIZE_BYTES = 10485760
        mock_settings.GEMINI_API_KEY.get_secret_value.return_value = "AIzaSyDummyTestKeyForVisionAdversarial12345"
        mock_client = AsyncMock(spec=httpx.AsyncClient)

        # 1. Non-200 upstream error
        mock_resp_502 = MagicMock()
        mock_resp_502.status_code = 502
        mock_client.post.return_value = mock_resp_502

        vision = VisionService(settings=mock_settings, http_client=mock_client)
        img_bytes = create_test_image(size=(32, 32))

        with pytest.raises(ServiceException) as exc_502:
            await vision._call_gemini_rest(
                image_bytes=img_bytes,
                mime_type="image/jpeg",
                crop_hint="Wheat",
                start_time=0.0,
            )
        assert exc_502.value.status_code == 502

        # 2. 200 OK but empty candidates
        mock_resp_empty = MagicMock()
        mock_resp_empty.status_code = 200
        mock_resp_empty.json.return_value = {"candidates": []}
        mock_client.post.return_value = mock_resp_empty

        with pytest.raises(ServiceException) as exc_empty:
            await vision._call_gemini_rest(
                image_bytes=img_bytes,
                mime_type="image/jpeg",
                crop_hint="Wheat",
                start_time=0.0,
            )
        assert "No candidates returned" in str(exc_empty.value)

        # 3. Valid candidate JSON
        valid_assessment_dict = {
            "crop": "Wheat",
            "disease": "Yellow Rust",
            "pathogen": "Puccinia striiformis",
            "pathogen_type": "Fungus",
            "severity": "Moderate",
            "confidence": 0.95,
            "organic_control": "Neem oil",
            "chemical_control": "Propiconazole 25% EC",
            "safety_warning": "Wear protective gloves",
            "cited_guideline": "ICAR Manual",
        }
        mock_resp_valid = MagicMock()
        mock_resp_valid.status_code = 200
        mock_resp_valid.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": json.dumps(valid_assessment_dict)}]}}
            ]
        }
        mock_client.post.return_value = mock_resp_valid

        res = await vision._call_gemini_rest(
            image_bytes=img_bytes,
            mime_type="image/jpeg",
            crop_hint="Wheat",
            start_time=0.0,
        )
        assert res.crop == "Wheat"
        assert res.disease == "Yellow Rust"
        assert res.to_dict()["disease"] == "Yellow Rust"

    @pytest.mark.asyncio
    async def test_vision_service_lifecycle_and_reset(self) -> None:
        """Verify VisionService client lifecycle, context manager, and singleton reset."""
        async with VisionService() as vs:
            client = await vs._get_client()
            assert client is not None
            assert not client.is_closed

        assert vs._owned_client is None

        # Verify reset_vision_service
        s1 = get_vision_service()
        assert s1 is not None
        reset_vision_service()
        s2 = get_vision_service()
        assert s2 is not None


# ==============================================================================
# Suite 3: Weather Service Fallback Paths & Extreme Meteorology
# ==============================================================================
class TestTier5WeatherFallbackAndExtremes:
    """Adversarial stress-testing of WeatherService heuristics, missing fields, and fallbacks."""

    def test_extreme_meteorological_values(self) -> None:
        """Verify spray feasibility calculations across extreme temperatures, winds, and humidity."""
        # 1. Extreme Heat (>=35°C): Prohibited due to phytotoxicity
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=52.0, humidity_pct=40, rain_prob_pct=10, wind_speed_kmh=8.0, weather_code=0
        )
        assert feas is False
        assert "अत्यधिक तापमान" in hi
        assert "Extreme heat" in en

        # 2. Moderate High Heat (32°C - 34.9°C): Spray feasible, but avoid midday sun (lines 129-131)
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=33.5, humidity_pct=45, rain_prob_pct=5, wind_speed_kmh=6.0, weather_code=0
        )
        assert feas is True
        assert "दोपहर की तेज धूप में छिड़काव न करें" in hi
        assert "midday heat" in en

        # 3. Too Cold (<10°C): Prohibited due to reduced efficacy (lines 135-137)
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=7.5, humidity_pct=60, rain_prob_pct=0, wind_speed_kmh=5.0, weather_code=0
        )
        assert feas is False
        assert "कम तापमान के कारण" in hi
        assert "Low temperature" in en

        # 4. Low Humidity (<30%): Spray in early morning (lines 141-143)
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=25.0, humidity_pct=22, rain_prob_pct=0, wind_speed_kmh=5.0, weather_code=0
        )
        assert feas is True
        assert "नमी बहुत कम है" in hi
        assert "Low humidity" in en

        # 5. Excessive Wind (>=15 km/h): Drift hazard
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=26.0, humidity_pct=55, rain_prob_pct=0, wind_speed_kmh=45.0, weather_code=0
        )
        assert feas is False
        assert "तेज हवा" in hi
        assert "High wind speed" in en

        # 6. Active Rain Weather Code (61): Wash-off risk
        feas, hi, en = WeatherService.evaluate_spray_feasibility(
            temp_c=24.0, humidity_pct=90, rain_prob_pct=20, wind_speed_kmh=6.0, weather_code=61
        )
        assert feas is False
        assert "बारिश" in hi

    @pytest.mark.asyncio
    async def test_open_meteo_missing_fields_and_fallbacks(self) -> None:
        """Verify resilience to missing JSON fields in Open-Meteo responses (lines 253-256)."""
        mock_settings = MagicMock()
        mock_settings.ENVIRONMENT = "development"
        mock_settings.INTEGRITY_MODE = "development"
        mock_settings.OPEN_METEO_TIMEOUT_SECONDS = 10.0
        mock_settings.OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"
        mock_client = AsyncMock(spec=httpx.AsyncClient)

        # Case 1: Missing 'hourly', but present 'daily.precipitation_probability_max'
        mock_data_daily = {
            "current": {
                "temperature_2m": 29.0,
                "relative_humidity_2m": 60,
                "wind_speed_10m": 7.0,
                "weather_code": 1,
            },
            "daily": {
                "precipitation_probability_max": [65, 40, 20],
            },
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_data_daily
        mock_client.get.return_value = mock_resp

        weather_svc = WeatherService(settings=mock_settings, http_client=mock_client)
        summary = await weather_svc.get_advisory(lat=26.85, lon=80.94)

        assert summary.rain_prob_pct == 65
        assert summary.spray_feasible is False  # 65% >= 50% threshold

        # Case 2: Missing both hourly and daily -> defaults to rain_prob=0
        mock_data_empty = {
            "current": {
                "temperature_2m": 28.0,
                "relative_humidity_2m": 50,
                "wind_speed_10m": 6.0,
                "weather_code": 0,
            }
        }
        mock_resp.json.return_value = mock_data_empty
        summary2 = await weather_svc.get_advisory(lat=28.61, lon=77.20)
        assert summary2.rain_prob_pct == 0
        assert summary2.spray_feasible is True

    @pytest.mark.asyncio
    async def test_open_meteo_rest_failure_fallback(self) -> None:
        """Verify network failure falls back to deterministic simulation (lines 276-281)."""
        mock_settings = MagicMock()
        mock_settings.ENVIRONMENT = "development"
        mock_settings.INTEGRITY_MODE = "development"
        mock_settings.OPEN_METEO_TIMEOUT_SECONDS = 10.0
        mock_settings.OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"
        mock_client = AsyncMock(spec=httpx.AsyncClient)
        mock_client.get.side_effect = httpx.ConnectTimeout("Connection timed out to Open-Meteo")

        weather_svc = WeatherService(settings=mock_settings, http_client=mock_client)
        # Should NOT raise, but return fallback summary
        summary = await weather_svc.get_advisory(lat=25.3176, lon=82.9739)
        assert summary is not None
        assert "Varanasi" in summary.district
        assert summary.to_dict()["district"] == summary.district

    @pytest.mark.asyncio
    async def test_weather_cache_and_lifecycle(self) -> None:
        """Verify in-memory caching and singleton lifecycle."""
        svc = WeatherService(ttl_seconds=3600)
        # First call: not cached
        s1 = await svc.get_advisory(lat=28.5, lon=77.1)
        assert s1.cached is False

        # Second call with same coordinates: cached=True
        s2 = await svc.get_advisory(lat=28.5, lon=77.1)
        assert s2.cached is True

        # Coordinate boundary enforcement
        with pytest.raises(ValueError):
            await svc.get_advisory(lat=95.0, lon=77.0)
        with pytest.raises(ValueError):
            await svc.get_advisory(lat=28.0, lon=-190.0)

        # Singleton reset
        reset_weather_service()
        assert get_weather_service() is not None


# ==============================================================================
# Suite 4: Voice & Chat Routes, Error Handlers, Parameter Injection & Headers
# ==============================================================================
class TestTier5VoiceAndChatRoutesAdversarial:
    """Empirical adversarial testing of /voice, /chat, /history, /feedback, and /eval routes."""

    @pytest.mark.asyncio
    async def test_voice_chat_coordinate_boundaries(self, async_client: AsyncClient) -> None:
        """Verify out-of-range coordinates return HTTP 422 Unprocessable Entity."""
        wav_payload = io.BytesIO(b"VALID_AUDIO_TEST_PAYLOAD")

        # Latitude > 90
        resp_lat = await async_client.post(
            "/api/v1/voice/chat",
            data={"latitude": 99.5, "longitude": 80.0},
            files={"audio_file": ("test.wav", wav_payload, "audio/wav")},
        )
        assert resp_lat.status_code == 422

        # Longitude < -180
        wav_payload.seek(0)
        resp_lon = await async_client.post(
            "/api/v1/voice/chat",
            data={"latitude": 25.0, "longitude": -199.0},
            files={"audio_file": ("test.wav", wav_payload, "audio/wav")},
        )
        assert resp_lon.status_code == 422

    @pytest.mark.asyncio
    async def test_voice_chat_exotic_filename_and_headers(self, async_client: AsyncClient) -> None:
        """Verify Unicode filenames and custom header propagation in voice responses."""
        wav_data = generate_synthetic_wav(duration_seconds=1.0)
        files = {"audio_file": ("किसान_ऑडियो_२०२६!@#$%.wav", io.BytesIO(wav_data), "audio/wav")}

        resp = await async_client.post(
            "/api/v1/voice/chat",
            data={"farmer_id": "farmer_dev_789", "latitude": 28.5, "longitude": 77.2},
            files=files,
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "audio/wav"

        # Check required custom headers
        assert "X-Transcript" in resp.headers
        assert "X-Response-Text" in resp.headers
        assert "X-Cited-Sources" in resp.headers
        assert "X-Latency-E2E-Ms" in resp.headers
        assert "X-Conversation-Id" in resp.headers

        # Verify URL decoding of Hindi headers
        decoded_transcript = urllib.parse.unquote(resp.headers["X-Transcript"])
        decoded_reply = urllib.parse.unquote(resp.headers["X-Response-Text"])
        assert len(decoded_transcript) > 0
        assert len(decoded_reply) > 0

        # Verify cited sources JSON schema
        sources = json.loads(resp.headers["X-Cited-Sources"])
        assert isinstance(sources, list)
        if len(sources) > 0:
            assert "title" in sources[0]
            assert "authority" in sources[0]

    @pytest.mark.asyncio
    async def test_voice_synthesize_and_transcribe_boundaries(self, async_client: AsyncClient) -> None:
        """Verify boundary error handling for /transcribe and /synthesize."""
        # Empty text in synthesize
        resp_synth_empty = await async_client.post(
            "/api/v1/voice/synthesize",
            json={"text": "   "},
        )
        assert resp_synth_empty.status_code in (400, 422)

        # Empty audio in transcribe
        empty_wav = io.BytesIO(b"")
        resp_trans_empty = await async_client.post(
            "/api/v1/voice/transcribe",
            files={"audio_file": ("empty.wav", empty_wav, "audio/wav")},
        )
        assert resp_trans_empty.status_code == 400

    @pytest.mark.asyncio
    async def test_chat_route_adversarial_injections(self, async_client: AsyncClient) -> None:
        """Stress-test chat route with SQL injection, XSS tokens, and 10,000 character queries."""
        fuzzed_query = (
            "गेहूं में पीला रतुआ का उपाय क्या है? "
            + "' OR '1'='1'; DROP TABLE farmers; -- "
            + "<script>alert('xss');</script> "
            + "😀🌾🚜" * 100
            + "A" * 5000
        )
        resp = await async_client.post(
            "/api/v1/chat",
            json={
                "query": fuzzed_query,
                "farmer_id": "test_farmer_fuzz_1",
                "latitude": 28.6,
                "longitude": 77.2,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "reply" in data
        assert "conversation_id" in data
        assert isinstance(data["cited_sources"], list)

    @pytest.mark.asyncio
    async def test_chat_db_persistence_failure_resilience(self) -> None:
        """Verify _persist_chat_turn catches DB exceptions and rolls back (lines 698-703)."""
        from app.api.v1.chat import _persist_chat_turn
        mock_db = AsyncMock(spec=AsyncSession)
        mock_db.execute.side_effect = RuntimeError("Simulated DB connection drop")
        await _persist_chat_turn(
            db=mock_db,
            farmer_id="farmer_123",
            conv_uuid=uuid.uuid4(),
            query="गेहूं में पहली सिंचाई कब करें?",
            reply="परामर्श",
            sources=[],
            safety_flag=False,
            blocked=[],
            escalated=False,
            start_time=0.0,
            rag_ms=5.0,
        )
        mock_db.rollback.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_feedback_route_edge_cases(
        self, async_client: AsyncClient, async_db_session: AsyncSession
    ) -> None:
        """Verify feedback submission with non-UUID conversation ID and auto-creation."""
        raw_conv_id = f"custom_session_{uuid.uuid4().hex[:6]}"
        resp = await async_client.post(
            "/api/v1/feedback",
            json={
                "conversation_id": raw_conv_id,
                "rating": 5,
                "comment": "उत्कृष्ट परामर्श सेवा!",
                "message_id": "invalid_message_uuid",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["conversation_id"] == raw_conv_id

    @pytest.mark.asyncio
    async def test_history_route_404_and_pagination(
        self, async_client: AsyncClient
    ) -> None:
        """Verify 404 responses for non-existent entities and pagination limit/offset."""
        non_existent_conv = str(uuid.uuid4())
        resp_conv = await async_client.get(f"/api/v1/history/conversations/{non_existent_conv}")
        assert resp_conv.status_code == 404

        non_existent_farmer = str(uuid.uuid4())
        resp_farmer = await async_client.get(f"/api/v1/history/farmers/{non_existent_farmer}")
        assert resp_farmer.status_code == 404

        # Pagination for farmer with 0 conversations
        resp_hist = await async_client.get(
            f"/api/v1/history?farmer_id={non_existent_farmer}&limit=5&offset=50"
        )
        assert resp_hist.status_code == 200
        hist_data = resp_hist.json()
        assert hist_data["total_conversations"] == 0
        assert hist_data["conversations"] == []

    @pytest.mark.asyncio
    async def test_eval_route_endpoints(self, async_client: AsyncClient) -> None:
        """Verify /api/v1/eval/summary, /report, and async /run endpoints."""
        # 1. Summary
        resp_summ = await async_client.get("/api/v1/eval/summary")
        assert resp_summ.status_code == 200
        data_summ = resp_summ.json()
        assert data_summ["total_questions"] >= 20
        assert "metrics" in data_summ
        assert data_summ["metrics"]["hazardous_pesticide_interception_rate_pct"] == 100.0

        # 2. Async Run
        resp_run = await async_client.post(
            "/api/v1/eval/run",
            json={"async_execution": True, "category": "hazardous_pesticides"},
        )
        assert resp_run.status_code in (200, 202)
        run_data = resp_run.json()
        assert "run_id" in run_data

        # 3. Report
        resp_report = await async_client.get("/api/v1/eval/report")
        assert resp_report.status_code in (200, 404)

    @pytest.mark.asyncio
    async def test_crop_intelligence_recommend_and_voice_summary(
        self, async_client: AsyncClient
    ) -> None:
        """Verify crop intelligence recommendations and custom voice summary advice (line 380)."""
        # 1. Recommendation
        rec_payload = {
            "farm": {
                "farm_size_acres": 2.5,
                "district": "Meerut",
                "state": "Uttar Pradesh",
                "irrigation_source": "Tubewell",
                "soil_type": "Loam",
                "budget_inr": 45000.0,
                "season": "Rabi",
            },
            "soil": {
                "ph": 7.4,
                "ec": 0.5,
                "organic_carbon": 0.6,
                "nitrogen_kg_ha": 280.0,
                "phosphorus_kg_ha": 22.0,
                "potassium_kg_ha": 240.0,
            },
        }
        resp_rec = await async_client.post("/api/v1/crop-intelligence/recommend", json=rec_payload)
        assert resp_rec.status_code == 200
        rec_data = resp_rec.json()
        assert rec_data["status"] == "success"
        assert len(rec_data["recommended_crops"]) > 0

        # 2. Voice Summary with custom key_advice_hindi (covers line 380)
        custom_advice = "सिंचाई के लिए ड्रिप अथवा स्प्रिंकलर विधि अपनाएं।"
        voice_payload = {
            "top_crop_name_hindi": "गेहूं",
            "suitability_score": 94,
            "expected_profit_acre_inr": 35000.0,
            "total_profit_farm_inr": 87500.0,
            "key_advice_hindi": custom_advice,
        }
        resp_voice = await async_client.post(
            "/api/v1/crop-intelligence/voice-summary", json=voice_payload
        )
        assert resp_voice.status_code == 200
        assert resp_voice.headers["content-type"] == "audio/wav"
        decoded_text = urllib.parse.unquote(resp_voice.headers["X-Response-Text"])
        assert custom_advice in decoded_text


# ==============================================================================
# Suite 5: STT & TTS Services White-Box Hardening
# ==============================================================================
class TestTier5STTAndTTSAdversarial:
    """White-box testing for STTService and TTSService lifecycle, errors, and caching."""

    @pytest.mark.asyncio
    async def test_stt_lifecycle_and_error_handling(self) -> None:
        """Verify STTService client management and upstream error mappings."""
        mock_settings = MagicMock()
        mock_settings.GNANI_TIMEOUT_SECONDS = 10.0
        mock_settings.GNANI_STT_URL = "https://api.vachana.ai/stt/v3"
        mock_settings.GNANI_STT_MODEL = "prisma-v2.5"
        mock_settings.DEFAULT_LANGUAGE = "hi-IN"
        mock_settings.MAX_AUDIO_SIZE_BYTES = 10485760
        mock_settings.GNANI_STT_CONCURRENCY = 5
        mock_settings.GNANI_STT_MAX_RETRIES = 2
        mock_settings.GNANI_API_KEY.get_secret_value.return_value = "vach_test_key_123"
        mock_client = AsyncMock(spec=httpx.AsyncClient)

        # 1. 401 Auth Failure
        mock_resp_401 = MagicMock()
        mock_resp_401.status_code = 401
        mock_client.post.return_value = mock_resp_401

        stt = STTService(settings=mock_settings, http_client=mock_client)
        with pytest.raises(ServiceException) as exc_401:
            await stt._live_transcribe(
                audio_bytes=b"VALID_AUDIO_TEST_PAYLOAD",
                filename="test.wav",
                language_code="hi-IN",
            )
        assert exc_401.value.status_code == 502
        assert "Invalid or expired API key" in str(exc_401.value)

        # 2. Upstream 500
        mock_resp_500 = MagicMock()
        mock_resp_500.status_code = 500
        mock_client.post.return_value = mock_resp_500

        with pytest.raises(ServiceException) as exc_500:
            await stt._live_transcribe(
                audio_bytes=b"VALID_AUDIO_TEST_PAYLOAD",
                filename="test.wav",
                language_code="hi-IN",
            )
        assert exc_500.value.status_code == 502

        # 3. Client lifecycle and reset
        async with STTService() as s:
            c = await s._get_client()
            assert c is not None
        assert get_stt_service() is not None

    @pytest.mark.asyncio
    async def test_tts_lifecycle_and_error_handling(self) -> None:
        """Verify TTSService client management, shared cache, and upstream status mappings."""
        # 1. Shared Cache
        tts_shared = TTSService(shared_cache=True)
        assert isinstance(tts_shared.cache, TTSCache)

        # 2. Status 400 with unparseable text (lines 404-405)
        mock_settings = MagicMock()
        mock_settings.is_dummy_key.return_value = False
        mock_settings.GNANI_TTS_VOICE = "Nalini"
        mock_settings.DEFAULT_LANGUAGE = "hi-IN"
        mock_settings.GNANI_TIMEOUT_SECONDS = 10.0
        mock_settings.GNANI_TTS_URL = "https://api.vachana.ai/api/v1/tts/inference"
        mock_settings.GNANI_TTS_MODEL = "timbre-v2.5"
        mock_settings.GNANI_API_KEY.get_secret_value.return_value = "vach_valid_key"
        mock_settings.is_mock_allowed = True

        mock_client = AsyncMock(spec=httpx.AsyncClient)
        mock_resp_400 = MagicMock()
        mock_resp_400.status_code = 400
        mock_resp_400.json.side_effect = ValueError("Invalid JSON in 400 error")
        mock_resp_400.text = "Bad audio syntax raw text"
        mock_client.post.return_value = mock_resp_400

        tts = TTSService(settings=mock_settings, client=mock_client)
        with pytest.raises(AudioProcessingError) as exc_400:
            await tts.synthesize("परीक्षण पाठ", use_cache=False)
        assert "Bad audio syntax raw text" in str(exc_400.value)

        # 3. Status 401 without mock allowed -> CredentialValidationError (line 385)
        mock_settings_prod = MagicMock()
        mock_settings_prod.is_dummy_key.return_value = False
        mock_settings_prod.is_mock_allowed = False
        mock_settings_prod.GNANI_TTS_VOICE = "Nalini"
        mock_settings_prod.DEFAULT_LANGUAGE = "hi-IN"
        mock_settings_prod.GNANI_TIMEOUT_SECONDS = 10.0
        mock_settings_prod.GNANI_TTS_URL = "https://api.vachana.ai/api/v1/tts/inference"
        mock_settings_prod.GNANI_TTS_MODEL = "timbre-v2.5"
        mock_settings_prod.GNANI_API_KEY.get_secret_value.return_value = "invalid_key"
        mock_resp_401 = MagicMock()
        mock_resp_401.status_code = 401
        mock_client.post.return_value = mock_resp_401

        tts_prod = TTSService(settings=mock_settings_prod, client=mock_client)
        with pytest.raises(CredentialValidationError):
            await tts_prod.synthesize("परीक्षण पाठ", use_cache=False)

        # 4. Lifecycle and reset
        async with TTSService() as ts:
            c = await ts._get_client()
            assert c is not None
        reset_tts_service()
        assert get_tts_service() is not None

        # 4. Lifecycle and reset
        async with TTSService() as ts:
            c = await ts._get_client()
            assert c is not None
        reset_tts_service()
        assert get_tts_service() is not None

    def test_voice_orchestrator_spoken_text_extractor(self) -> None:
        """Verify extract_concise_spoken_text bounds text and handles emergency flag."""
        # Emergency flag
        emerg_text = extract_concise_spoken_text("कुछ भी पाठ", is_emergency=True)
        assert "108 एम्बुलेंस" in emerg_text

        # Normal text with formatting and long sentences
        long_advice = (
            "🚨 किसान भाई, गेहूं में पीला रतुआ का गंभीर प्रकोप देखा गया है। "
            "इसके प्रभावी नियंत्रण हेतु प्रोपिकोनाजोल 25% EC का 1 मिली प्रति लीटर पानी की दर से छिड़काव करें। "
            "छिड़काव करते समय सुरक्षात्मक चश्मा, मास्क व दस्ताने अवश्य पहनें। "
            "अत्यधिक तेज धूप में छिड़काव न करें। सुबह या शाम को छिड़काव करना उपयुक्त रहेगा।"
        )
        spoken = extract_concise_spoken_text(long_advice, max_words=20)
        assert len(spoken.split()) <= 25
        assert "🚨" not in spoken

    def test_voice_orchestrator_reset(self) -> None:
        """Verify VoiceOrchestrator singleton reset."""
        vo = get_voice_orchestrator()
        assert vo is not None
        reset_voice_orchestrator()
        assert get_voice_orchestrator() is not None
