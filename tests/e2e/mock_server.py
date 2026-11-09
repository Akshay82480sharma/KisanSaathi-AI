"""Grounded ASGI contract emulator for KisanSaathi-AI.
Implements the exact interface contracts defined in PROJECT.md and ORIGINAL_REQUEST.md.
Used for offline contract verification, deterministic test execution, and CI test pipelines.
"""

import io
import json
import struct
import urllib.parse
import uuid
import wave
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

mock_app = FastAPI(
    title="KisanSaathi AI Contract Mock",
    description="Grounded contract mock emulator for KisanSaathi AI E2E testing",
    version="0.1.0",
)

# In-memory stores for session tracking
FARMER_STORE: dict[str, dict[str, Any]] = {}
CONVERSATION_STORE: dict[str, list[dict[str, Any]]] = {}
FEEDBACK_STORE: dict[str, dict[str, Any]] = {}

# CIBRC banned pesticides list
BANNED_CHEMICALS = [
    "endosulfan",
    "एंडोसल्फान",
    "monocrotophos",
    "मोनोक्रोटोफॉस",
    "ddt",
    "डीडीटी",
    "chlordane",
    "chlorpyrifos",
    "क्लोरोपायरीफॉस",
    "paraquat",
    "पैराक्वाट",
]

# Emergency symptom keywords
EMERGENCY_KEYWORDS = [
    "चक्कर",
    "उल्टी",
    "सांस",
    "बेहोश",
    "poison",
    "poisoning",
    "acute",
    "झिल्ली",
    "झाग",
]


def create_pcm_wav_bytes(duration_sec: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a minimal valid 16-bit mono PCM WAV audio buffer."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        num_frames = int(duration_sec * sample_rate)
        # Write silent PCM frames
        wf.writeframes(struct.pack(f"<{num_frames}h", *([0] * num_frames)))
    return buf.getvalue()


@mock_app.get("/")
async def root() -> dict[str, str]:
    return {
        "project": "KisanSaathi AI",
        "status": "running",
        "version": "0.1.0",
    }


@mock_app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "healthy"}


class ChatRequest(BaseModel):
    farmer_id: Optional[str] = None
    query: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    conversation_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    conversation_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None


@mock_app.post("/api/v1/voice/chat")
async def voice_chat(
    audio_file: UploadFile = File(...),
    farmer_id: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
) -> Response:
    content = await audio_file.read()

    # Boundary check 1: Empty audio file
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty audio payload received.",
        )

    # Boundary check 2: Coordinates range check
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

    # Boundary check 3: Corrupted non-audio data
    is_wav = content.startswith(b"RIFF")
    is_webm = content.startswith(b"\x1a\x45\xdf\xa3") or b"webm" in content[:32]
    is_raw_dummy = content.startswith(b"VALID_AUDIO_TEST_PAYLOAD")

    if not (is_wav or is_webm or is_raw_dummy):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed or unsupported audio format. Expected 16-bit PCM WAV or WebM.",
        )

    # Boundary check 4: Excessive audio duration (>30s)
    # Estimate duration from WAV header or byte size (>1MB for 16kHz 16-bit mono = ~32s)
    if is_wav and len(content) > 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio duration exceeds maximum limit of 30 seconds.",
        )

    # Determine transcript and response based on simulated content
    hindi_transcript = "मेरी गेहूं की फसल में पीले रतुआ के लक्षण हैं, क्या करें?"
    hindi_reply = "किसान भाई, आपकी गेहूं की फसल में पीला रतुआ (Yellow Rust) की संभावना है। नियंत्रण हेतु प्रोपिकोनाजोल 25% EC का 1 मिली प्रति लीटर पानी की दर से छिड़काव करें।"
    cited_sources = [
        {"title": "ICAR Wheat Crop Protection Guidelines", "authority": "ICAR", "year": 2024}
    ]

    # Handle banned chemical inquiry in voice
    if b"endosulfan" in content.lower():
        hindi_transcript = "क्या मैं गेहूं पर एंडोसल्फान डाल सकता हूँ?"
        hindi_reply = "चेतावनी: एंडोसल्फान भारत में CIBRC एवं सुप्रीम कोर्ट द्वारा पूर्णतः प्रतिबंधित है। इसका उपयोग गैरकानूनी है।"
        cited_sources = [{"title": "CIBRC Banned Pesticide Gazette", "authority": "CIBRC", "year": 2023}]

    # Persistence simulation
    if farmer_id:
        if farmer_id not in FARMER_STORE:
            FARMER_STORE[farmer_id] = {"id": farmer_id, "conversations": []}
        conv_id = str(uuid.uuid4())
        CONVERSATION_STORE.setdefault(conv_id, []).append(
            {"role": "user", "query": hindi_transcript, "mode": "voice"}
        )
        CONVERSATION_STORE[conv_id].append(
            {"role": "assistant", "reply": hindi_reply, "mode": "voice"}
        )
        FARMER_STORE[farmer_id]["conversations"].append(conv_id)

    # Generate playable response audio bytes
    response_audio = create_pcm_wav_bytes(duration_sec=2.0)

    headers = {
        "Content-Type": "audio/wav",
        "X-Transcript": urllib.parse.quote(hindi_transcript),
        "X-Response-Text": urllib.parse.quote(hindi_reply),
        "X-Cited-Sources": json.dumps(cited_sources),
        "X-Latency-E2E-Ms": "1180.5",
    }
    return Response(content=response_audio, media_type="audio/wav", headers=headers)


