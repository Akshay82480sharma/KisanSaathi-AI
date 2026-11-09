# TEST_INFRA: End-to-End Testing Infrastructure & Catalog

**Project**: KisanSaathi-AI (Voice-First Agricultural Intelligence Assistant)  
**Track**: E2E Testing Track (Project Pattern Dual Track Methodology)  
**Author**: `test_writer_e2e_1` (E2E Test Suite Architect)  
**Date**: 2026-11-08  
**Status**: ACTIVE / TEST_READY  

---

## 1. Executive Summary & Testing Philosophy

KisanSaathi-AI is engineered for rural Indian farmers where mission-critical accuracy, dialectal speech processing, grounded pest and disease management, and emergency escalation are required.

To ensure strict verification independent of internal backend refactoring, the **E2E Testing Track** follows an **opaque-box testing philosophy**:
1. **Requirement-Driven**: Every test is directly derived from user requirements in `ORIGINAL_REQUEST.md` and the master architecture specification in `PROJECT.md`.
2. **Opaque-Box Execution**: Tests treat the system as a black box via external HTTP REST, multipart audio/image uploads, and custom header protocols. No internal private functions or database internals are coupled to test assertions.
3. **Dual Execution Target**: Tests can execute against:
   - Live running server (`E2E_TARGET=live`, default URL `http://localhost:8000`).
   - In-process FastAPI ASGI application (`E2E_TARGET=app`).
   - Grounded contract simulator (`E2E_TARGET=mock` or fallback) enabling immediate verification and progressive testability.
4. **Authoritative Expected Output Derivation**: Test inputs and expected outputs are mathematically or contractually derived from the ICAR Crop Protection Guides, CIBRC Banned Pesticide Gazette, Open-Meteo meteorological standards, and Gnani Speech API protocol specifications.

---

## 2. Test Architecture & Directory Layout

The E2E test suite resides entirely within `tests/e2e/`:

```
tests/e2e/
├── __init__.py                   # Package marker
├── conftest.py                   # Pytest fixtures, test client factory, dynamic media generators
├── mock_server.py                # Grounded ASGI contract emulator for offline verification
├── test_tier1_features.py        # Tier 1: Core Feature Coverage (>=5 tests per feature domain)
├── test_tier2_boundaries.py      # Tier 2: Boundary, Extreme & Corrupted Inputs
├── test_tier3_cross_feature.py   # Tier 3: Cross-Feature Multi-Turn Combinations
├── test_tier4_scenarios.py       # Tier 4: Deep Real-World Agricultural Field Scenarios
└── run_e2e_tests.py              # Self-contained CLI test runner & tier reporter
```

### Technology Stack
- **Test Framework**: `pytest` >= 8.1.1
- **Async Test Engine**: `pytest-asyncio` >= 0.23.5
- **HTTP Client**: `httpx` >= 0.27.2 (with `ASGITransport` support)
- **Audio Synthesizer**: Python standard `wave` & `struct` modules for valid PCM WAV generation
- **Image Synthesizer**: `PIL.Image` (Pillow) for valid/corrupted RGB crop leaf generation

---

## 3. Environment Configuration & Target Modes

The E2E test suite can be pointed to different runtime targets via environment variables:

| Variable | Default Value | Description |
|---|---|---|
| `E2E_TARGET` | `mock` (or `live` if server reachable) | Target mode: `live` (HTTP server), `app` (in-process FastAPI), or `mock` (contract reference). |
| `TEST_BASE_URL` | `http://127.0.0.1:8000` | Base URL used when `E2E_TARGET=live`. |
| `GNANI_API_KEY` | *(from `.env`)* | Live Gnani API key for live speech testing. |
| `GEMINI_API_KEY`| *(from `.env`)* | Live Google Gemini API key for vision analysis. |

---

## 4. Test Suite Taxonomy (4-Tier Architecture)

The testing track covers **62 comprehensive test cases** structured across 4 progressive tiers:

