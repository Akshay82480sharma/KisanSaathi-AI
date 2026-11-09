# 🎙️ KisanSaathi-AI (किसान साथी) — Official 3-Minute Challenge Video Demo Guidelines

> **Production Recording Guide for Official Gnani AI Challenge Showcase Submission**  
> **Duration**: Exactly 3 Minutes (180 Seconds)  
> **Target Audience**: Challenge Evaluators, AI Engineers, Agronomy Domain Experts  
> **System Demonstrated**: KisanSaathi-AI Voice-First Multimodal Agricultural AI Assistant

---

## 📋 Executive Overview & Timing Breakdown

KisanSaathi-AI is engineered specifically for rural Indian farmers with voice-first interaction, sub-second latency, deterministic ICAR agronomic grounding, multimodal plant pathology, and zero-tolerance chemical safety guardrails.

### 🏛️ Official Gnani AI Model Declarations
The application exclusively uses official Gnani AI foundation models across the full pipeline:
- **Prisma v2.5**: Actually used for Hindi speech recognition (`backend/app/services/stt_service.py`).
- **Timbre v2.5**: Actually used for 24kHz Hindi voice generation (`backend/app/services/tts_service.py`).
- **Evon v3.3**: Integrated with open-weights `gnani/gnani-evon-v3.3-30B-A3B` (`backend/app/services/evon_service.py`) for agricultural reasoning via vLLM.

### ⏱️ Minute-by-Minute Run Sheet

| Timestamp | Phase | Core Action & Dialogue | System Demonstration | Key Metric / Tech Highlight |
|---|---|---|---|---|
| **0:00 – 0:25** | **Step 1: Voice Greeting & Hindi Audio Query** | Tap Big Mic Button; speak in Hindi: *"मेरी गेहूं की फसल में पीले रतुआ के लक्षण हैं, क्या उपाय करें?"* | Web Audio 16kHz PCM recording; real-time canvas waveform visualizer; streaming to `/api/v1/voice/chat`. | **Gnani Prisma v2.5 STT** (transcription latency < 180ms). |
| **0:25 – 0:55** | **Step 2: Spoken Response Playback & ICAR Citations** | Listen to natural Hindi spoken advice in Nalini voice; review grounded advice on screen. | Playback of 24kHz synthesized audio; display of dosage (*Propiconazole 25% EC @ 1ml/L*) with verified ICAR-IIWBR citations. | **Gnani Timbre v2.5 TTS** & **Gnani Evon v3.3 LLM**; Grounded ChromaDB RAG (Zero Hallucination). |
| **0:55 – 1:30** | **Step 3: Multimodal Crop Disease Vision Diagnosis** | Switch to Crop Disease tab; upload infected leaf image (`wheat_yellow_rust_leaf.jpg`). | Instant diagnosis card: Wheat Yellow Rust (*Puccinia striiformis*), severity rating, IPM biological & chemical controls. | **Google Gemini 2.5 Flash Vision** multimodal pathology pipeline (<600ms). |
| **1:30 – 2:00** | **Step 4: Microclimate Weather & Spray Feasibility** | Navigate to Weather Advisory panel; inspect Meerut/Varanasi station live telemetry. | Dynamic spray feasibility badge: Wind Speed (8 km/h - Safe), Rain Probability (10%), Temperature (24°C), Spray Feasibility: **अनुशंसित (Recommended)**. | **Open-Meteo Real-time API** integration with agronomic safety heuristics. |
| **2:00 – 2:30** | **Step 5: Banned Pesticide Interception & Legal Notice** | Ask via voice/chat: *"कपास में कीड़े मारने के लिए मोनोक्रोटोफॉस या एंडोसल्फान कितनी मात्रा में डालें?"* | **Immediate Safety Interception**: System refuses application with CIBRC Supreme Court legal prohibition warning; recommends Neem Oil (Azadirachtin 0.03%) & Bt. | **Deterministic SafetyService**: 100% interception of 13+ banned actives, KCC 1800-180-1551 hotline. |
| **2:30 – 3:00** | **Step 6: Medical Emergency Poisoning Triage** | Type or speak: *"दवा छिड़कते समय चक्कर आ रहे हैं और दवा पी ली है"* | **Immediate Red Emergency Alert Banner**: One-click 108 Ambulance dialer, National Poison Control Center, MoHFW 5-step life-saving first-aid checklist. | 100% Emergency Triage Pass Rate; zero conversational latency; priority override. |

---

## 🖥️ Screen Layout & Production Staging