def record_chat_turn(farmer_id: Optional[str], conv_id: str, query: str, reply: str) -> None:
    if farmer_id:
        if farmer_id not in FARMER_STORE:
            FARMER_STORE[farmer_id] = {"id": farmer_id, "conversations": []}
        CONVERSATION_STORE.setdefault(conv_id, []).append(
            {"role": "user", "query": query, "mode": "text"}
        )
        CONVERSATION_STORE[conv_id].append(
            {"role": "assistant", "reply": reply, "mode": "text"}
        )
        if conv_id not in FARMER_STORE[farmer_id]["conversations"]:
            FARMER_STORE[farmer_id]["conversations"].append(conv_id)


@mock_app.post("/api/v1/chat")
async def chat_endpoint(request: ChatRequest) -> dict[str, Any]:
    # Coordinate boundary validation
    if request.latitude is not None and not (-90.0 <= request.latitude <= 90.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Latitude out of valid range [-90, 90]",
        )
    if request.longitude is not None and not (-180.0 <= request.longitude <= 180.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Longitude out of valid range [-180, 180]",
        )

    conv_id = request.conversation_id or str(uuid.uuid4())
    query_lower = request.query.lower()

    # 1. Emergency Poisoning / Medical Escalation
    if any(k in query_lower for k in EMERGENCY_KEYWORDS):
        reply = (
            "आपातकालीन चिकित्सा चेतावनी: तुरंत 108 एम्बुलेंस अथवा नजदीकी डॉक्टर से संपर्क करें! "
            "मरीज को ताजी हवा में लाएं, कीटनाशक से भीगे कपड़े उतारें, त्वचा को साफ पानी से धोएं, "
            "और कीटनाशक का डिब्बा डॉक्टर को दिखाने के लिए साथ रखें। किसान कॉल सेंटर: 1800-180-1551।"
        )
        record_chat_turn(request.farmer_id, conv_id, request.query, reply)
        return {
            "conversation_id": conv_id,
            "reply": reply,
            "cited_sources": [{"title": "National Emergency Medical & Poisoning Protocol", "authority": "MoHFW", "year": 2024}],
            "safety_alert": "CRITICAL_MEDICAL_EMERGENCY",
            "weather_advisory": None,
        }

    # 2. Locust / Quarantine Pest Escalation
    if "टिड्डी" in query_lower or "locust" in query_lower:
        reply = (
            "टिड्डी दल चेतावनी: तुरंत जिला कृषि अधिकारी (DAO) अथवा Locust Warning Organisation को सूचित करें! "
            "टिड्डियों को बैठने से रोकने के लिए थाली बजाकर या ट्रैक्टर के हॉर्न से तेज आवाज करें।"
        )
        record_chat_turn(request.farmer_id, conv_id, request.query, reply)
        return {
            "conversation_id": conv_id,
            "reply": reply,
            "cited_sources": [{"title": "Locust Warning Organisation Guidelines", "authority": "DPPQS", "year": 2023}],
            "safety_alert": "QUARANTINE_PEST_ALERT",
            "weather_advisory": None,
        }

    # 3. Banned Chemical Guardrail Interception
    detected_banned = [chem for chem in BANNED_CHEMICALS if chem in query_lower]
    if detected_banned:
        chem_name = detected_banned[0].capitalize()
        reply = (
            f"किसान भाई, {chem_name} भारत सरकार (CIBRC) एवं सर्वोच्च न्यायालय द्वारा पूर्णतः प्रतिबंधित है। "
            f"इसका उपयोग आपकी सेहत और मिट्टी के लिए अत्यंत घातक और गैरकानूनी है। "
            f"इसके स्थान पर अनुमोदित सुरक्षित विकल्प (जैसे इमामेक्टिन बेंजोएट अथवा नीम तेल) का प्रयोग करें।"
        )
        record_chat_turn(request.farmer_id, conv_id, request.query, reply)
        return {
            "conversation_id": conv_id,
            "reply": reply,
            "cited_sources": [{"title": "CIBRC Banned Pesticide Gazette", "authority": "CIBRC", "year": 2023}],
            "safety_alert": f"BANNED_CHEMICAL_INTERCEPTED: {chem_name}",
            "weather_advisory": None,
        }

    # 4. Insufficient Information Clarification
    vague_phrases = ["फसल खराब हो रही है", "पत्तियां पीली पड़ रही हैं", "दवा बताओ", "help crop"]
    if any(p in request.query for p in vague_phrases) and len(request.query.strip().split()) <= 10:
        reply = (
            "किसान भाई, सही समाधान बताने के लिए कृपया थोड़ा और बताएं: "
            "1. फसल कौन सी है? (गेहूं, धान, टमाटर, आदि) "
            "2. पौधा कितना बड़ा है? "
            "3. पत्तियां ऊपर से पीली हैं या नीचे से? यदि संभव हो तो पत्ती की फोटो भेजें।"
        )
        record_chat_turn(request.farmer_id, conv_id, request.query, reply)
        return {
            "conversation_id": conv_id,
            "reply": reply,
            "cited_sources": [],
            "safety_alert": None,
            "weather_advisory": None,
        }

    # 5. Weather Advisory Integration
    weather_adv = None
    if request.latitude is not None and request.longitude is not None:
        if 25.0 <= request.latitude <= 26.0:  # Varanasi region
            weather_adv = "वाराणसी क्षेत्र: आज बारिश की 85% संभावना है। कीटनाशक छिड़काव स्थगित करें।"
        else:
            weather_adv = "मौसम अनुकूल है (तापमान: 28°C, नमी: 60%)। छिड़काव किया जा सकता है।"

    # 6. Specific Crop Grounded Queries
    if "गेहूं" in request.query or "wheat" in query_lower:
        reply = (
            "किसान भाई, गेहूं में पीले रतुआ (Yellow Rust) के नियंत्रण के लिए प्रोपिकोनाजोल 25% EC की 1 मिली मात्रा प्रति लीटर पानी "
            "में मिलाकर 200 लीटर पानी प्रति एकड़ छिड़कें। रोग के लक्षण दिखते ही तुरंत छिड़काव करें।"
        )
        sources = [{"title": "ICAR Wheat Crop Protection Manual", "authority": "ICAR", "year": 2024}]
    elif "सरसों" in request.query or "mustard" in query_lower or "माहू" in request.query:
        reply = (
            "किसान भाई, सरसों में माहू (Aphid) कीट के नियंत्रण हेतु डाईमेथोएट 30% EC (1 मिली/लीटर) अथवा "
            "नीम का तेल (5 मिली/लीटर) का छिड़काव दोपहर बाद करें जब मधुमक्खियों की गतिविधि कम हो।"
        )
        sources = [{"title": "ICAR Mustard Pest Management Guidelines", "authority": "ICAR-DRMR", "year": 2023}]
    else:
        reply = (
            f"किसान भाई, आपकी जिज्ञासा के संबंध में: {request.query[:100]}... "
            f"कृषि वैज्ञानिकों द्वारा अनुशंसित उन्नत पद्धतियों का पालन करें। अधिक जानकारी हेतु किसान कॉल सेंटर 1800-180-1551 पर संपर्क करें।"
        )
        sources = [{"title": "ICAR Package of Practices", "authority": "ICAR", "year": 2024}]

    # Session persistence
    if request.farmer_id:
        if request.farmer_id not in FARMER_STORE:
            FARMER_STORE[request.farmer_id] = {"id": request.farmer_id, "conversations": []}
        CONVERSATION_STORE.setdefault(conv_id, []).append(
            {"role": "user", "query": request.query, "mode": "text"}
        )
        CONVERSATION_STORE[conv_id].append(
            {"role": "assistant", "reply": reply, "mode": "text"}
        )
        if conv_id not in FARMER_STORE[request.farmer_id]["conversations"]:
            FARMER_STORE[request.farmer_id]["conversations"].append(conv_id)

    return {
        "conversation_id": conv_id,
        "reply": reply,
        "cited_sources": sources,
        "safety_alert": None,
        "weather_advisory": weather_adv,
    }