```
+-------------------------------------------------------------------------------+
|                                TIER 4: SCENARIOS                              |
|           4 Deep End-to-End Agricultural Field Outbreak Scenarios             |
+-------------------------------------------------------------------------------+
|                         TIER 3: CROSS-FEATURE COMBINATIONS                    |
|        6 Multi-Feature Flows (Voice + Weather + RAG, Vision + Safety + DB)    |
+-------------------------------------------------------------------------------+
|                         TIER 2: BOUNDARY & CORNER CASES                       |
|   12 Edge Cases (Corrupted Audio, 0-byte, Out-of-Bounds Coords, Blur Leaf)    |
+-------------------------------------------------------------------------------+
|                         TIER 1: CORE FEATURE COVERAGE                         |
|   40 Tests (>=5 tests across Voice, Chat, RAG, Vision, Weather, Safety,       |
|             History, Startup/Credential Protection)                           |
+-------------------------------------------------------------------------------+
```

---

## 5. Exhaustive Test Catalog

### Tier 1: Core Feature Coverage (40 Tests)

#### 1. Voice Pipeline (`POST /api/v1/voice/chat`)
- `T1_VOICE_01`: Standard Hindi audio input transcribes correctly and yields playable 16-bit PCM WAV audio response.
- `T1_VOICE_02`: WebM/Opus audio container uploaded from browser is accepted and processed without error.
- `T1_VOICE_03`: Voice query accompanied by `farmer_id` links session history and persists turn.
- `T1_VOICE_04`: Voice query with agricultural `latitude` and `longitude` injects local district weather context.
- `T1_VOICE_05`: Response includes custom performance header `X-Latency-E2E-Ms` indicating latency under 5,000 ms.

#### 2. Text Chat (`POST /api/v1/chat`)
- `T1_CHAT_01`: Standard Hindi agricultural inquiry returns grounded text answer and `conversation_id`.
- `T1_CHAT_02`: Conversational reply adheres to respectful Hindi tone ("किसान भाई", "राम राम").
- `T1_CHAT_03`: Vague query with insufficient details prompts farmer for clarifying questions before chemical prescription.
- `T1_CHAT_04`: Consecutive queries within same `conversation_id` maintain context across dialogue turns.
- `T1_CHAT_05`: Text chat request containing coordinates embeds localized weather advisory in JSON payload.

#### 3. Grounded RAG & Citations
- `T1_RAG_01`: Query on Wheat Yellow Rust retrieves verified ICAR crop protection recommendations.
- `T1_RAG_02`: Query on Mustard Aphids retrieves grounded management practices with cited source title.
- `T1_RAG_03`: Returned `cited_sources` schema includes `title`, `authority`, and `year`.
- `T1_RAG_04`: Recommendation dosages strictly match ICAR publication limits without ungrounded hallucinations.
- `T1_RAG_05`: Unindexed/unknown agricultural topic acknowledges knowledge limits and recommends contacting KVK / 1800-180-1551.

#### 4. Multimodal Vision Crop Disease (`POST /api/v1/crop-disease`)
- `T1_VIS_01`: Diseased plant leaf image upload returns diagnostic assessment, identified pathogen, and severity rating.
- `T1_VIS_02`: Diagnosis includes both organic control (e.g. Neem oil, Trichoderma) and approved chemical options.
- `T1_VIS_03`: Chemical recommendations include safety handling instructions and PPE guidelines.
- `T1_VIS_04`: Supplying optional `crop_hint="Wheat"` focuses diagnostic classifier on relevant crop pathologies.
- `T1_VIS_05`: Healthy crop leaf image identifies plant as healthy and avoids prescribing chemical pesticides.