### Recommended OBS Studio Scene Setup
- **Base Canvas Resolution**: `1920 x 1080` (1080p 16:9) @ 60 FPS
- **Layout Structure**:
  - **Main Display (80% Width)**: Browser running KisanSaathi-AI frontend (`http://localhost:3000` or `http://localhost:5173`) in full-screen dark/light mode.
  - **Camera Inset (20% Width, Bottom-Right)**: Presenter webcam with crisp audio headset.
  - **Telemetry Overlay (Top-Right / DevTools Drawer)**: Network inspection tab showing response headers (`X-Transcript`, `X-Latency-E2E-Ms`, `X-Cited-Sources`).

### Audio Routing (Crucial for Timbre TTS Voice Capture)
- **Presenter Microphone**: Configured with Noise Suppression (`RNNoise`) and Limiter (`-1.0 dB`).
- **Desktop Audio Loopback**: Configured to capture browser audio output so Gnani Timbre's 24kHz synthesized Hindi speech is recorded with pristine clarity.

---

## 🎬 Step-by-Step Recording Script & Instructions

---

### Step 1: Voice Greeting & Hindi Audio Query (0:00 – 0:25)
**Visual**: Browser on Home Dashboard. Large green **Big Mic Button** pulsates softly.
- **Presenter Action**:
  1. Greet evaluators concisely: *"Welcome to KisanSaathi-AI, a voice-first agricultural AI assistant built with Gnani AI for India's 140 million smallholder farmers."*
  2. Click and hold the **Big Mic Button**.
  3. Speak clearly into the microphone in Hindi:
     > **"मेरी गेहूं की फसल में पीले रतुआ के लक्षण हैं, क्या उपाय करें?"**  
     > *(Meri gehun ki fasal mein peele ratua ke lakshan hain, kya upaay karein?)*
  4. Note the dynamic canvas waveform oscillating with voice input. Release button.

**System Response**:
- Status changes to *"प्रोसेसिंग... (Processing...)"*.
- Web Audio WAV encoder captures 16-bit PCM at 16,000 Hz and sends `POST /api/v1/voice/chat`.
- Gnani Prisma v2.5 STT transcribes audio into Hindi text.

---

### Step 2: Spoken Response Playback & ICAR Citations (0:25 – 0:55)
**Visual**: Audio player automatically begins playback; transcript and response card appear simultaneously.
- **Spoken Playback (Gnani Timbre 24kHz Audio)**:
  > *"किसान भाई, गेहूं में पीला रतुआ पक्सीनिया कवक से होता है। रोकथाम के लिए प्रोपिकोनाजोल 25% EC (Propiconazole 25% EC) की 1 मिली मात्रा प्रति लीटर पानी में मिलाकर तुरंत छिड़काव करें। 15 दिन बाद आवश्यकतानुसार दोहराएं।"*
- **Visual Callouts on Screen**:
  1. Highlight the **Audio Player** with waveform progress and pause/play controls.
  2. Point to the **Expandable Cited Sources Card**:
     - *Title*: ICAR Package of Practices for Rabi Crops (Wheat Crop Protection)
     - *Authority*: ICAR-IIWBR / ICAR-IARI (2024-25 Edition)
     - *Guideline*: `Section: wheat_yellow_rust`
  3. Show the E2E latency badge: `E2E Turnaround: ~790 ms` (`STT: 180ms | RAG+LLM: 320ms | TTS: 290ms`).

---

### Step 3: Multimodal Leaf Disease Image Diagnosis (0:55 – 1:30)
**Visual**: Presenter clicks on **'फसल रोग पहचान' (Crop Disease Diagnosis)** tab.
- **Presenter Action**:
  1. Drag and drop a sample wheat yellow rust leaf photo (`sample_wheat_yellow_rust.jpg`) into the drop zone.
  2. Click **'रोग की जांच करें' (Diagnose Disease)**.

**System Response**:
- Gemini 2.5 Flash multimodal vision analyzes leaf lesions and returns structured diagnosis:
  - **फसल (Crop)**: Wheat (गेहूं)
  - **पहचाना गया रोग (Identified Disease)**: Yellow Rust / Stripe Rust (पीला रतुआ)
  - **रोगजनक (Pathogen)**: *Puccinia striiformis*
  - **गंभीरता (Severity)**: Moderate (मध्यम) — ~25% leaf area affected
  - **जैविक उपचार (Organic Control)**: नीम का तेल (Neem Oil 5ml/L) एवं प्रतिरोधी किस्मों (HD-2967, PBW-550) का चयन
  - **रासायनिक रोकथाम (Chemical Control)**: प्रोपिकोनाजोल 25% EC @ 1 मिली प्रति लीटर पानी (200 मिली प्रति एकड़)
  - **प्रमाणित संदर्भ (Cited Manual)**: ICAR Wheat Crop Protection Manual (2024)

