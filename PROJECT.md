# Project: KisanSaathi-AI (Voice-First Agricultural AI Assistant)

## Architecture
KisanSaathi-AI is structured into a decoupled, modular architecture adhering to strict provider isolation, zero credential leakage, and grounded agricultural decision-making:

```
[ Rural Farmer (Hindi Voice / Web UI) ]
                   │
                   ▼
[ Frontend: React + TypeScript + Tailwind (Vite) ]
  ├── Farmer Dashboard & Voice Controls (Web Audio API, WAV recorder)
  ├── AudioVisualizer & AudioPlayer (Instant Playable Hindi Audio)
  ├── Text Chat with Expandable Cited Sources Cards
  ├── Crop Disease Image Uploader & Diagnostic View
  └── Weather Dashboard (Open-Meteo Current & 7-Day Forecast)
                   │  HTTP REST / Multipart
                   ▼
[ Backend: FastAPI Modular Application (backend/app/) ]
  ├── api/v1/ (Endpoints: /voice/chat, /chat, /crop-disease, /weather, /history, /eval)
  ├── core/ (Settings, Security, Startup Lifespan Credential Validation)
  ├── db/ (SQLAlchemy 2.0 Async PostgreSQL Models & Migrations)
  └── services/ (Strictly Isolated Provider Service Layer):
        ├── STTService (Gnani Prisma v2.5 - Hindi Audio to Text)
        ├── TTSService (Gnani Timbre v2.5 - Hindi Text to Playable WAV Audio)
        ├── EvonLLMService (Gnani Evon v3.3 - 30B Open-Weight Reasoning Engine)
        ├── RAGService (ChromaDB + Sentence Transformers Multilingual Embeddings)
        ├── VisionService (Multimodal Crop Disease Diagnosis via Gemini)
        ├── WeatherService (Open-Meteo Agricultural API & Spray Advisory)
        ├── SafetyService (CIBRC Banned Pesticide Guardrails & KCC Escalation)
        ├── DatabaseService (PostgreSQL Persistence & Latency Tracking)
        └── VoiceOrchestrator (End-to-End Voice Loop Coordinator)
```

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | FastAPI Modular Architecture | Provider-isolated service modules under `backend/app/services/` | M1 | R1 |
| 2 | Startup Credential Validation | Fail-fast validation of live credentials in lifespan; zero frontend leakage | M1 | R1 |
| 3 | PostgreSQL Relational Models | SQLAlchemy 2.0 models for Farmer, Conversation, Message, QueryLog, Feedback | M1 | R2 |
| 4 | Gnani Prisma v2.5 STT | Hindi speech recognition converting audio WAV to text | M2 | R1 |
| 5 | Gnani Timbre v2.5 TTS | Hindi speech synthesis converting text response to playable WAV audio | M2 | R1 |
| 6 | End-to-End Voice Loop | Single `/api/v1/voice/chat` loop enabling Hindi audio in and playable audio out | M2 | R1 |
| 7 | Verified Agricultural Knowledge Base | ChromaDB vector store indexing curated ICAR, IIVR, CICR, CIBRC publications | M3 | R2 |
| 8 | Multilingual Sentence Transformers | Semantic embeddings using `paraphrase-multilingual-MiniLM-L12-v2` | M3 | R2 |
| 9 | Grounded RAG Retrieval & Citations | Retrieval of relevant chunks with cited sources (authority, title, year) | M3 | R2 |
| 10 | Multimodal Crop Disease Analysis | Image upload diagnostic assessment with symptoms, cause, and organic/chemical controls | M3 | R2 |
| 11 | Weather-Aware Advice via Open-Meteo | Integration of weather conditions (rain, humidity, soil moisture) into spray advisories | M3 | R2 |
| 12 | React + TypeScript + Tailwind UI | Responsive farmer dashboard interface | M4 | R3 |
| 13 | Interactive Voice Controls | BigMicButton with Web Audio API waveform visualizer and audio playback | M4 | R3 |
| 14 | Text Chat & Source Cards | Text chat interface displaying grounded source citations | M4 | R3 |
| 15 | Crop Image Upload UI | Drag-and-drop & camera crop image upload with diagnostic presentation | M4 | R3 |
| 16 | Weather Dashboard UI | Current temperature, humidity, rainfall, and spray feasibility alert | M4 | R3 |
| 17 | Conversation History & Language Toggle | Session history drawer and Hindi/English interface toggle | M4 | R3 |
| 18 | Safety Validator & Banned Chemical Filter | Strict interceptor blocking CIBRC banned chemicals (Endosulfan, etc.) | M5 | R4 |
| 19 | Emergency Escalation Protocol | Automatic routing to Kisan Call Centre (1800-180-1551) & emergency helplines | M5 | R4 |
| 20 | 100+ Question Agricultural Eval Suite | 105 automated evaluation questions across 6 safety & reasoning dimensions | M5 | R4 |
| 21 | Voice Latency Benchmarking | Automated measurement of STT, LLM, TTS, and end-to-end turnaround latency | M5 | R4 |
| 22 | 100% E2E Test Suite Pass | Complete verification of Tiers 1-4 tests from E2E Testing Track | M6 | Acceptance |
| 23 | Adversarial Coverage Hardening | White-box stress testing and edge-case hardening (Tier 5) | M6 | Project Pattern |
| 24 | Docker & Production Deployment Package | Multi-stage Dockerfiles and `docker-compose.yml` for full stack deployment | M7 | R4 |
| 25 | Documentation & Demo Video Package | Production README, API specs, secrets template, demo recording guidelines | M7 | R4 |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Backend Core & Database | Modular FastAPI architecture, settings, lifespan credential check, PostgreSQL models | none | DONE (70 backend tests, 62 E2E tests, verified clean audit) |
| M2 | Voice Pipeline | Gnani Prisma v2.5 STT, Timbre v2.5 TTS, VoiceOrchestrator end-to-end voice loop | M1 | DONE (257 backend tests, 62 E2E tests, verified clean audit) |
| M3 | Agricultural RAG & AI | ChromaDB RAG, ICAR/CIBRC corpus, crop disease vision, Open-Meteo weather service | M1 | DONE (458 backend tests, 62 live app E2E tests, verified clean audit) |
| M4 | Responsive Frontend | React + TypeScript + Tailwind dashboard, voice visualizer, chat, crop upload, weather | M1, M2, M3 | DONE (React + TS + Tailwind frontend, build exit code 0, unanimous APPROVE, verified clean audit) |
| M5 | Safety & Evaluation Suite | SafetyService, 105-question evaluation suite, latency benchmarking script | M2, M3 | DONE (105/105 eval passed, 515-line voice benchmark harness P95=792ms, 674 backend tests, unanimous APPROVE, verified clean audit) |
| M6 | Final Verification & Hardening | 100% E2E test pass (Phase 1) + Tier 5 Adversarial Coverage Hardening (Phase 2) | M4, M5, TEST_READY | DONE (62/62 E2E passed, 750 backend tests passed, 85% coverage, verified clean audit) |
| M7 | Deployment & Submission Package | Docker Compose, production configs, .env.example, demo script, GitHub docs | M6 | DONE (Production docker-compose.yml, DEMO_GUIDELINES.md 3-min showcase, sanitized .env.example templates, comprehensive README.md with 812 tests & architecture, 812/812 tests passed) |