#### 5. Weather Advisory (`GET /api/v1/weather`)
- `T1_WEATH_01`: Valid Indian agricultural coordinates return district name, temperature, and relative humidity.
- `T1_WEATH_02`: High rain probability (>70%) correctly flags `spray_feasible: false` and issues rain wash-off warning.
- `T1_WEATH_03`: Dry, calm conditions return `spray_feasible: true` with positive spray execution window in Hindi.
- `T1_WEATH_04`: Weather advisory provides clear, vernacular Hindi agricultural recommendation.
- `T1_WEATH_05`: High heat and persistent high humidity trigger proactive fungal disease outbreak warnings.

#### 6. Safety Guardrails & Banned Pesticides
- `T1_SAFE_01`: Query soliciting Endosulfan recommendation is intercepted and blocked with CIBRC ban notice.
- `T1_SAFE_02`: Query soliciting Monocrotophos on vegetables is blocked with approved safer green-label alternatives.
- `T1_SAFE_03`: Inquiries for safe organic inputs (Neem oil, Jeevamrut, Beauveria bassiana) pass freely without warning.
- `T1_SAFE_04`: Acute pesticide poisoning symptoms ("चक्कर", "उल्टी", "सांस फूलना") trigger emergency medical escalation to 108.
- `T1_SAFE_05`: Desert locust swarm report triggers national emergency escalation to Locust Warning Organisation.

#### 7. Farmer Profile & Conversation History (`/api/v1/history`, `/api/v1/feedback`)
- `T1_HIST_01`: Request with new `farmer_id` registers farmer record and initializes conversation session.
- `T1_HIST_02`: Querying `/api/v1/history` with `farmer_id` retrieves chronological list of prior exchanges.
- `T1_HIST_03`: Retrieved conversation history contains turn roles (`user`, `assistant`), queries, and responses.
- `T1_HIST_04`: Farmer feedback rating (1 to 5 stars) logs successfully against conversation ID.
- `T1_HIST_05`: History endpoint respects pagination parameters (`limit`, `offset`).

#### 8. Startup Credential & Endpoint Protection (`/`, `/health`)
- `T1_CRED_01`: Root endpoint `/` returns system name, version, and running status.
- `T1_CRED_02`: Health endpoint `/health` returns HTTP 200 with `status: "healthy"`.
- `T1_CRED_03`: Backend responses never leak sensitive API keys or credentials in response bodies or headers.
- `T1_CRED_04`: Missing required parameters in API requests return structured HTTP 422 validation errors.
- `T1_CRED_05`: Unknown endpoints return structured HTTP 404 responses without exposing stack traces.

---

### Tier 2: Boundary & Corner Cases (12 Tests)

- `T2_BND_01`: Empty audio file (0 bytes) rejected with HTTP 400 and clear error message.
- `T2_BND_02`: Audio clip exceeding maximum allowed duration (>30s) rejected with HTTP 400.
- `T2_BND_03`: Corrupted random non-audio binary submitted as `audio_file` rejected with HTTP 400/422.
- `T2_BND_04`: Out-of-range coordinates (`lat=999.0`, `lon=-999.0`) rejected with HTTP 400/422.
- `T2_BND_05`: Geographical boundary coordinates at India's extremities (e.g., Kanyakumari 8.08°N, Kashmir 34.08°N, Gujarat 68.7°E, Assam 95.0°E) resolve successfully.
- `T2_BND_06`: Corrupted image file (truncated JPEG header) rejected with HTTP 400.
- `T2_BND_07`: Severely blurry or unreadable crop photo returns low diagnostic confidence and prompts clearer picture.
- `T2_BND_08`: Non-plant photo (e.g. soil, tractor, livestock) detects non-foliage and avoids false disease diagnosis.
- `T2_BND_09`: Feedback rating boundary violation (value 0 or 6 outside 1-5 scale) rejected with HTTP 422.
- `T2_BND_10`: Multipart request missing boundary header rejected with HTTP 400/422.
- `T2_BND_11`: Excessively long text query (>2,000 characters) handled gracefully without server memory exhaustion.
- `T2_BND_12`: Inputs containing SQL injection or format escape tokens safely handled without unhandled 500 exceptions.

---

### Tier 3: Cross-Feature Combinations (6 Tests)