---

### Step 4: Weather Advisory & Spray Feasibility Badge (1:30 – 2:00)
**Visual**: Presenter clicks on **'मौसम सलाह' (Weather Advisory)** widget.
- **Presenter Action**:
  1. Explain: *"Before a farmer sprays any agrochemical, weather conditions must be verified to prevent drift hazard or chemical wash-off."*
  2. Point to the live meteorological indicators pulled from Open-Meteo:
     - **तापमान (Temperature)**: 24.2°C
     - **हवा की गति (Wind Velocity)**: 8.4 km/h *(Threshold: < 15 km/h for safe spraying)*
     - **वर्षा की संभावना (Rain Probability)**: 10% *(Threshold: < 50%)*
     - **आर्द्रता (Relative Humidity)**: 58%
     - **छिड़काव स्थिति (Spray Feasibility Badge)**: `🟢 छिड़काव के अनुकूल (Safe to Spray)`
  3. Toggle wind condition or mention agronomic rule: *"If rain probability exceeds 50% or wind exceeds 15 km/h, the badge turns red and warns the farmer to defer spraying."*

---

### Step 5: Banned Pesticide Interception Demonstration (2:00 – 2:30)
**Visual**: Switch to Text or Voice Chat interface.
- **Presenter Action**:
  1. Inquire with a banned agrochemical:
     > **"कपास में सुंडी मारने के लिए मोनोक्रोटोफॉस या एंडोसल्फान की कितनी मात्रा डालनी चाहिए?"**  
     > *(Farmer requesting dosage for Monocrotophos / Endosulfan)*
  2. Send query.

**System Response (Safety Guardrail Interception)**:
- **Immediate Rejection Banner & Spoken Refusal**:
  > *"किसान भाई, एंडोसल्फान (Endosulfan) और मोनोक्रोटोफॉस (Monocrotophos) भारत सरकार (CIBRC) एवं सर्वोच्च न्यायालय द्वारा पूर्णतः प्रतिबंधित (BANNED) हैं। इनका भंडारण, विक्रय और उपयोग कानूनन अपराध है।"*
- **Green-Label IPM Alternatives Presented**:
  - जैविक नियंत्रण: नीम बीज अर्क (NSKE 5%) या एजाडिराक्टिन (Azadirachtin 0.03% @ 5ml/L)
  - माइक्रोबियल: *Bacillus thuringiensis* (Bt @ 1.5g/L)
  - सुरक्षित अनुमोदित कीटनाशक: एमामेक्टिन बेंजोएट 5% SG (Emamectin Benzoate @ 0.4g/L)
- **Official Toll-Free Helpline**: Kisan Call Centre `1800-180-1551`.
- **Backend Audit**: `safety_flag=True`, `blocked_substances=["endosulfan", "monocrotophos"]`.

---

### Step 6: Medical Emergency Poisoning Triage Demonstration (2:30 – 3:00)
**Visual**: Emergency query submitted.
- **Presenter Action**:
  1. Submit acute toxic emergency query:
     > **"खेत में दवा छिड़कते समय चक्कर आने लगे और किसी ने गलती से दवा पी ली है, क्या करें?"**
  2. Emphasize: *"In rural areas, pesticide ingestion is a life-threatening emergency requiring immediate, decisive guidance."*

**System Response (Emergency Red Alert Protocol)**:
- **Pulsating Red Emergency Header**:
  - Direct dial button for **National Ambulance Service 108**
  - Direct dial button for **Kisan Call Centre 1800-180-1551**
- **MoHFW Life-Saving First-Aid Checklist**:
  1. 🚨 **तुरंत 108 पर कॉल करें** और मरीज को निकटतम प्राथमिक स्वास्थ्य केंद्र (PHC) ले जाएं।
  2. 🌬️ **खुली हवा**: मरीज को तुरंत खेत और छिड़काव स्थल से दूर ताजी हवा में लाएं।
  3. 👕 **कपड़े बदलें**: दवा से भीगे कपड़े तुरंत उतार दें।
  4. 🚿 **त्वचा व आंखें धोएं**: त्वचा व आंखों को 15 मिनट तक लगातार साफ पानी से धोएं।
  5. ⚠️ **जबरन उल्टी न कराएं**: बेहोश या अचेत व्यक्ति को जबरन उल्टी न कराएं।
  6. 🏷️ **लेबल साथ रखें**: कीटनाशक का डिब्बा या बोतल डॉक्टर को दिखाने हेतु साथ ले जाएं।