## Interface Contracts
### Frontend ↔ Backend REST API (`/api/v1/`)
- **Voice Chat**: `POST /api/v1/voice/chat`
  - Input: `multipart/form-data` with `audio_file` (WAV/WebM), `farmer_id` (optional UUID), `latitude` (float), `longitude` (float).
  - Output: `audio/wav` binary stream with custom response headers: `X-Transcript` (URL-encoded Hindi text), `X-Response-Text` (URL-encoded Hindi response), `X-Cited-Sources` (JSON string of cited publications), `X-Latency-E2E-Ms` (float).
- **Text Chat**: `POST /api/v1/chat`
  - Input: JSON `{"farmer_id": "...", "query": "मेरी गेहूं की फसल में पीले धब्बे हैं", "latitude": 25.31, "longitude": 82.97}`
  - Output: JSON `{"conversation_id": "...", "reply": "...", "cited_sources": [{"title": "ICAR Wheat Guidelines", "authority": "ICAR", "year": 2024}], "safety_alert": null, "weather_advisory": "..."}`
- **Crop Disease Diagnosis**: `POST /api/v1/crop-disease`
  - Input: `multipart/form-data` with `image` (JPEG/PNG), `crop_hint` (optional string)
  - Output: JSON `{"crop": "Wheat", "disease": "Yellow Rust", "pathogen": "Puccinia striiformis", "severity": "Moderate", "organic_control": "...", "chemical_control": "...", "safety_warning": "...", "cited_guideline": "ICAR Wheat Crop Protection Manual"}`
