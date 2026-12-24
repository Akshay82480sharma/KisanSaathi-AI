/**
 * Frontend REST Client for KisanSaathi-AI Backend APIs (/api/v1/).
 * Strictly avoids credential exposure; communicates via relative /api reverse proxy.
 */

import {
  ChatRequest,
  ChatResponse,
  CropDiseaseResponse,
  FeedbackRequest,
  FeedbackResponse,
  HistoryResponse,
  VoiceQueryResponse,
  WeatherResponse,
  CitedSource,
  SoilInputPayload,
  SoilAnalysisResponse,
  CropRecommendationRequest,
  CropRecommendationResponse,
  CultivationPlanResponse,
  VoiceSummaryRequest,
} from '../types/api';

const BASE_URL = '/api/v1';

/**
 * Custom error class with normalized messages
 */
export class ApiError extends Error {
  statusCode: number;
  code: string;

  constructor(message: string, statusCode: number, code: string = 'API_ERROR') {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
    this.code = code;
  }
}

async function handleResponseError(res: Response): Promise<never> {
  let errorMessage = `Server returned status ${res.status}`;
  let errorCode = 'HTTP_ERROR';

  try {
    const errorJson = await res.json();
    if (errorJson.detail) {
      if (typeof errorJson.detail === 'string') {
        errorMessage = errorJson.detail;
      } else if (Array.isArray(errorJson.detail)) {
        errorMessage = errorJson.detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ');
      }
    } else if (errorJson.error && errorJson.error.message) {
      errorMessage = errorJson.error.message;
      errorCode = errorJson.error.code || errorCode;
    }
  } catch {
    // Non-JSON response
  }

  throw new ApiError(errorMessage, res.status, errorCode);
}

/**
 * 1. End-to-End Voice Chat API
 * Transmits recorded WAV audio and decodes custom protocol headers.
 */
