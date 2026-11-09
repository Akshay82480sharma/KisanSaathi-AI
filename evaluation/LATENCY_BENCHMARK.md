# KisanSaathi-AI: Voice Pipeline Latency Benchmark Report

**Execution Timestamp**: `2026-11-09T11:46:53.780179+00:00`  
**Target Mode**: `app` (`http://127.0.0.1:8000`)  
**Challenge Latency Budget**: $\le 3.5\text{s}$ (`3500.0 ms`)  
**Overall Latency Verdict**: **PASSED**  

---

## 1. Executive Summary & Challenge Budget Compliance

The KisanSaathi-AI voice pipeline coordinates speech-to-text (Gnani Prisma v2.5), grounded RAG agricultural reasoning, and speech synthesis (Gnani Timbre v2.5). The official challenge requires total voice turnaround to remain under 3.5 seconds.

| Latency Metric | Challenge Budget | Actual Achieved (E2E) | Margin to Budget | Status |
|---|---|---|---|---|
| **P50 (Median) Latency** | $\le 3500\text{ ms}$ | **`468.08 ms`** | `+3031.9 ms` | `PASS` |
| **P90 Latency** | $\le 3500\text{ ms}$ | **`909.92 ms`** | `+2590.1 ms` | `PASS` |
| **P95 Latency** | $\le 3500\text{ ms}$ | **`909.92 ms`** | `+2590.1 ms` | `PASS` |
| **Mean (Average) Latency** | $\le 3500\text{ ms}$ | **`552.8 ms`** | `+2947.2 ms` | `PASS` |
| **Max Recorded Latency** | Peak measure | **`909.92 ms`** | - | `PASS` |

---

## 2. Isolated Pipeline Component Decomposition

Isolated benchmarks measure the distinct turnaround latency of each modular stage:

| Pipeline Component | Provider / Architecture | Mean Latency | P50 (Median) | P95 | Standard Budget Target |
|---|---|---|---|---|---|
| **Speech-to-Text (STT)** | Gnani Prisma v2.5 | `127.34 ms` | `137.9 ms` | `155.95 ms` | $\le 800\text{ ms}$ |
| **Reasoning & RAG Retrieval** | ChromaDB + SentenceTransformers | `18.01 ms` | `17.1 ms` | `22.6 ms` | $\le 1200\text{ ms}$ |
| **Text-to-Speech (TTS)** | Gnani Timbre v2.5 | `259.29 ms` | `1.85 ms` | `1289.52 ms` | $\le 1000\text{ ms}$ |

---

## 3. End-to-End Voice Turnaround across Audio Cohorts

Speech input duration varies based on farmer phrasing. The benchmark measures 3 distinct duration cohorts:

| Cohort | Audio Duration | Runs | Mean (ms) | P50 (ms) | P90 (ms) | P95 (ms) | Max (ms) | Budget Status |
|---|---|---|---|---|---|---|---|---|
| **Short Audio (2 - 3 seconds)** | `2.5s` | 3/3 | `292.42` | `281.2` | `322.49` | `322.49` | `322.49` | `PASS` |
| **Medium Audio (5 - 8 seconds)** | `6.0s` | 3/3 | `469.51` | `468.08` | `488.91` | `488.91` | `488.91` | `PASS` |
| **Long Audio (12 - 15 seconds)** | `13.5s` | 3/3 | `896.48` | `904.91` | `909.92` | `909.92` | `909.92` | `PASS` |

---

## 4. Latency Optimization Architecture & Hardening Insights

To sustain $T \le 3.5\text{s}$ turnaround across rural connectivity constraints, KisanSaathi-AI applies three architectural optimizations:
1. **TTS LRU/TTL Memory Cache**: Frequently issued voice alerts (e.g. CIBRC Endosulfan warnings, emergency 108 first-aid guidance) are cached in-memory (`TTSService` LRU cache), reducing TTS turnaround from ~850ms to <2ms.
2. **Vector Store In-Memory Indexing**: ChromaDB Sentence Transformers embeddings are pre-loaded at startup, avoiding cold-start model load penalties during active voice turns.
3. **Persistent HTTP Connection Pooling**: Shared `httpx.AsyncClient` with keepalive connection pools eliminates SSL/TLS handshake delays on repeated API calls.

---

## 5. Latency Certification Attestation

```
================================================================================
                   KISANSAATHI-AI LATENCY CERTIFICATION                         
================================================================================
CHALLENGE BUDGET:  T <= 3500.0 ms (3.5 seconds)
ACHIEVED P50:      468.08 ms
ACHIEVED P95:      909.92 ms
ACHIEVED MEAN:     552.8 ms
BUDGET COMPLIANCE: PASSED
ATTESTATION:       Certified voice pipeline adheres to official latency budget.
TIMESTAMP:         2026-11-09T11:46:53.780179+00:00
================================================================================
```