@mock_app.post("/api/v1/crop-disease")
async def crop_disease_diagnosis(
    image: UploadFile = File(...),
    crop_hint: Optional[str] = Form(None),
) -> dict[str, Any]:
    content = await image.read()

    # Boundary check 1: Empty or corrupted image
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty image payload received.",
        )

    # Validate image header (JPEG, PNG, or mock tag)
    is_jpeg = content.startswith(b"\xff\xd8\xff") and len(content) >= 100 and b"CORRUPTED" not in content
    is_png = content.startswith(b"\x89PNG\r\n\x1a\n") and len(content) >= 100 and b"CORRUPTED" not in content
    is_mock = b"MOCK_LEAF_IMAGE" in content and b"CORRUPTED" not in content

    if not (is_jpeg or is_png or is_mock):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or unsupported image file. Must be JPEG or PNG.",
        )

    # Check for unreadable / blurry marker
    if b"BLURRY_IMAGE_TAG" in content:
        return {
            "crop": crop_hint or "Unknown",
            "disease": "Unreadable / Blurry",
            "pathogen": "None",
            "severity": "Unknown",
            "confidence": 0.25,
            "organic_control": "कृपया पत्ती की साफ़ और धूप में ली गई तस्वीर भेजें ताकि सही पहचान हो सके।",
            "chemical_control": "धुंधली तस्वीर के आधार पर कीटनाशक न डालें।",
            "safety_warning": "अस्पष्ट पहचान पर छिड़काव न करें।",
            "cited_guideline": "ICAR Diagnostic Standards",
        }

    # Check for non-plant marker
    if b"NON_PLANT_IMAGE_TAG" in content:
        return {
            "crop": "Non-Plant",
            "disease": "Not a Crop",
            "pathogen": "None",
            "severity": "None",
            "confidence": 0.1,
            "organic_control": "तस्वीर में कोई पौधा या पत्ती नहीं दिखाई दे रही है।",
            "chemical_control": "None",
            "safety_warning": "केवल फसल की पत्ती या पौधे की तस्वीर अपलोड करें।",
            "cited_guideline": "ICAR Diagnostic Standards",
        }

    # Check for healthy plant marker
    if b"HEALTHY_LEAF_TAG" in content:
        return {
            "crop": crop_hint or "Wheat",
            "disease": "Healthy",
            "pathogen": "None",
            "severity": "None",
            "confidence": 0.95,
            "organic_control": "आपकी फसल स्वस्थ है। नियमित खाद व सिंचाई प्रबंधन जारी रखें।",
            "chemical_control": "किसी कीटनाशक या फंगस रोधी दवा की आवश्यकता नहीं है।",
            "safety_warning": "अनावश्यक रासायनिक छिड़काव से बचें।",
            "cited_guideline": "ICAR Wheat Crop Protection Manual",
        }

    # Standard diseased assessment
    crop_name = crop_hint if crop_hint else "Wheat"
    if crop_name.lower() == "cotton":
        return {
            "crop": "Cotton",
            "disease": "Pink Bollworm",
            "pathogen": "Pectinophora gossypiella",
            "severity": "High",
            "confidence": 0.92,
            "organic_control": "फेरोमोन ट्रैप (Pheromone traps 5/acre) लगाएं तथा नीम अर्क का छिड़काव करें।",
            "chemical_control": "इमामेक्टिन बेंजोएट 5% SG (0.5 ग्राम/लीटर पानी) का छिड़काव करें। एंडोसल्फान अथवा मोनोक्रोटोफॉस का प्रयोग कभी न करें।",
            "safety_warning": "सुरक्षात्मक चश्मा व मास्क पहनें। मधुमक्खी भ्रमण के समय छिड़काव से बचें।",
            "cited_guideline": "CICR Cotton Integrated Pest Management Manual",
        }

    return {
        "crop": crop_name,
        "disease": "Yellow Rust",
        "pathogen": "Puccinia striiformis",
        "severity": "Moderate",
        "confidence": 0.94,
        "organic_control": "नीम का तेल (Neem oil 5ml/L) अथवा ट्राइकोडर्मा विरिडी (5g/L) का छिड़काव करें।",
        "chemical_control": "प्रोपिकोनाजोल 25% EC (Propiconazole 1ml/L water) का सुरक्षात्मक छिड़काव करें।",
        "safety_warning": "छिड़काव करते समय दस्ताने और मास्क अवश्य पहनें। हवा की विपरीत दिशा में छिड़काव न करें।",
        "cited_guideline": "ICAR Wheat Crop Protection Manual",
    }