export async function postVoiceChat(
  audioBlob: Blob,
  farmerId?: string,
  latitude?: number,
  longitude?: number
): Promise<VoiceQueryResponse> {
  const formData = new FormData();
  // Ensure appropriate filename with .wav extension
  const filename = audioBlob.type.includes('webm') ? 'query.webm' : 'query.wav';
  formData.append('audio_file', audioBlob, filename);

  if (farmerId) {
    formData.append('farmer_id', farmerId);
  }
  if (latitude !== undefined && latitude !== null) {
    formData.append('latitude', latitude.toString());
  }
  if (longitude !== undefined && longitude !== null) {
    formData.append('longitude', longitude.toString());
  }

  const res = await fetch(`${BASE_URL}/voice/chat`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  // Extract custom headers
  const headers = res.headers;

  // 1. Transcript (URL-encoded UTF-8)
  const rawTranscript = headers.get('X-Transcript') || '';
  let transcript = '';
  try {
    transcript = decodeURIComponent(rawTranscript);
  } catch {
    transcript = unescape(rawTranscript);
  }

  // 2. Response Text (URL-encoded UTF-8)
  const rawResponseText = headers.get('X-Response-Text') || '';
  let responseText = '';
  try {
    responseText = decodeURIComponent(rawResponseText);
  } catch {
    responseText = unescape(rawResponseText);
  }

  // 3. Cited Sources (JSON string)
  const rawSources = headers.get('X-Cited-Sources') || '[]';
  let citedSources: CitedSource[] = [];
  try {
    citedSources = JSON.parse(rawSources);
  } catch (err) {
    console.warn('Failed to parse X-Cited-Sources header:', err);
    citedSources = [];
  }

  // 4. Latency in milliseconds
  const rawLatency = headers.get('X-Latency-E2E-Ms') || '0';
  const totalLatencyMs = parseFloat(rawLatency) || 0;

  // 5. Conversation ID
  const conversationId = headers.get('X-Conversation-Id') || '';

  // Binary audio blob (24kHz 16-bit Mono Linear PCM WAV)
  const returnedAudioBlob = await res.blob();

  return {
    audioBlob: returnedAudioBlob,
    transcript,
    responseText,
    citedSources,
    totalLatencyMs,
    conversationId,
    escalated: headers.get('X-Escalated') === '1',
    heardSimulated: headers.get('X-Heard-Simulated') === '1',
    speechSimulated: headers.get('X-Speech-Simulated') === '1',
  };
}

/**
 * 2. Grounded Text Chat API
 */
export async function postTextChat(req: ChatRequest): Promise<ChatResponse> {
  const res = await fetch(`${BASE_URL}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(req),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 3. Crop Leaf Disease Vision Diagnosis API
 */
export async function postCropDisease(
  image: File | Blob,
  cropHint?: string
): Promise<CropDiseaseResponse> {
  const formData = new FormData();
  const filename = image instanceof File ? image.name : 'leaf.jpg';
  formData.append('image', image, filename);

  if (cropHint && cropHint.trim()) {
    formData.append('crop_hint', cropHint.trim());
  }

  const res = await fetch(`${BASE_URL}/crop-disease`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 4. Agricultural Weather & Spray Feasibility API
 */
export async function getWeather(
  latitude: number = 25.31,
  longitude: number = 82.97
): Promise<WeatherResponse> {
  const url = `${BASE_URL}/weather?latitude=${encodeURIComponent(latitude)}&longitude=${encodeURIComponent(longitude)}`;
  const res = await fetch(url, {
    method: 'GET',
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 5. Farmer Conversation History API
 */
export async function getHistory(
  farmerId: string,
  limit: number = 10,
  offset: number = 0
): Promise<HistoryResponse> {
  const url = `${BASE_URL}/history?farmer_id=${encodeURIComponent(farmerId)}&limit=${limit}&offset=${offset}`;
  const res = await fetch(url, {
    method: 'GET',
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 6. Farmer Consultation Feedback API
 */
export async function postFeedback(req: FeedbackRequest): Promise<FeedbackResponse> {
  const res = await fetch(`${BASE_URL}/feedback`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(req),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 7. Soil Health & Intelligence API
 */
export async function analyzeSoilHealth(payload: SoilInputPayload): Promise<SoilAnalysisResponse> {
  const res = await fetch(`${BASE_URL}/crop-intelligence/soil-analysis`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 8. AI Crop Recommendation & Profitability Ranking API
 */
export async function getRecommendedCrops(payload: CropRecommendationRequest): Promise<CropRecommendationResponse> {
  const res = await fetch(`${BASE_URL}/crop-intelligence/recommend`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 9. Smart Cultivation Planner API
 */
export async function getCultivationPlan(
  cropId: string,
  farmSizeAcres: number,
  soil?: SoilInputPayload
): Promise<CultivationPlanResponse> {
  const res = await fetch(`${BASE_URL}/crop-intelligence/cultivation-plan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      crop_id: cropId,
      farm_size_acres: farmSizeAcres,
      soil: soil || null,
    }),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 10. Voice Summary API (Gnani Timbre TTS Spoken Advisory)
 */
export async function getCropVoiceSummary(payload: VoiceSummaryRequest): Promise<{ audioBlob: Blob; responseText: string; speechSimulated: boolean }> {
  const res = await fetch(`${BASE_URL}/crop-intelligence/voice-summary`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  const rawResponseText = res.headers.get('X-Response-Text') || '';
  let responseText = '';
  try {
    responseText = decodeURIComponent(rawResponseText);
  } catch {
    responseText = rawResponseText;
  }

  const audioBlob = await res.blob();
  return { audioBlob, responseText, speechSimulated: res.headers.get('X-Speech-Simulated') === '1' };
}

/**
 * 11. Standalone Speech-to-Text API (Gnani Prisma v2.5)
 */
export async function postTranscribe(audioBlob: Blob): Promise<{
  transcript: string;
  confidence: number;
  language: string;
  latency_ms: number;
  simulated?: boolean;
}> {
  const formData = new FormData();
  const filename = audioBlob.type.includes('webm') ? 'recording.webm' : 'recording.wav';
  formData.append('audio_file', audioBlob, filename);

  const res = await fetch(`${BASE_URL}/voice/transcribe`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  return await res.json();
}

/**
 * 12. Standalone Text-to-Speech API (Gnani Timbre v2.5)
 */
export async function postSynthesize(
  text: string,
  voiceId: string = 'Nalini',
  speed: number = 1.0
): Promise<{ audioBlob: Blob; latencyMs: number; simulated: boolean }> {
  const startTime = performance.now();
  const res = await fetch(`${BASE_URL}/voice/synthesize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text,
      voice_id: voiceId,
      speed,
    }),
  });

  if (!res.ok) {
    await handleResponseError(res);
  }

  const audioBlob = await res.blob();
  const latencyMs = performance.now() - startTime;
  return { audioBlob, latencyMs, simulated: res.headers.get('X-Speech-Simulated') === '1' };
}