- **Weather Advisory**: `GET /api/v1/weather?latitude=25.31&longitude=82.97`
  - Output: JSON `{"district": "Varanasi", "temp_c": 28.4, "humidity_pct": 65, "rain_prob_pct": 10, "spray_feasible": true, "advisory": "मौसम छिड़काव के अनुकूल है।"}`

### Backend Internal Provider Contracts (`backend/app/services/`)
- `STTService.transcribe(audio_bytes: bytes, filename: str) -> STTResult(transcript: str, language: str, latency_ms: float)`
- `TTSService.synthesize(text: str, voice: str = "Nalini") -> TTSResult(audio_bytes: bytes, format: str, latency_ms: float)`
- `RAGService.query(text: str, top_k: int = 3) -> list[DocumentChunk(content: str, metadata: dict)]`
- `VisionService.analyze_crop_image(image_bytes: bytes, mime_type: str) -> CropDiseaseAssessment`
- `WeatherService.get_advisory(lat: float, lon: float) -> WeatherSummary`
- `SafetyService.validate(query: str, proposed_response: str) -> SafetyVerdict(is_safe: bool, blocked_chemicals: list, warning: str, escalated: bool)`

## Code Layout
```
d:\AI\New folder\
├── backend/
│   ├── app/
│   │   ├── main.py                   # FastAPI lifespan, middleware, routers
│   │   ├── core/
│   │   │   ├── config.py             # Pydantic Settings & fail-fast credential validation
│   │   │   └── security.py           # Safe header propagation & secrets sanitation
│   │   ├── db/
│   │   │   ├── session.py            # Async engine & sessionmaker
│   │   │   └── models.py             # Farmer, Conversation, Message, QueryLog, Feedback
│   │   ├── services/
│   │   │   ├── stt_service.py        # Gnani Prisma v2.5 STT provider
│   │   │   ├── tts_service.py        # Gnani Timbre v2.5 TTS provider
│   │   │   ├── llm_service.py        # Grounded agricultural reasoning engine
│   │   │   ├── rag_service.py        # ChromaDB + SentenceTransformers store
│   │   │   ├── vision_service.py     # Gemini multimodal plant pathology
│   │   │   ├── weather_service.py    # Open-Meteo agricultural conditions
│   │   │   ├── safety_service.py     # CIBRC banned pesticides & KCC escalation
│   │   │   └── voice_orchestrator.py # End-to-end voice loop coordinator
│   │   ├── api/
│   │   │   └── v1/                   # Routers for voice, chat, vision, weather, history
│   │   └── knowledge_base/
│   │       ├── data/                 # Curated ICAR, CIBRC, SAU publications
│   │       └── indexer.py            # Knowledge base ingestion & indexing script
│   ├── tests/                        # Backend unit & integration test suites
│   ├── requirements.txt              # Complete Python dependencies
│   └── Dockerfile                    # Production backend container build
├── frontend/
│   ├── src/
│   │   ├── components/               # Dashboard, BigMicButton, Visualizer, Chat, Upload, Weather
│   │   ├── services/                 # Frontend API client (points to /api/v1/)
│   │   ├── App.tsx                   # Main layout and view coordination
│   │   └── main.tsx                  # React entry point
│   ├── package.json
│   ├── tailwind.config.js
│   ├── vite.config.ts
│   └── Dockerfile                    # Multi-stage Nginx container build
├── evaluation/
│   ├── dataset/
│   │   └── agricultural_eval_105.json# 105 agricultural safety & reasoning questions
│   ├── run_eval.py                   # Automated benchmark runner & latency analyzer
│   └── eval_results.json             # Execution results and benchmark report
├── tests/
│   └── e2e/                          # Opaque-box E2E test suite (Tiers 1-4)
├── docker-compose.yml                # Production orchestration (backend, frontend, db, chromadb)
├── .env.example                      # Complete environment configuration template
├── README.md                         # Submission documentation and challenge guide
├── PROJECT.md                        # Master project specification
├── TEST_INFRA.md                     # E2E Testing architecture & catalog
└── TEST_READY.md                     # E2E Testing completion attestation
```
