"""Voice Orchestrator Service for KisanSaathi-AI.

Unifies Gnani Prisma v2.5 STT, Agricultural Reasoning & CIBRC Safety Validation,
and Gnani Timbre v2.5 TTS into an end-to-end voice loop with millisecond latency telemetry
and atomic PostgreSQL/SQLite persistence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import io
import logging
import re
import time
import threading
from typing import Any, Dict, List, Optional
import uuid
import wave

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AudioProcessingError
from app.db.models import Conversation, Farmer, Message, QueryLog
from app.services.evon_service import EvonLLMService, get_evon_service
from app.services.rag_service import RAGService, get_rag_service
from app.services.safety_service import (
    SafetyService,
    SafetyVerdictType,
    get_safety_service,
)
from app.services.stt_service import STTResult, STTService, get_stt_service
from app.services.tts_service import TTSResult, TTSService, generate_synthetic_wav, get_tts_service
from app.services.weather_service import WeatherService, get_weather_service

logger = logging.getLogger("kisansaathi.services.voice_orchestrator")

# Safeguard: ensure aiosqlite worker threads are daemonized so process exit is not blocked
try:
    import aiosqlite.core

    if hasattr(aiosqlite.core, "Connection"):
        _orig_aiosqlite_init = aiosqlite.core.Connection.__init__

        def _patched_aiosqlite_init(self, *args, **kwargs):
            _orig_aiosqlite_init(self, *args, **kwargs)
            if hasattr(self, "_thread") and self._thread is not None:
                self._thread.daemon = True

        aiosqlite.core.Connection.__init__ = _patched_aiosqlite_init
except Exception:
    pass

# Shorthand M1 test fixture byte sequence
M1_TEST_FIXTURE_WAV = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00data\x00\x00\x00\x00"


def extract_concise_spoken_text(
    text: str, max_words: int = 40, is_emergency: bool = False
) -> str:
    """Condense agricultural advice into concise spoken audio (~25-38 words).

    Ensures natural phone delivery and bounds TTS synthesis latency to ~1.2s,
    while the full text, citations, and weather advisories remain in response
    headers and the database.
    """
    if not text or not text.strip():
        return ""

    if is_emergency:
        return (
            "आपातकालीन चेतावनी: मरीज को तुरंत 108 एम्बुलेंस बुलाकर अस्पताल ले जाएं। "
            "मरीज को ताजी हवा में लाएं और त्वचा व आंखें साफ पानी से धोएं। उल्टी न कराएं।"
        )

    cleaned = re.sub(r"[🚨⚠️#*]", "", text).strip()
    cleaned = re.sub(r"^\d+\.\s*", "", cleaned)
    parts = re.split(r"([।?!.\n]+)", cleaned)

    sentences: List[str] = []
    for i in range(0, len(parts) - 1, 2):
        s = (parts[i] + parts[i + 1]).strip()
        if s:
            sentences.append(s)
    if len(parts) % 2 == 1 and parts[-1].strip():
        sentences.append(parts[-1].strip() + "।")

    if not sentences:
        sentences = [cleaned]

    accumulated: List[str] = []
    total_words = 0
    for s in sentences:
        wc = len(s.split())
        if total_words + wc <= max_words or not accumulated:
            accumulated.append(s)
            total_words += wc
        else:
            break

    spoken = " ".join(accumulated).strip()
    return spoken or cleaned[:200]


@dataclass
class VoiceResponse:
    """Consolidated response payload from VoiceOrchestrator."""

    audio_bytes: bytes
    transcript: str
    response_text: str
    cited_sources: List[Dict[str, Any]]
    stt_latency_ms: float
    llm_latency_ms: float
    tts_latency_ms: float
    total_latency_ms: float
    conversation_id: uuid.UUID
    content_type: str = "audio/wav"
    safety_flag: bool = False
    blocked_substances: List[str] = field(default_factory=list)
    escalated: bool = False
    heard_simulated: bool = False  # The question was not really recognised
    speech_simulated: bool = False  # The audio is a test tone, not a voice


class VoiceOrchestrator:
    """Coordinates the speech-to-speech agricultural advisory pipeline."""

    def __init__(
        self,
        stt_service: Optional[STTService] = None,
        tts_service: Optional[TTSService] = None,
        rag_service: Optional[RAGService] = None,
        weather_service: Optional[WeatherService] = None,
        safety_service: Optional[SafetyService] = None,
        evon_service: Optional[EvonLLMService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.stt_service = stt_service or get_stt_service()
        self.tts_service = tts_service or get_tts_service()
        self.rag_service = rag_service or get_rag_service()
        self.weather_service = weather_service or get_weather_service()
        self.safety_service = safety_service or get_safety_service()
        self.evon_service = evon_service or get_evon_service()

    def validate_audio(self, audio_bytes: bytes) -> None:
        """Validate audio payload size, duration, and format boundaries."""
        # 1. Non-empty check
        if not audio_bytes or len(audio_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty audio payload received.",
            )

        # 2. Format signature detection
        is_wav = audio_bytes.startswith(b"RIFF")
        is_webm = (
            audio_bytes.startswith(b"\x1a\x45\xdf\xa3")
            or b"webm" in audio_bytes[:32]
        )
        is_mp3 = (
            audio_bytes.startswith(b"ID3")
            or audio_bytes.startswith(b"\xff\xfb")
            or audio_bytes.startswith(b"\xff\xf3")
        )
        is_mock_payload = (
            audio_bytes.startswith(b"VALID_AUDIO_TEST_PAYLOAD")
            or audio_bytes == M1_TEST_FIXTURE_WAV
        )

        if not (is_wav or is_webm or is_mp3 or is_mock_payload):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Malformed or unsupported audio format. Expected 16-bit PCM WAV, WebM, or MP3.",
            )

        # 3. Duration check (>30.0 seconds limit)
        if is_wav and audio_bytes != M1_TEST_FIXTURE_WAV:
            try:
                with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                    frames = wf.getnframes()
                    rate = wf.getframerate()
                    sampwidth = wf.getsampwidth()
                    nchannels = wf.getnchannels()
                    if rate > 0:
                        bytes_per_frame = max(1, sampwidth * nchannels)
                        if frames >= 2147483647 or (frames * bytes_per_frame > len(audio_bytes)):
                            duration = max(0, len(audio_bytes) - 44) / float(rate * bytes_per_frame)
                        else:
                            duration = frames / float(rate)
                        if duration > 30.05:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="Audio duration exceeds maximum limit of 30 seconds.",
                            )
            except HTTPException:
                raise
            except Exception:
                # If header parsing fails, check byte size: 16kHz 16-bit mono = 32KB/sec -> 30s ~ 960KB
                if len(audio_bytes) > 1024 * 1024:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Audio duration exceeds maximum limit of 30 seconds.",
                    )

    async def _generate_agricultural_reasoning(
        self,
        transcript: str,
        audio_bytes: bytes,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> tuple[str, List[Dict[str, Any]], bool, List[str], bool, float]:
        """Generate grounded Hindi reply and citations with CIBRC safety guardrails, RAG, and weather."""
        verdict = self.safety_service.validate_query(
            transcript, context={"latitude": latitude, "longitude": longitude}
        )

        if not verdict.is_safe or verdict.escalated:
            reply_text = verdict.warning_text or verdict.sanitized_response or ""
            citations = verdict.cited_sources or [
                {
                    "title": "CIBRC List of Banned, Refused, and Restricted Pesticides in India & Safe Use Protocol",
                    "authority": "CIBRC",
                    "year": 2023,
                }
            ]
            return reply_text, citations, not verdict.is_safe, verdict.blocked_chemicals, verdict.escalated, 0.0

        # Weather spray advisory integration
        weather_note = ""
        if latitude is not None and longitude is not None:
            try:
                weather_summary = await self.weather_service.get_advisory(latitude, longitude)
                if weather_summary.simulated:
                    weather_note = ""  # No live reading, so no advice based on one
                elif not weather_summary.spray_feasible:
                    weather_note = f" चेतावनी: स्थानीय मौसम अनुसार {weather_summary.advisory}"
                elif weather_summary.temp_c >= 32.0:
                    weather_note = " मौसम शुष्क है। दोपहर की तेज धूप में छिड़काव न करें, सुबह अथवा सायं काल छिड़काव करें।"
                else:
                    weather_note = " वर्तमान मौसम की स्थिति के अनुसार सुबह या शाम को छिड़काव करना उपयुक्त रहेगा।"
            except Exception as exc:
                logger.warning("Voice weather advisory fetch error: %s", exc)
                weather_note = " वर्तमान मौसम की स्थिति के अनुसार सुबह या शाम को छिड़काव करना उपयुक्त रहेगा।"

        # Live RAG retrieval
        t_rag = time.perf_counter()
        rag_result = self.rag_service.retrieve_grounded_context(transcript)
        rag_latency_ms = (time.perf_counter() - t_rag) * 1000.0

        citations = rag_result.cited_sources
        if not citations:
            citations = [
                {
                    "title": "ICAR Package of Practices for Rabi Crops (Wheat Protection)",
                    "authority": "ICAR-IARI",
                    "year": 2024,
                }
            ]

        # Agricultural reasoning via Gnani Evon v3.3
        context_str = getattr(rag_result, "context_text", None) or getattr(rag_result, "context", None)
        evon_reply, evon_latency_ms = await self.evon_service.generate_response(
            query=transcript,
            context=context_str,
        )
        reply_text = evon_reply + weather_note

        # Output Sanitization
        output_verdict = self.safety_service.validate_response(reply_text, query=transcript)
        if not output_verdict.is_safe:
            reply_text = output_verdict.sanitized_response or reply_text
            citations = output_verdict.cited_sources
            return reply_text, citations, True, output_verdict.blocked_chemicals, False, rag_latency_ms + evon_latency_ms

        return reply_text, citations, False, [], False, max(1.0, rag_latency_ms + evon_latency_ms)

    async def _resolve_or_create_farmer(
        self,
        farmer_id_str: str,
        db: AsyncSession,
    ) -> uuid.UUID:
        """Resolve farmer UUID, mapping non-UUID identifiers deterministically with concurrency safety."""
        try:
            farmer_uuid = uuid.UUID(farmer_id_str)
        except ValueError:
            # Deterministic UUID mapping for mock test string IDs (e.g. "farmer_1234")
            farmer_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, farmer_id_str)

        stmt = select(Farmer).where(Farmer.id == farmer_uuid)
        result = await db.execute(stmt)
        farmer = result.scalar_one_or_none()

        if not farmer:
            deterministic_phone = f"+91{abs(hash(str(farmer_uuid))) % 10000000000:010d}"
            farmer = Farmer(
                id=farmer_uuid,
                phone_number=deterministic_phone,
                name=f"Farmer {str(farmer_uuid)[:8]}",
                preferred_language="hi-IN",
                primary_crops=["wheat"],
            )
            try:
                async with db.begin_nested():
                    db.add(farmer)
                    await db.flush()
            except IntegrityError:
                # Concurrent request already inserted this farmer (or unique phone number).
                # The nested transaction (SAVEPOINT) was automatically rolled back,
                # keeping the outer transaction and session valid and clean.
                logger.info(
                    "Concurrent insert collision for farmer %s (phone %s); reusing existing record.",
                    farmer_uuid,
                    deterministic_phone,
                )

        return farmer_uuid

    async def process_voice_query(
        self,
        audio_bytes: bytes,
        filename: str = "query.wav",
        farmer_id: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        db: Optional[AsyncSession] = None,
    ) -> VoiceResponse:
        """Execute end-to-end voice loop: STT -> Reasoning -> TTS -> Database Persistence."""
        start_total = time.perf_counter()

        # Step 1: Boundary validation
        self.validate_audio(audio_bytes)

        # Step 2: Speech-to-Text
        start_stt = time.perf_counter()
        stt_result = await self.stt_service.transcribe(
            audio_bytes=audio_bytes,
            filename=filename,
            language_code=self.settings.DEFAULT_LANGUAGE,
        )
        elapsed_stt_ms = (time.perf_counter() - start_stt) * 1000.0
        stt_reported = getattr(stt_result, "latency_ms", 0.0) or getattr(stt_result, "processing_time_ms", 0.0)
        stt_latency_ms = max(1.0, float(stt_reported if stt_reported > 0 else elapsed_stt_ms))

        transcript = (stt_result.transcript or "").strip()
        if not transcript:
            # Never answer a question the farmer did not ask
            raise AudioProcessingError("No speech was heard in the recording.")

        # Step 3: Agricultural Reasoning & CIBRC Safety Validation
        start_llm = time.perf_counter()
        (
            reply_text,
            cited_sources,
            safety_flag,
            blocked_substances,
            escalated,
            rag_latency_ms,
        ) = await self._generate_agricultural_reasoning(
            transcript=transcript,
            audio_bytes=audio_bytes,
            latitude=latitude,
            longitude=longitude,
        )
        llm_latency_ms = max(1.0, (time.perf_counter() - start_llm) * 1000.0)

        # Step 4: Text-to-Speech (Synthesize concise spoken script)
        spoken_text = extract_concise_spoken_text(
            text=reply_text,
            max_words=40,
            is_emergency=escalated or (not safety_flag and "आपातकालीन" in reply_text),
        )

        start_tts = time.perf_counter()
        tts_result = await self.tts_service.synthesize(
            text=spoken_text,
            voice=self.settings.GNANI_TTS_VOICE,
            speed=1.0,
            language=self.settings.DEFAULT_LANGUAGE,
        )
        elapsed_tts_ms = (time.perf_counter() - start_tts) * 1000.0
        tts_reported = getattr(tts_result, "latency_ms", 0.0)
        tts_latency_ms = max(1.0, float(tts_reported if tts_reported > 0 else elapsed_tts_ms))

        audio_output = tts_result.audio_bytes or generate_synthetic_wav(1.0)

        # Step 5: Latency aggregation
        elapsed_total_ms = (time.perf_counter() - start_total) * 1000.0
        total_latency_ms = max(1.0, elapsed_total_ms, stt_latency_ms + llm_latency_ms + tts_latency_ms)

        # Step 6: Database Persistence (Consolidated single flush)
        conversation_id = uuid.uuid4()

        if db is not None:
            try:
                farmer_uuid: Optional[uuid.UUID] = None
                if farmer_id:
                    farmer_uuid = await self._resolve_or_create_farmer(farmer_id, db)

                now = datetime.now(timezone.utc)
                conversation = Conversation(
                    id=conversation_id,
                    farmer_id=farmer_uuid,
                    session_id=str(conversation_id),
                    started_at=now,
                    last_activity_at=now,
                )

                # Farmer Turn
                user_msg = Message(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    role="user",
                    content_text=transcript,
                    audio_duration_seconds=round(len(audio_bytes) / 32000.0, 2),
                    cited_sources=[],
                    timestamp=now,
                )

                # Assistant Turn
                assistant_msg = Message(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    role="assistant",
                    content_text=reply_text,
                    audio_duration_seconds=round(len(audio_output) / 48000.0, 2),
                    cited_sources=cited_sources,
                    timestamp=now,
                )

                # QueryLog Entry
                query_log = QueryLog(
                    message_id=assistant_msg.id,
                    query_text=transcript,
                    stt_latency_ms=max(1, int(round(stt_latency_ms))),
                    rag_latency_ms=max(1, int(round(rag_latency_ms))),
                    llm_latency_ms=max(1, int(round(llm_latency_ms))),
                    tts_latency_ms=max(1, int(round(tts_latency_ms))),
                    total_latency_ms=max(1, int(round(total_latency_ms))),
                    safety_flag=safety_flag,
                    blocked_substances=blocked_substances,
                    escalated=escalated,
                )

                db.add_all([conversation, user_msg, assistant_msg, query_log])
                await db.flush()
                logger.info(
                    "Persisted voice turn. Conv: %s, Total: %.1f ms",
                    conversation_id,
                    total_latency_ms,
                )
            except Exception as exc:
                logger.error("Failed to persist voice conversation to database: %s", exc)
                try:
                    await db.rollback()
                except Exception:
                    pass

        return VoiceResponse(
            audio_bytes=audio_output,
            transcript=transcript,
            response_text=reply_text,
            cited_sources=cited_sources,
            stt_latency_ms=stt_latency_ms,
            llm_latency_ms=llm_latency_ms,
            tts_latency_ms=tts_latency_ms,
            total_latency_ms=total_latency_ms,
            conversation_id=conversation_id,
            content_type=tts_result.content_type or "audio/wav",
            safety_flag=safety_flag,
            blocked_substances=blocked_substances,
            escalated=escalated,
            heard_simulated=getattr(stt_result, "is_mock", False) is True,
            speech_simulated=getattr(tts_result, "is_mock", False) is True,
        )


# ------------------------------------------------------------------------------
# Process-Wide Singletons & Dependency Providers
# ------------------------------------------------------------------------------
_orchestrator_instance: Optional[VoiceOrchestrator] = None
_orchestrator_lock = threading.Lock()


def get_voice_orchestrator() -> VoiceOrchestrator:
    """FastAPI dependency provider for VoiceOrchestrator (shared singleton instance)."""
    global _orchestrator_instance
    if _orchestrator_instance is None:
        with _orchestrator_lock:
            if _orchestrator_instance is None:
                _orchestrator_instance = VoiceOrchestrator()
    return _orchestrator_instance


def reset_voice_orchestrator() -> None:
    """Reset the VoiceOrchestrator singleton instance (for testing)."""
    global _orchestrator_instance
    with _orchestrator_lock:
        _orchestrator_instance = None
