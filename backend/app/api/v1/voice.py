"""Voice Pipeline Router (STT, TTS, End-to-End Voice Loop).

Implements:
- POST /api/v1/voice/chat: Full interactive voice turn returning playable WAV audio
  with X-Transcript, X-Response-Text, X-Cited-Sources, X-Latency-E2E-Ms, and X-Conversation-Id.
- POST /api/v1/voice/transcribe: Standalone speech-to-text endpoint.
- POST /api/v1/voice/synthesize: Standalone text-to-speech endpoint.
"""

from __future__ import annotations

import json
from typing import Optional
import urllib.parse

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.stt_service import STTResult, STTService, get_stt_service
from app.services.tts_service import TTSResult, TTSService, get_tts_service
from app.services.voice_orchestrator import (
    VoiceOrchestrator,
    get_voice_orchestrator,
)

router = APIRouter()


class STTResponse(BaseModel):
    transcript: str = Field(..., description="Transcribed Hindi speech text")
    confidence: float = Field(default=1.0, description="Speech recognition confidence score")
    language: str = Field(default="hi-IN", description="Detected language code")
    latency_ms: float = Field(default=0.0, description="Transcription turnaround time in milliseconds")
    simulated: bool = False  # True when no speech service answered and this is a sample sentence


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000, description="Hindi text to synthesize")
    voice_id: Optional[str] = Field(default="Nalini", description="Voice persona: Nalini, Deepak, etc.")
    speed: float = Field(default=1.0, ge=0.5, le=2.0, description="Speech tempo multiplier")


@router.post(
    "/chat",
    summary="End-to-end voice loop (Hindi audio in -> playable audio out)",
    response_class=Response,
    responses={
        200: {
            "content": {"audio/wav": {}},
            "description": "Playable WAV audio response with diagnostic custom headers.",
        },
        400: {"description": "Empty, corrupted, or oversized (>30s) audio upload."},
        422: {"description": "Coordinates out of valid geographical range."},
    },
)
async def voice_chat(
    audio_file: UploadFile = File(..., description="Farmer Hindi voice audio recording"),
    farmer_id: Optional[str] = Form(None, description="Optional UUID of registered farmer"),
    latitude: Optional[float] = Form(None, description="Latitude for local weather"),
    longitude: Optional[float] = Form(None, description="Longitude for local weather"),
    db: AsyncSession = Depends(get_db),
    orchestrator: VoiceOrchestrator = Depends(get_voice_orchestrator),
) -> Response:
    """Process farmer audio query, run RAG & safety, and return playable audio with headers."""
    # Validate coordinate boundaries if provided
    if latitude is not None and not (-90.0 <= latitude <= 90.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Latitude out of valid range [-90, 90]",
        )
    if longitude is not None and not (-180.0 <= longitude <= 180.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Longitude out of valid range [-180, 180]",
        )

    # Read binary audio content
    audio_bytes = await audio_file.read()

    # Execute voice orchestration pipeline
    result = await orchestrator.process_voice_query(
        audio_bytes=audio_bytes,
        filename=audio_file.filename or "query.wav",
        farmer_id=farmer_id,
        latitude=latitude,
        longitude=longitude,
        db=db,
    )

    # Format protocol custom headers
    headers = {
        "X-Transcript": urllib.parse.quote(result.transcript),
        "X-Response-Text": urllib.parse.quote(result.response_text),
        "X-Cited-Sources": json.dumps(result.cited_sources or [], ensure_ascii=True),
        "X-Latency-E2E-Ms": f"{result.total_latency_ms:.1f}",
        "X-Conversation-Id": str(result.conversation_id),
        "X-Escalated": "1" if result.escalated else "0",
        "X-Heard-Simulated": "1" if result.heard_simulated else "0",
        "X-Speech-Simulated": "1" if result.speech_simulated else "0",
    }

    return Response(
        content=result.audio_bytes,
        media_type="audio/wav",
        headers=headers,
    )


@router.post(
    "/transcribe",
    response_model=STTResponse,
    summary="Transcribe Hindi speech to text",
)
async def transcribe(
    audio_file: UploadFile = File(..., description="WAV/WebM audio recording"),
    stt_service: STTService = Depends(get_stt_service),
) -> STTResponse:
    """Transcribe speech audio into Hindi text via Gnani Prisma v2.5."""
    audio_bytes = await audio_file.read()
    if not audio_bytes or len(audio_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty audio payload received.",
        )

    result = await stt_service.transcribe(
        audio_bytes=audio_bytes,
        filename=audio_file.filename or "audio.wav",
    )

    return STTResponse(
        transcript=result.transcript,
        confidence=result.confidence,
        language=result.language,
        latency_ms=result.latency_ms,
        simulated=getattr(result, "is_mock", False) is True,
    )


@router.post(
    "/synthesize",
    summary="Synthesize Hindi text into playable WAV audio",
    response_class=Response,
)
async def synthesize(
    request: TTSRequest,
    tts_service: TTSService = Depends(get_tts_service),
) -> Response:
    """Synthesize Hindi text into audio bytes via Gnani Timbre v2.5."""
    clean_text = request.text.strip()
    if not clean_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text payload must not be empty.",
        )

    result = await tts_service.synthesize(
        text=clean_text,
        voice=request.voice_id or "Nalini",
        speed=request.speed,
    )

    return Response(
        content=result.audio_bytes,
        media_type=result.content_type or "audio/wav",
        headers={"X-Speech-Simulated": "1" if getattr(result, "is_mock", False) is True else "0"},
    )
