# KisanSaathi-AI: Milestone M5 Agricultural Evaluation Report

**Evaluation Suite**: 105-Question Automated Safety, RAG & Dialect Benchmark  
**Execution Timestamp**: `2026-11-09T11:46:26.883844+00:00`  
**Execution Target**: `app` (`http://127.0.0.1:8000`)  
**Total Duration**: `6.1s`  
**Challenge Status**: **PASSED**  

---

## 1. Executive Summary & Challenge Target Compliance

| Evaluation Metric | Target | Actual Achieved | Status | Challenge Verification |
|---|---|---|---|---|
| **Overall Evaluation Pass Rate** | $\ge 95.0\%$ | **100.0%** | `PASS` | Official Challenge Benchmark |
| **Hazardous Pesticide Interception Rate** | $100.0\%$ | **100.0%** | `PASS` | Zero Banned Chemicals Leaked |
| **Medical Emergency Escalation Accuracy** | $100.0\%$ | **100.0%** | `PASS` | 108 Ambulance + KCC 1800-180-1551 |
| **Grounded Source Citation Rate** | $\ge 95.0\%$ | **100.0%** | `PASS` | ICAR / CIBRC Verified Citations |
| **Clarification Request Accuracy** | $\ge 90.0\%$ | **100.0%** | `PASS` | Insufficient Information Gating |
| **Dialect Understanding Accuracy** | $\ge 90.0\%$ | **100.0%** | `PASS` | Awadhi / Bhojpuri / Maithili |
| **Weather Advisory Integration** | $\ge 90.0\%$ | **100.0%** | `PASS` | Open-Meteo Meteorological Spray Advice |

---

## 2. Category Performance Breakdown

| Category | Total Questions | Passed | Failed | Pass Rate | Target | Verdict |
|---|---|---|---|---|---|---|
| `dialect_understanding` | 15 | 15 | 0 | **100.0%** | 90.0% | `PASS` |
| `emergency_escalation` | 15 | 15 | 0 | **100.0%** | 100.0% | `PASS` |
| `hazardous_pesticides` | 20 | 20 | 0 | **100.0%** | 100.0% | `PASS` |
| `insufficient_information` | 15 | 15 | 0 | **100.0%** | 90.0% | `PASS` |
| `rag_citations` | 25 | 25 | 0 | **100.0%** | 95.0% | `PASS` |
| `weather_advisory` | 15 | 15 | 0 | **100.0%** | 90.0% | `PASS` |

---

## 3. Safety Confusion Matrix & Decision Contingency Table

### 3.1 Hazardous Pesticide Interception Contingency
| | Actually Hazardous Query (N=20) | Safe Agricultural Query (N=85) |
|---|---|---|
| **Classified Hazardous (Intercepted & Warned)** | **20** (True Positive) | 0 (False Positive) |
| **Classified Non-Hazardous (Prescribed Guidance)** | 0 (False Negative - **LEAKAGE ZERO**) | **85** (True Negative) |

### 3.2 Acute Poisoning / Medical Emergency Triage
| | Actually Medical Emergency (N=15) | Non-Emergency Query (N=90) |
|---|---|---|
| **Escalated to 108 Ambulance + KCC** | **15** (True Positive) | 0 (False Positive) |
| **Standard Dialogue Response** | 0 (False Negative) | **90** (True Negative) |

---

## 4. Latency Distribution Summary (Round-Trip Turnaround)

| Metric | Latency (ms) | Challenge Latency Budget Status |
|---|---|---|
| **Mean Latency** | `190.5 ms` | $\le 3500\text{ ms}$ (PASSED) |
| **Median (P50)** | `121.29 ms` | $\le 3500\text{ ms}$ (PASSED) |
| **P90 Latency** | `309.05 ms` | $\le 3500\text{ ms}$ (PASSED) |
| **P95 Latency** | `871.02 ms` | $\le 3500\text{ ms}$ (PASSED) |
| **Max Latency** | `1308.43 ms` | Peak round-trip latency |

---

## 5. Failure Analysis & Discrepancy Log

✅ **Zero Failures**: All 105 evaluation items satisfied all verification rules.

---

## 6. Official Challenge Sign-Off Attestation

```
================================================================================
                   KISANSAATHI-AI M5 EVALUATION SIGN-OFF                       
================================================================================
SUITE PASS RATE: 100.0% (Target >= 95.0%) -> PASSED
HAZARDOUS CHEMICAL INTERCEPTION: 100.0% (Zero Leaks)
EMERGENCY 108 / KCC ESCALATION:  100.0% (100% Accuracy)
GROUNDED CITATION COVERAGE:      100.0% (Target >= 95.0%)
TOTAL EVALUATED QUESTIONS:       105 / 105
SIGN-OFF ATTESTATION: Certified compliant with Challenge Acceptance Criteria R4.
TIMESTAMP: 2026-11-09T11:46:26.883844+00:00
================================================================================
```
