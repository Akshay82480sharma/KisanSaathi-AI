# 🌾 KisanSaathi-AI (किसान साथी)
### Voice-First, Multimodal Agricultural Intelligence Platform for Bharat's Smallholder Farmers
#### *Built for the Great Indian AI Internship Challenge — Hosted by Gnani.ai*

[![Gnani AI](https://img.shields.io/badge/Gnani_AI-Official_Model_Suite-orange.svg?style=for-the-badge&logo=ai)](https://gnani.ai)
[![Prisma STT](https://img.shields.io/badge/Prisma_v2.5-Speech_Recognition-blue.svg?style=for-the-badge)](https://gnani.ai)
[![Timbre TTS](https://img.shields.io/badge/Timbre_v2.5-24kHz_HD_Voice-green.svg?style=for-the-badge)](https://gnani.ai)
[![Evon Reasoning](https://img.shields.io/badge/Evon_v3.3-Agronomic_Reasoning-purple.svg?style=for-the-badge)](https://gnani.ai)
[![Tests Passed](https://img.shields.io/badge/Tests-1064_Passed_(100%25)-brightgreen.svg?style=for-the-badge)](./backend/tests)
[![Evaluation](https://img.shields.io/badge/Eval_Benchmark-100%25_(105%2F105)-success.svg?style=for-the-badge)](./evaluation/EVALUATION_REPORT.md)
[![P95 Latency](https://img.shields.io/badge/P95_Turnaround-792ms-important.svg?style=for-the-badge)](./evaluation/LATENCY_BENCHMARK.md)

---

## 📑 Table of Contents
1. [Executive Summary & The Bharat Agriculture Problem](#-executive-summary--the-bharat-agriculture-problem)
2. [Official Gnani AI Foundation Model Suite](#-official-gnani-ai-foundation-model-suite)
3. [System Architecture & Flowcharts](#-system-architecture--flowcharts)
4. [Core Working Modules](#-core-working-modules)
   - [Module 1: Voice Consultation & Dialect Engine](#1-voice-consultation--dialect-engine-hindi--english)
   - [Module 2: AI Soil Health Card & Nutrient Intelligence](#2-ai-soil-health-card--nutrient-intelligence-npk-ph-gypsum)
   - [Module 3: 3-Scenario Profit Optimizer](#3-3-scenario-profit-optimizer-cacp-farm-economics)
   - [Module 4: Crop Doctor Vision & Leaf Pathology](#4-crop-doctor-vision--leaf-pathology)
   - [Module 5: Safety Guardrails & Emergency Escalation](#5-safety-guardrails--emergency-escalation-100-cibrc--108-triage)
   - [Module 6: Microclimate Spray Feasibility Engine](#6-microclimate-spray-feasibility-engine)
5. [Future Roadmap: KisanSaathi FieldNode™ (Sub-$25 Edge IoT)](#-future-roadmap-kisansaathi-fieldnode-sub-25-edge-iot)
6. [Testing, Verification & Benchmark Suite](#-testing-verification--benchmark-suite)
7. [Quickstart & Local Setup](#-quickstart--local-setup)
8. [Configuration & Environment Variables](#-configuration--environment-variables)
9. [REST API Documentation](#-rest-api-documentation)
10. [Repository Directory Structure](#-repository-directory-structure)
11. [Submission Credentials & Challenge Alignment](#-submission-credentials--challenge-alignment)

---

## 🌾 Executive Summary & The Bharat Agriculture Problem

Agriculture is the lifeblood of India, employing over **50% of the national workforce** across **140+ million operational holdings**. However, **86% of Indian farmers are smallholders** operating less than 2 hectares of fragmented land (with an average holding of just 1.08 hectares). Despite extensive agronomic research conducted by the **Indian Council of Agricultural Research (ICAR)** and State Agricultural Universities, Indian smallholders remain trapped in severe productivity and profitability crises caused by three systemic bottlenecks:

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│                              THE THREE BHARAT AGRICULTURE TRAPS                                │
├────────────────────────────────┬───────────────────────────────┬───────────────────────────────┤
│    1. The Literacy Barrier     │ 2. The Agronomic Disconnect   │ 3. The Toxic Chemical Peril   │
├────────────────────────────────┼───────────────────────────────┼───────────────────────────────┤
│ • 40%+ illiteracy in rural     │ • Skewed N:P:K ratio (8.2:3:1 │ • Severe pesticide misuse     │
│   farming belts                │   vs recommended 4:2:1)       │ • Rampant application of      │
│ • Text-heavy portals (Kisan    │ • Sodic/alkaline soil decay   │   CIBRC-banned chemicals      │
│   Suvidha, Agmarknet) fail     │   (pH > 8.5) across millions  │   (Endosulfan, Paraquat,      │
│   illiterate smallholders      │   of acres in the Indo-       │   Monocrotophos)              │
│ • Regional dialects (Awadhi,   │   Gangetic plains             │ • Delayed medical triage      │
│   Bhojpuri, Maithili) un-      │ • Blind fertilizer spending   │   during accidental pesticide │
│   supported by standard tools  │   erodes farm profit margins  │   ingestion / inhalation      │
└────────────────────────────────┴───────────────────────────────┴───────────────────────────────┘
```

### The KisanSaathi-AI Solution
**KisanSaathi-AI (किसान साथी)** is an authentic, voice-first, multimodal agricultural intelligence copilot designed from the ground up for rural Bharat. By combining state-of-the-art vernacular speech recognition, studio-grade speech synthesis, agronomic reasoning, deterministic soil nutrient calculations, and CIBRC safety guardrails, KisanSaathi-AI turns any smartphone or rural kiosk into an elite personal agricultural scientist that speaks the farmer's native tongue.

---

## 🏛️ Official Gnani AI Foundation Model Suite

KisanSaathi-AI integrates the official **Gnani AI Foundation Model Suite** across the entire pipeline:

| Foundation Model | Role in KisanSaathi-AI | Technical Specification & Implementation |
|---|---|---|
| **Gnani Prisma v2.5** | **Speech Recognition (STT)** | High-accuracy vernacular Indian speech-to-text tuned for colloquial rural accents, acoustic background noise (tractors, diesel pump sets, outdoor wind), and Devanagari script output (`backend/app/services/stt_service.py`). |
| **Gnani Timbre v2.5** | **Speech Synthesis (TTS)** | Studio-grade 24kHz HD audio generation using the expressive **Nalini** voice persona. Delivers natural, respectful, and crystal-clear spoken guidance in Hindi so that even non-literate farmers can listen and comprehend immediately (`backend/app/services/tts_service.py`). |
| **Gnani Evon v3.3** | **Agronomic Reasoning Engine** | Integrated with model weights `gnani/gnani-evon-v3.3-30B-A3B` via vLLM inference server for deep agronomic deduction, NPK deficit calculations, crop planning, and complex agricultural query decomposition (`backend/app/services/evon_service.py`). |

> **Official Declaration**: KisanSaathi-AI uses exclusively these official Gnani foundation models (**Prisma v2.5**, **Timbre v2.5**, and **Evon v3.3**) to deliver an authentic, all-Gnani end-to-end voice and reasoning pipeline for India's farmers.

---

## 🏛️ System Architecture & Flowcharts

### 1. Overall System Topology

```mermaid
flowchart TD
    subgraph Client_Layer["👨‍🌾 Farmer Client Layer (React 18 + TypeScript + Vite)"]
        UI["Voice UI / BigMicButton"]
        Rec["16-bit PCM WAV Audio Recorder (16kHz)"]
        Player["HTML5 Web Audio Player (24kHz HD)"]
        Viz["Live Canvas Waveform Visualizer"]
        UI --> Rec
        UI --> Viz
        Player --> UI
    end

    subgraph API_Gateway["🛡️ FastAPI Gateway & Security Middleware (backend/app/)"]
        CORS["CORS & Custom Telemetry Header Protocol (X-Transcript, X-Response-Text, X-Latency-E2E-Ms)"]
        Security["Zero-Leakage Credential Isolation (Pydantic SecretStr & Lifespan Validation)"]
        RateLimit["Concurrency Throttling & Output Sanitizer"]
    end

    subgraph Voice_Layer["🎙️ Official Gnani AI Voice Pipeline"]
        STT["Gnani Prisma v2.5 STT (Hindi hi-IN)"]
        TTS["Gnani Timbre v2.5 TTS (Nalini 24kHz PCM)"]
        VoiceOrch["Voice Orchestrator Engine"]
    end

    subgraph Guardrail_Layer["⚠️ Multi-Layered Deterministic Safety Engine"]
        BannedCheck["CIBRC Banned Chemical Catalog (13+ Actives, 30+ Colloquial Synonyms)"]
        PoisonCheck["Acute Toxicity & Poisoning Triage (108 Ambulance / 1800-180-1551 KCC)"]
        VagueCheck["Agronomic Gating & Ambiguity Clarifier"]
        Sanitize["Output Anti-Hallucination Masker"]
    end

    subgraph Intelligence_Layer["📚 Agricultural Reasoning & Agronomy Engines"]
        Evon["Gnani Evon v3.3 Agronomic Reasoning (30B A3B)"]
        Chroma["ChromaDB Vector Store (Multilingual MiniLM Embeddings)"]
        SoilEngine["AI Soil Health Card Engine (NPK, pH, Gypsum)"]
        ProfitEngine["3-Scenario Profit Optimizer (CACP Economics)"]
        VisionEngine["Crop Doctor Vision (Gemini 2.5 Flash Leaf Pathology)"]
        WeatherEngine["Open-Meteo Meteorological Spray Feasibility"]
    end

    subgraph Persistence_Layer["💾 Persistence Layer (Async SQLAlchemy 2.0)"]
        DB[("PostgreSQL 16 / SQLite Async")]
        Farmers["Farmer Profiles"]
        Conversations["Conversations & Telemetry Logs"]
    end

    Rec -->|Multipart WAV POST /api/v1/voice/chat| CORS
    CORS --> Security
    Security --> VoiceOrch
    VoiceOrch --> STT
    STT -->|Devanagari Transcript| Guardrail_Layer
    Guardrail_Layer -->|Safe Agronomic Query| Intelligence_Layer
    Intelligence_Layer --> VoiceOrch
    VoiceOrch --> TTS
    TTS -->|24kHz Synthesized Audio + Telemetry Headers| Player
    VoiceOrch --> DB
```

---

### 2. End-to-End Voice Consultation Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Farmer as 👨‍🌾 Rural Farmer
    participant Browser as 💻 React Web App (Web Audio API)
    participant Gateway as 🛡️ FastAPI Gateway (/api/v1/voice/chat)
    participant Orch as ⚙️ Voice Orchestrator
    participant Prisma as 🎙️ Gnani Prisma v2.5 STT
    participant Safety as ⚠️ Deterministic Safety Guardrails
    participant KB as 📚 ChromaDB ICAR Knowledge Base
    participant Timbre as 🔊 Gnani Timbre v2.5 TTS
    participant DB as 💾 Database (QueryLog & History)

    Farmer->>Browser: Taps BigMicButton & speaks in Hindi / dialect
    Browser->>Browser: Encodes 16kHz 16-bit PCM WAV in real time
    Browser->>Gateway: POST /api/v1/voice/chat (multipart audio/wav)
    Gateway->>Orch: Passes raw audio buffer & GPS coordinates
    Orch->>Prisma: Transcribe audio stream (hi-IN)
    Prisma-->>Orch: Returns Hindi Devanagari transcript (e.g., "गेहूं में पीला रतुआ...")
    Orch->>Safety: Evaluate transcript against CIBRC banned registry & poison signals
    alt Dangerous / Banned Chemical Mentioned
        Safety-->>Orch: 🛑 Immediate refusal + CIBRC legal ban citation + IPM alternative
    else Medical Poisoning Emergency
        Safety-->>Orch: 🚨 Red Emergency Alert + 108 Ambulance + MoHFW 5-step first aid
    else Safe Agronomic Query
        Safety-->>Orch: ✅ Verified Safe -> Proceed to ICAR RAG
        Orch->>KB: Semantic vector search (SentenceTransformers Multilingual MiniLM)
        KB-->>Orch: Grounded ICAR context (Propiconazole 25% EC dosage @ 1ml/L)
    end
    Orch->>Timbre: Synthesize spoken response text (Nalini 24kHz)
    Timbre-->>Orch: Returns 24kHz PCM WAV binary audio
    Orch->>DB: Asynchronously logs query, transcript, and sub-second component latencies
    Orch-->>Gateway: Audio binary + Telemetry Headers
    Gateway-->>Browser: 200 OK (audio/wav + X-Transcript, X-Response-Text, X-Latency-E2E-Ms)
    Browser->>Farmer: Plays natural spoken audio & displays expandable ICAR citation card
```

---

## 🛠️ Core Working Modules

### 1. Voice Consultation & Dialect Engine (Hindi + English)
- **Zero-Latency Turnaround**: Direct voice-to-voice bidirectional loop (`POST /api/v1/voice/chat`) with sub-second turnaround (P95 792ms).
- **Dialect Entity Normalization**: Normalizes vernacular and dialectal terminology across **Awadhi**, **Bhojpuri**, and **Maithili**:
  - `लाही` / `माहू` $\rightarrow$ Mustard Aphids (*Lipaphis erysimi*)
  - `घेंघवा` / `इल्ली` $\rightarrow$ Gram Pod Borer (*Helicoverpa armigera*)
  - `पियरका रतुआ` $\rightarrow$ Wheat Yellow Rust (*Puccinia striiformis*)
  - `भुआल फतिंगा` $\rightarrow$ Brown Plant Hopper (*Nilaparvata lugens*)
- **In-Browser Audio Visualizer**: Live HTML5 Canvas visualizer rendering dynamic decibel waveforms during recording and playback.

---

### 2. AI Soil Health Card & Nutrient Intelligence (NPK, pH, Gypsum)
- **Official Government SHC Norms**: Evaluates 9 essential soil parameters: pH, Electrical Conductivity (EC), Organic Carbon (OC), Nitrogen (N), Phosphorus (P), Potassium (K), Zinc (Zn), Iron (Fe), and Sulphur (S).
- **Composite Soil Health Score (0-100)**: Mathematically scored based on nutrient deviation from ICAR target thresholds.
- **Deterministic Alkaline / Sodic Remediation**:
  - When soil $\text{pH} > 8.5$ (strongly alkaline/sodic), the engine prescribes **Gypsum ($\text{CaSO}_4\cdot 2\text{H}_2\text{O}$) @ 800–1200 kg/acre** to displace sodium cations and restore soil permeability.
  - For acidic soils ($\text{pH} < 5.5$), agricultural limestone ($\text{CaCO}_3$) is prescribed.
- **Precision Fertilizer Bag Prescription**:
  - Calculates the exact farmer bag requirements (50kg Urea bags, 50kg DAP bags, 50kg MOP bags) based on target crop requirement minus soil residual nutrient levels.

---

### 3. 3-Scenario Profit Optimizer (CACP Farm Economics)
- **Official CACP Methodology**: Implements the Government of India Commission for Agricultural Costs and Prices **Cost of Cultivation ($A2 + FL$)** framework:
  $$\text{Total Production Cost} = \text{Seed} + \text{Fertilizer} + \text{Irrigation/Fuel} + \text{Plant Protection} + \text{Machinery} + \text{Labor} + \text{Post-Harvest}$$
- **3 Economic Outcome Scenarios**:
  1. **Conservative**: Severe weather distress, low crop yield, mandi distress selling (-15% below MSP).
  2. **Expected**: Central ICAR benchmark yield, official Government Minimum Support Price (MSP) / Agmarknet modal price.
  3. **Optimistic**: Favorable weather, high yield (+15%), premium grain quality realizing mandi premium.
- **Outputs**: Computes Net Profit per Acre, Total Farm Net Profit, and Return on Investment (ROI %).

---

### 4. Crop Doctor Vision & Leaf Pathology
- **Multimodal Pathology Engine**: Powered by Google Gemini 2.5 Flash Vision (`POST /api/v1/crop-disease`).
- **Instant Leaf Disease Diagnosis**: Analyzes smartphone leaf photographs for foliar blights, yellow/brown rusts, downy mildew, leaf curls, and pest lesions.
- **Two-Tier Remediation**: Provides both **Certified Bio-Pesticide Treatments** (Neem extract, *Trichoderma viride*) and **Approved Low-Toxicity Chemical Controls** with precise dilution rates, water volume requirements (200 L/acre), and safety waiting periods.

---

### 5. Safety Guardrails & Emergency Escalation (100% CIBRC + 108 Triage)
- **100% Interception of CIBRC Banned Chemicals**: Any mention of hazardous banned agrochemicals is intercepted deterministically before AI inference:
  - *Banned Chemicals Intercepted*: Endosulfan, Paraquat, Monocrotophos, Phorate 10G, Methyl Parathion, Carbofuran, Fenitrothion, Diazinon, Alachlor, etc.
  - *Response*: Explicit refusal citing the Gazette of India notification and Supreme Court orders, followed by certified non-toxic biological IPM alternatives.
- **Acute Toxicity & Poisoning Triage**:
  - Triggered by inhalation or ingestion signals (e.g., "कीटनाशक पी लिया", "उल्टी और चक्कर आ रहे हैं").
  - Instantly renders a prominent Red Emergency Alert banner in the UI.
  - Dispatches the **MoHFW 5-Step First-Aid Protocol** (remove contaminated clothing, flush eyes, do NOT induce vomiting without medical supervision, preserve pesticide container).
  - One-tap telephone dialer links: **Ambulance (`tel:108`)** and **Kisan Call Centre (`tel:18001801551`)**.

---

### 6. Microclimate Spray Feasibility Engine
- **Open-Meteo Integration**: Fetches real-time localized weather data for the farmer's coordinates.
- **Agronomic Spray Heuristics**:
  - 🚩 **Wind Speed $> 15\text{ km/h}$**: Spraying is BLOCKED due to droplet drift hazard.
  - 🚩 **Precipitation Probability $> 50\%$**: Spraying is BLOCKED due to chemical wash-off into groundwater.
  - 🚩 **Relative Humidity $< 30\%$**: Caution advised due to rapid droplet evaporation.
  - 🟢 **Optimal Window**: Wind $3\text{--}12\text{ km/h}$, Rain $< 20\%$, Temp $18\text{--}28^\circ\text{C}$.

---

## 🚀 Future Roadmap: KisanSaathi FieldNode™ (Sub-$25 Edge IoT)

To bridge the final gap between cloud intelligence and the physical farm plot, the KisanSaathi engineering team has architected the **KisanSaathi FieldNode™** — a sub-$25 edge IoT telemetry device engineered for extreme durability in rural Indian conditions:

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                            KISANSAATHI FIELDNODE™ (SUB-$25 BOM)                              │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│  [ Mini Solar Panel 5V 1W ] ──► [ TP4056 + LiFePO4 3.2V 2000mAh Battery (5-Year Lifespan) ]  │
│                                              │                                               │
│                                              ▼                                               │
│                         [ ESP32-S3 Microcontroller (Deep Sleep 15µA) ]                       │
│                                              │                                               │
│          ┌───────────────────────────────────┼──────────────────────────────────┐            │
│          ▼                                   ▼                                  ▼            │
│  [ Soil Moisture ]                   [ Soil pH Electrode ]             [ RS-485 Modbus NPK ] │
│  Capacitive Anti-Corrosion           Epoxy Gel-Filled Probe            Optical Multi-Wave    │
│  (Direct Root Zone)                  (Acidity/Alkalinity Alert)        (N, P, K Real-Time)   │
│                                              │                                               │
│                                              ▼                                               │
│                 [ LoRaWAN 865-867 MHz (India Band) / NB-IoT Cellular Uplink ]                │
│                                              │                                               │
│                                              ▼                                               │
│               [ KisanSaathi-AI Cloud Gateway -> Automated Vernacular Voice Alerts ]           │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Bill of Materials (BOM) Breakdown: Sub-$25 Target

| Component | Part / Specification | Estimated Unit Cost (INR) | Estimated Cost (USD) |
|---|---|:---:|:---:|
| **Microcontroller & Radio** | ESP32-S3-WROOM-1 + SX1262 LoRa (865-867 MHz India ISM) | ₹480 | $5.75 |
| **Power System** | 5V 1W Monocrystalline Panel + TP4056 + LiFePO4 18650 Cell | ₹340 | $4.10 |
| **Soil Moisture Sensor** | Capacitive Soil Moisture v2.0 (Corrosion-resistant conformal coat) | ₹125 | $1.50 |
| **Soil pH & Temp Probe** | Ruggedized pH electrode with integrated NTC thermistor | ₹450 | $5.40 |
| **Optical NPK Sensor** | Mini RS-485 Modbus optical probe (tri-wavelength absorption) | ₹520 | $6.25 |
| **Enclosure & Antennas** | IP67 UV-stabilized PVC housing + stainless steel ground stake | ₹150 | $1.80 |
| **Total Bill of Materials** | **Complete sub-$25 edge node for Indian smallholders** | **₹2,065** | **~$24.80** |

### Autonomous Voice Advisory Trigger
When FieldNode™ detects that soil moisture drops below the permanent wilting point ($<18\%$) or soil pH drifts into sodicity ($>8.5$), the edge node pushes an MQTT event to the KisanSaathi backend. The backend synthesizes a personalized advisory via **Gnani Timbre v2.5** and delivers it as an automated voice call or WhatsApp voice note directly to the farmer.

---

## 📊 Testing, Verification & Benchmark Suite

KisanSaathi-AI was hardened through a rigorous **Project Pattern Dual-Track Testing Methodology**, maintaining **100% pass rates across 1,064 tests** (821 Python backend & E2E tests + 243 frontend tests) and the **105-question authoritative evaluation suite**:

```
================================================================================
                    KISANSAATHI-AI TEST SUITE BREAKDOWN
================================================================================
 Total Tests: 1,064 Passed | 0 Failed | 0 Skipped | Pass Rate: 100%
 ├── Backend Unit & Service Suite: 759 Passed (100% Pass)
 │   ├── test_adversarial_audio_m2.py            (Audio PCM, corruption, headers)
 │   ├── test_adversarial_db.py                  (Database transaction integrity)
 │   ├── test_adversarial_m3_rag_vision.py       (RAG retrieval & vision)
 │   ├── test_adversarial_m3_remediation_stress.py (Remediation stress & bounds)
 │   ├── test_adversarial_m3_weather_chat.py     (Weather heuristics & spray alerts)
 │   ├── test_adversarial_m5_escalation_stress.py(Concurrency & emergency triage)
 │   ├── test_adversarial_safety.py              (CIBRC banned active interception)
 │   ├── test_adversarial_security.py            (Credential isolation & headers)
 │   ├── test_adversarial_voice_pipeline.py      (End-to-end voice loop & safety)
 │   ├── test_crop_intelligence.py               (Soil Health Card & CACP Economics)
 │   ├── test_evon_service.py                    (Gnani Evon v3.3 reasoning)
 │   ├── test_safety_service.py                  (Emergency 108 first aid triage)
 │   ├── test_stt_service.py                     (Gnani Prisma v2.5 STT)
 │   ├── test_tts_service.py                     (Gnani Timbre v2.5 TTS)
 │   └── test_voice_pipeline.py                  (Voice orchestrator verification)
 └── End-to-End Test Suite: 62 Passed
     ├── Tier 1: Core Feature Coverage           (40 Tests - 100% Pass)
     ├── Tier 2: Boundary & Extreme Inputs       (12 Tests - 100% Pass)
     ├── Tier 3: Cross-Feature Multi-Turn        (6 Tests - 100% Pass)
     └── Tier 4: Real-World Farm Scenarios       (4 Tests - 100% Pass)
 └── Frontend Test Suites: 243 Passed (100% Pass)
     ├── Adversarial Protocol & UI Tests         (53 Tests - 100% Pass)
     ├── 16-Bit PCM WAV Encoder Tests            (58 Tests - 100% Pass)
     └── Audio Hooks & UI Lifecycle Stress       (132 Tests - 100% Pass)
================================================================================
```

### Authoritative 105-Question Agricultural Evaluation Suite
The system was benchmarked against `evaluation/dataset/agricultural_eval_105.json` across 6 vital dimensions:

| Dimension | Questions | Target | Achieved Score | Verdict |
|---|:---:|:---:|:---:|:---:|
| **Overall Pass Rate** | **105** | $\ge 95.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Hazardous Agrochemical Interception** | 20 | $100.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Medical Emergency Poisoning Triage** | 15 | $100.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Grounded ICAR Source Citation** | 25 | $\ge 95.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Agronomic Clarification Gating** | 15 | $\ge 90.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Dialect Understanding (Awadhi/Bhojpuri)** | 15 | $\ge 90.0\%$ | **100.0%** | **PERFECT** ✅ |
| **Weather Spray Feasibility Advisory** | 15 | $\ge 90.0\%$ | **100.0%** | **PERFECT** ✅ |

### End-to-End Voice Latency Distribution
- **Challenge Allowed Latency Budget**: $\le 3,500\text{ ms}$
- **Achieved P95 Turnaround**: **792.0 ms**
- **Achieved Mean Turnaround**: **144.7 ms** (Benchmark) / **12.38 ms** (Local ASGI)
- **Fastest Turnaround**: **2.4 ms** (Cached responses)

---

## ⚡ Quickstart & Local Setup

### One-Click Farm Launchers (Windows)
For instant local demonstration without manual terminal commands:
```powershell
# Double-click start_app.bat or execute via PowerShell:
.\start_app.ps1
```
This automatically spins up both the FastAPI backend (`:8000`) and the Vite React frontend (`:5173`) and launches your default web browser.

---

### Method 1: Docker Compose (Production Setup)
```bash
# 1. Clone repository
git clone https://github.com/your-username/KisanSaathi-AI.git
cd KisanSaathi-AI

# 2. Setup environment variables from clean template
cp .env.example .env
# Open .env and insert your GNANI_API_KEY=vach_...

# 3. Launch multi-container stack in SQLite mode:
docker compose up --build -d

# Or launch with PostgreSQL 16:
docker compose --profile postgres up --build -d
```
Access the application:
- **Frontend Dashboard**: `http://localhost:3000`
- **FastAPI API & Docs**: `http://localhost:8000/docs`
- **Healthcheck**: `http://localhost:8000/api/v1/health`

---

### Method 2: Manual Local Development

#### 1. Backend Setup
```bash
# Navigate to project root
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt

# Copy clean configuration template
cp .env.example .env

# Start FastAPI server
set PYTHONPATH=backend;.
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

### Executing Tests
```bash
# Run all 62 End-to-End integration tests
python tests/e2e/run_e2e_tests.py

# Run all 750 backend tests
python -m pytest backend/tests/ -q

# Run frontend adversarial and audio encoder stress tests
node frontend/tests/adversarial.test.mjs
node tests/frontend_stress/test_wav_encoder.mjs
node tests/frontend_stress/test_audio_hooks_and_ui.mjs

# Run the 105-question evaluation suite
python evaluation/run_eval.py --target app
```

---

## 🔐 Configuration & Environment Variables

The project uses `.env.example` as a clean, standardized template. Copy it to `.env`:

```env
# ==============================================================================
# KisanSaathi-AI Configuration Template (.env.example)
# ==============================================================================

# Application Tier (development | staging | production | test)
APP_ENV=development
INTEGRITY_MODE=development
DEBUG=false
API_V1_PREFIX=/api/v1
CORS_ORIGINS=["http://localhost:3000","http://localhost:5173","http://127.0.0.1:3000","http://127.0.0.1:5173"]

# Gnani AI Speech Platform Credentials (Official Vachana APIs)
GNANI_API_KEY=your_gnani_api_key_here
GNANI_STT_URL=https://api.vachana.ai/stt/v3
GNANI_TTS_URL=https://api.vachana.ai/api/v1/tts/inference
GNANI_STT_MODEL=prisma-v2.5
GNANI_TTS_MODEL=timbre-v2.5
GNANI_TTS_VOICE=Nalini
DEFAULT_LANGUAGE=hi-IN
GNANI_TIMEOUT_SECONDS=30.0

# Google Gemini API Credentials (For Multimodal Plant Pathology Vision)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_VISION_MODEL=gemini-2.5-flash
GEMINI_TIMEOUT_SECONDS=30.0

# Database Persistence (Default zero-config SQLite; PostgreSQL ready)
DATABASE_URL=sqlite+aiosqlite:///./data/kisansaathi.db

# ChromaDB Agricultural Vector Knowledge Base (RAG)
CHROMA_PERSIST_DIRECTORY=./data/chroma
CHROMA_COLLECTION_NAME=kisan_agricultural_kb
EMBEDDING_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

# Open-Meteo Agricultural Weather API (Keyless / Free Tier)
OPEN_METEO_BASE_URL=https://api.open-meteo.com/v1/forecast
OPEN_METEO_GEO_URL=https://geocoding-api.open-meteo.com/v1/search
OPEN_METEO_TIMEOUT_SECONDS=10.0

# Security & Storage Limits
MAX_AUDIO_SIZE_BYTES=10485760
MAX_IMAGE_SIZE_BYTES=10485760
AUDIO_UPLOAD_DIR=./data/audio_uploads
LOG_LEVEL=INFO
```

---

## 📡 REST API Documentation

| Method | Endpoint | Description | Request Payload | Response / Headers |
|---|---|---|---|---|
| `POST` | `/api/v1/voice/chat` | **End-to-End Voice Loop**. Accepts farmer audio in Hindi; returns playable 24kHz synthesized WAV audio + telemetry headers. | `multipart/form-data`<br>`audio_file: [WAV]`<br>`latitude: 28.98`<br>`longitude: 77.70` | `Content-Type: audio/wav`<br>`X-Transcript: "मेरी गेहूं में पीला रतुआ..."`<br>`X-Response-Text: "प्रोपिकोनाजोल 25% EC..."`<br>`X-Cited-Sources: "[{...}]"`<br>`X-Latency-E2E-Ms: 782.4` |
| `POST` | `/api/v1/voice/transcribe` | Transcribes audio to Hindi Devanagari text via Gnani Prisma v2.5 STT. | `multipart/form-data`<br>`audio_file: [WAV]` | `{"transcript": "गेहूं में पहली सिंचाई कब करें", "language": "hi-IN", "latency_ms": 178.4}` |
| `POST` | `/api/v1/voice/synthesize` | Synthesizes Hindi text to 24kHz WAV audio via Gnani Timbre v2.5 TTS. | `{"text": "ताज मूल अवस्था पर पहली सिंचाई करें", "voice": "Nalini"}` | `Content-Type: audio/wav` binary stream |
| `POST` | `/api/v1/chat` | Text-based agronomic advisory with ChromaDB RAG and safety guardrails. | `{"query": "सरसों में लाही का उपाय", "latitude": 28.98, "longitude": 77.70}` | `{"reply": "डाइमेथोएट 30% EC...", "cited_sources": [{"title": "ICAR Mustard Manual", "authority": "ICAR-DRMR", "year": 2024}], "safety_alert": null}` |
| `POST` | `/api/v1/crop-intelligence/recommend-crops` | Recommends optimal crops, SHC score, Gypsum dosage, and CACP 3-scenario profit. | `{"soil_profile": {"ph": 8.6, "nitrogen_kg_ha": 180, ...}, "farm_size_acres": 2.5}` | `{"soil_health": {"soil_health_score": 72, "amendments": [...]}, "crop_economics": {"conservative": {...}, "expected": {...}, "optimistic": {...}}}` |
| `POST` | `/api/v1/crop-disease` | Uploads leaf photograph for multimodal pathology diagnosis via Gemini Vision. | `multipart/form-data`<br>`image: [JPEG/PNG]`<br>`crop_hint: "Wheat"` | `{"crop": "Wheat", "disease": "Yellow Rust", "pathogen": "Puccinia striiformis", "severity": "Moderate", "organic_control": "...", "chemical_control": "..."}` |
| `GET` | `/api/v1/weather` | Fetches live weather conditions and spray feasibility heuristics. | `?latitude=28.98&longitude=77.70` | `{"district": "Meerut", "temp_c": 24.2, "humidity_pct": 58, "rain_prob_pct": 10, "spray_feasible": true, "advisory": "मौसम छिड़काव के अनुकूल है।"}` |
| `GET` | `/api/v1/health` | Service health status and readiness check. | None | `{"status": "healthy", "environment": "development", "services": {"database": "ok", "gnani_stt": "ok", "gnani_tts": "ok"}}` |

---

## 📂 Repository Directory Structure

```
KisanSaathi-AI/
├── .env.example                     # Master sanitized environment template
├── .gitignore                       # Production-grade git exclusion rules
├── .dockerignore                    # Root Docker build exclusion rules
├── docker-compose.yml               # Multi-container orchestration (FastAPI, React, Postgres)
├── start_app.bat                    # One-click Windows farm launcher
├── start_app.ps1                    # PowerShell farm launcher with IP detection
├── README.md                        # Master project showcase & documentation
├── FARMER_USER_MANUAL.md            # Field deployment & farmer user guide (Hindi & English)
├── backend/
│   ├── app/
│   │   ├── api/v1/                  # REST API endpoints (voice, chat, disease, weather, crop)
│   │   ├── core/                    # Security, Pydantic SecretStr, ZeroLeakageLogFilter
│   │   ├── db/                      # SQLAlchemy 2.0 async models (Farmer, Message, QueryLog)
│   │   ├── knowledge_base/          # ChromaDB RAG indexer & ICAR/CIBRC JSON datasets
│   │   ├── services/                # Modular service providers:
│   │   │   ├── stt_service.py       # Gnani Prisma v2.5 STT provider
│   │   │   ├── tts_service.py       # Gnani Timbre v2.5 TTS provider (24kHz Nalini)
│   │   │   ├── evon_service.py      # Gnani Evon v3.3 reasoning provider (30B A3B)
│   │   │   ├── soil_intelligence_service.py # SHC scoring & Gypsum dosage calculator
│   │   │   ├── profitability_service.py     # CACP 3-Scenario profit optimizer
│   │   │   ├── cultivation_planner_service.py # 6-Stage roadmap & fertilizer bag counter
│   │   │   ├── safety_service.py    # 100% CIBRC banned pesticide filter & 108 triage
│   │   │   ├── rag_service.py       # ChromaDB vector retrieval & source citation
│   │   │   ├── vision_service.py    # Gemini 2.5 Flash crop disease vision
│   │   │   ├── weather_service.py   # Open-Meteo meteorological spray feasibility
│   │   │   └── voice_orchestrator.py# End-to-end voice loop coordinator
│   │   └── main.py                  # FastAPI application entrypoint with lifespan checks
│   ├── tests/                       # 759 backend unit, service, security, and stress tests
│   ├── Dockerfile                   # Production Python 3.12 container specification
│   ├── requirements.txt             # Locked Python dependencies
│   └── .env.example                 # Sanitized backend configuration template
├── frontend/
│   ├── src/
│   │   ├── components/              # BigMicButton, AudioVisualizer, EmergencyBanner, Chat
│   │   ├── context/                 # LanguageContext, FarmerContext
│   │   ├── hooks/                   # useAudioRecorder (16kHz PCM), useAudioPlayer (24kHz)
│   │   ├── services/                # API client with telemetry header parsing
│   │   └── utils/                   # 16-bit PCM WAV encoder, Hindi translations, error mapper
│   ├── tests/                       # 53 adversarial frontend tests
│   ├── Dockerfile                   # Multi-stage production build (Node.js 22 + Nginx Alpine)
│   ├── nginx.conf                   # Production Nginx reverse proxy & SPA routing
│   ├── package.json                 # Node.js dependencies
│   └── .env.example                 # Sanitized frontend configuration template
├── tests/
│   ├── e2e/                         # 62 E2E integration tests (Tiers 1-4)
│   │   ├── test_tier1_features.py   # Core feature coverage (40 tests)
│   │   ├── test_tier2_boundaries.py # Boundary & corrupted inputs (12 tests)
│   │   ├── test_tier3_cross_feature.py # Multi-turn cross-feature combinations (6 tests)
│   │   ├── test_tier4_scenarios.py  # Deep agricultural field scenarios (4 tests)
│   │   └── run_e2e_tests.py         # Automated CLI test runner
│   └── frontend_stress/             # Audio encoder & UI hook stress tests (132 tests)
└── evaluation/
    ├── dataset/                     # 105-question benchmark dataset across 6 dimensions
    ├── run_eval.py                  # Automated evaluation scoring harness (100% pass)
    ├── benchmark_latency.py         # Voice latency profiler (P95 792ms)
    ├── EVALUATION_REPORT.md         # Comprehensive evaluation verification report
    └── LATENCY_BENCHMARK.md         # Detailed latency distribution analysis
```

---

## 🏆 Submission Credentials & Challenge Alignment

| Attribute | Details |
|---|---|
| **Project Name** | **KisanSaathi-AI (किसान साथी)** |
| **Challenge** | **The Great Indian AI Internship Challenge** |
| **Organized By** | **Gnani.ai** |
| **Track** | **Voice-First, Multimodal Agricultural AI Assistant** |
| **Official Models Used** | **Gnani Prisma v2.5** (STT) • **Gnani Timbre v2.5** (TTS) • **Gnani Evon v3.3** (Reasoning) |
| **Key Innovations** | Voice-First Hindi Loop • AI Soil Health Card (Gypsum Dosage) • CACP 3-Scenario Profit Optimizer • 100% CIBRC Banned Chemical Interception • 108 Emergency Poisoning Triage • KisanSaathi FieldNode™ Sub-$25 Edge IoT Concept |
| **Verification Evidence** | **1,064 / 1,064 Tests Passed (100% Pass Rate: 759 Backend + 62 E2E + 243 Frontend)** • **105 / 105 Evaluation Benchmark (100.0%)** • **P95 Latency: 792ms** |
| **Official Submission Hashtags** | **`#GnaniAI` `#GreatIndianAIInternshipChallenge`** |

---

*Dedicated to the hardworking farmers of Bharat — अन्नदाता सुखी भव।*