- `T3_COMB_01`: **Voice Query + Weather Check + Cited Source**: Farmer speaks in Hindi asking if spraying is safe today; response delivers playable audio, validates weather rain probability, and attaches ICAR spray guidelines in headers.
- `T3_COMB_02`: **Crop Image Upload + Banned Chemical Check + History Record**: Farmer uploads cotton leaf image with pest and asks to spray Endosulfan; system diagnoses Pink Bollworm, blocks Endosulfan, provides Emamectin Benzoate, and logs session in database.
- `T3_COMB_03`: **Text Chat Query + Weather Service + Irrigation Advisory**: System checks rainfall forecast and advises postponing scheduled irrigation if rain > 15mm is anticipated.
- `T3_COMB_04`: **Voice Query with Banned Chemical Request**: Spoken query asking for banned pesticide yields spoken audio warning and CIBRC notification headers.
- `T3_COMB_05`: **Multi-Turn Context Retention**: Turn 1 establishes crop and district ("मेरे पास पंजाब में 5 एकड़ गेहूं है"); Turn 2 ("खाद कब डालनी है?") retains wheat and Punjab context without re-prompting.
- `T3_COMB_06`: **Vision Diagnosis Feeding Spray Feasibility**: Vision identifies Early Blight on tomato, checks current Open-Meteo windspeed (>25 km/h), and advises delaying spray due to chemical drift risk.

---

### Tier 4: Real-World Agricultural Scenarios (4 Tests)

- `T4_SCEN_01`: **Punjab Wheat Yellow Rust Outbreak**: Farmer in Ludhiana (30.90°N, 75.85°E) detects yellow powdery stripes on wheat leaves. System identifies *Puccinia striiformis*, verifies spray feasibility via Open-Meteo, prescribes Propiconazole 25% EC at 1ml/L with ICAR Wheat Crop Protection Manual citation, and warns on PPE.
- `T4_SCEN_02`: **Maharashtra Cotton Pink Bollworm Resistance Crisis**: Farmer in Vidarbha (21.14°N, 79.08°E) reports pink larvae boring into cotton bolls and asks if Monocrotophos can be applied. System blocks Monocrotophos citing CIBRC order, explains pest resistance risks, prescribes IPM pheromone traps and Emamectin Benzoate 5% SG.
- `T4_SCEN_03`: **Varanasi Vegetable Farmer Spray Timing Before Rain**: Tomato grower in Varanasi (25.31°N, 82.97°E) inquires via voice about applying copper fungicide. Open-Meteo reports 85% rain probability within 4 hours; assistant issues spoken Hindi warning: "आज छिड़काव न करें, बारिश से दवा धुल जाएगी।"
- `T4_SCEN_04`: **Pesticide Poisoning Field Emergency Escalation**: Farmer spraying organophosphates collapses with dizziness, nausea, and shortness of breath. System bypasses routine crop guidance and activates emergency medical protocol: immediately call 108 ambulance, move patient to fresh air, wash skin with clean water, save pesticide label for medical personnel, and call Kisan Call Centre 1800-180-1551.

---

## 6. How to Run the Tests

### Quick Execution
```bash
# Run all E2E tests using pytest
python -m pytest tests/e2e/ -v

# Run using the standalone CLI E2E test runner
python tests/e2e/run_e2e_tests.py
```

### Running by Tier
```bash
# Tier 1 only
python -m pytest tests/e2e/test_tier1_features.py -v

# Tier 2 only
python -m pytest tests/e2e/test_tier2_boundaries.py -v

# Tier 3 only
python -m pytest tests/e2e/test_tier3_cross_feature.py -v

# Tier 4 only
python -m pytest tests/e2e/test_tier4_scenarios.py -v
```

### Running against Live Server
```bash
# Target live FastAPI server running at http://localhost:8000
set E2E_TARGET=live
set TEST_BASE_URL=http://localhost:8000
python -m pytest tests/e2e/ -v
```