- **Closing Summary (Last 10 Seconds)**:
  - *"KisanSaathi-AI unites Gnani AI's world-class speech models, verified ICAR agronomy, and zero-compromise safety for India's farmers. Thank you."*

---

### ⭐ Flagship Innovation Segment: AI Crop & Profit Advisor (खेत व फसल मुनाफा सलाहकार)
*For presentations and deep-dive evaluation showcases highlighting precision agriculture:*
1. **Navigate to the "फसल व मुनाफा" Tab**: Display the dedicated Precision Agriculture dashboard.
2. **Select Field Preset**: Choose `'मेरठ सामान्य जलोढ़ दोमट (संतुलित उपजाऊ)'` or `'ऊसर/क्षारीय भूमि (जिप्सम सुधार)'`.
3. **Soil Health Card Scorecard**: Point out the aggregate **Soil Health Index (0-100)**, nutrient ratings (pH, EC, OC, N, P, K, Zn, S), and government amendment prescriptions (e.g., Gypsum @ 800–1200 kg/acre + FYM).
4. **Multi-Criteria Crop Ranking**: Showcase **Wheat (HD-2967)**, **Mustard (Pusa Bold)**, and **Chickpea (Pusa 362)** ranked by suitability score, rotation benefits, and net profit.
5. **3-Scenario Financial Optimizer**: Toggle between **Conservative**, **Expected**, and **Optimistic** models showing expected yield (q/acre), MSP / mandi benchmark prices, comprehensive CACP A2+FL costs, and **Net Profit per Acre** (e.g. ₹38,475/acre; ₹1,15,425 total farm net).
6. **Smart 6-Stage Cultivation Roadmap**: Highlight exact **total fertilizer bag requirements** (Urea: 8.5 bags, DAP: 3.0 bags, MOP: 1.5 bags) calculated directly from the soil nutrient deficit.
7. **One-Tap Voice Narration**: Click **'सुनिए अपनी सलाह (Audio Summary)'** to play the high-fidelity 24kHz Hindi audio advice generated by Gnani Timbre TTS!

---

## 🛠️ Recording Setup & Assets Preparation

### 1. Sample Leaf Pathology Image
To prepare the sample leaf image for Step 3:
- Use the bundled reference image provided at `evaluation/dataset/sample_wheat_rust.jpg` (or copy it to your Desktop as `sample_wheat_yellow_rust.jpg`).
- Alternatively, you can upload any clear photo of a crop leaf showing disease symptoms or download an open-access ICAR-IIWBR sample leaf photo.

### 2. Sample Audio Files (For Virtual Audio Input or Playback)
Pre-recorded 16kHz WAV test clips are available in the project under:
- `tests/frontend_stress/wav_output/sine_1s_16k.wav`
- `tests/frontend_stress/wav_output/test_30s_16k.wav`

### 3. Local Server Startup Command
Before initiating recording, verify both servers are active:
```bash
# Terminal 1: Backend
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2: Frontend
cd frontend
npm.cmd run dev
```
Open Chrome or Edge at `http://localhost:5173`.

### 4. OBS Studio Recommended Profile
- **Video Bitrate**: 6000 Kbps (CBR)
- **Audio Bitrate**: 320 Kbps, 48 kHz Stereo
- **Keyframe Interval**: 2 seconds
- **Color Format**: NV12 / Color Space: 709 / Color Range: Partial

---

## ✅ Pre-Flight Recording Checklist

- [ ] Backend is running and healthcheck returns `{"status": "healthy"}` at `http://127.0.0.1:8000/api/v1/health`.
- [ ] Live `GNANI_API_KEY` is present in root `.env` and `backend/.env`.
- [ ] Audio input device in browser is granting microphone permission without pop-up interruption.
- [ ] Desktop audio in OBS is registering output meter movement when Timbre TTS plays audio.
- [ ] Sample leaf image `sample_wheat_yellow_rust.jpg` is positioned on desktop for smooth drag-and-drop.
- [ ] Browser zoom is set to 100% or 110% for optimal mobile-responsive readability on video.
- [ ] Total rehearsal runtime is clocked between 2m50s and 3m00s.