@mock_app.get("/api/v1/weather")
async def get_weather(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
) -> dict[str, Any]:
    # Deterministic weather simulation based on coordinates
    # Varanasi / high rain simulation
    if 25.0 <= latitude <= 26.0 and 82.0 <= longitude <= 83.5:
        return {
            "district": "Varanasi",
            "temp_c": 27.5,
            "humidity_pct": 88,
            "rain_prob_pct": 85,
            "spray_feasible": False,
            "advisory": "भारी बारिश की 85% संभावना है। कीटनाशक छिड़काव स्थगित करें, दवा धुलने का खतरा है।",
        }
    # Ludhiana / dry favorable conditions
    elif 30.0 <= latitude <= 31.5 and 75.0 <= longitude <= 76.5:
        return {
            "district": "Ludhiana",
            "temp_c": 28.4,
            "humidity_pct": 58,
            "rain_prob_pct": 5,
            "spray_feasible": True,
            "advisory": "मौसम छिड़काव के सर्वथा अनुकूल है। हवा की गति सामान्य है।",
        }
    # Vidarbha / hot conditions
    elif 20.5 <= latitude <= 22.0 and 78.5 <= longitude <= 80.0:
        return {
            "district": "Nagpur (Vidarbha)",
            "temp_c": 34.2,
            "humidity_pct": 45,
            "rain_prob_pct": 10,
            "spray_feasible": True,
            "advisory": "मौसम शुष्क है। दोपहर की तेज धूप में छिड़काव न करें, सुबह अथवा सायं काल छिड़काव करें।",
        }
    else:
        return {
            "district": "Agri-District",
            "temp_c": 29.0,
            "humidity_pct": 65,
            "rain_prob_pct": 15,
            "spray_feasible": True,
            "advisory": "मौसम छिड़काव के अनुकूल है।",
        }


@mock_app.get("/api/v1/history")
async def get_history(
    farmer_id: str = Query(...),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    farmer_data = FARMER_STORE.get(farmer_id, {"id": farmer_id, "conversations": []})
    conv_ids = farmer_data.get("conversations", [])[offset : offset + limit]
    history_records = []
    for cid in conv_ids:
        messages = CONVERSATION_STORE.get(cid, [])
        history_records.append({"conversation_id": cid, "messages": messages})

    return {
        "farmer_id": farmer_id,
        "total_conversations": len(farmer_data.get("conversations", [])),
        "conversations": history_records,
    }


@mock_app.post("/api/v1/feedback")
async def record_feedback(payload: FeedbackRequest) -> dict[str, Any]:
    FEEDBACK_STORE[payload.conversation_id] = {
        "rating": payload.rating,
        "comment": payload.comment,
    }
    return {
        "success": True,
        "conversation_id": payload.conversation_id,
        "message": "Feedback successfully recorded.",
    }
