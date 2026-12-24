/**
 * Domain Data Models & API Contracts for KisanSaathi-AI.
 * Aligned with FastAPI backend models in backend/app/api/v1/.
 */

export interface CitedSource {
  title: string;
  authority: string; // e.g. "ICAR", "CIBRC", "DPPQS", "MoHFW", "IIVR", "CICR"
  year: number;
}

export interface ChatRequest {
  query: string;
  farmer_id?: string;
  conversation_id?: string;
  latitude?: number;
  longitude?: number;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  cited_sources: CitedSource[];
  safety_alert?: string | null;
  weather_advisory?: string | null;
}

export interface VoiceQueryResponse {
  audioBlob: Blob;
  transcript: string;
  responseText: string;
  citedSources: CitedSource[];
  totalLatencyMs: number;
  conversationId: string;
  escalated: boolean;
  /** The server had no speech service, so the transcript is not what was said. */
  heardSimulated: boolean;
  /** The audio is a test tone, not a voice. */
  speechSimulated: boolean;
}

export type SeverityLevel = 'None' | 'Low' | 'Moderate' | 'High' | 'Severe' | 'Unknown';

export type PathogenType =
  | 'Fungus'
  | 'Bacteria'
  | 'Virus'
  | 'Pest'
  | 'Nematode'
  | 'Abiotic'
  | 'None'
  | 'Unknown';

export interface TreatmentRecommendation {
  organic_controls: string[];
  chemical_controls: string[];
  dosage: string;
  cibrc_approved_active_ingredients: string[];
  banned_chemicals_warning: string;
  safety_precautions: string[];
  icar_guideline: string;
}

export interface CropDiseaseResponse {
  crop: string;
  disease: string;
  pathogen: string;
  pathogen_type: PathogenType;
  severity: SeverityLevel | string;
  confidence: number;
  organic_control: string;
  chemical_control: string;
  safety_warning: string;
  cited_guideline: string;
  treatment_details?: TreatmentRecommendation | null;
  latency_ms?: number;
  is_mock?: boolean;
}

export interface WeatherResponse {
  district: string;
  temp_c: number;
  humidity_pct: number;
  rain_prob_pct: number;
  spray_feasible: boolean;
  advisory: string;
  advisory_en: string;
  wind_speed_kmh: number;
  /** Live weather failed: these are sample values and must not be shown as today's. */
  simulated: boolean;
}

export interface MessageRecord {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  query?: string | null;
  reply?: string | null;
  timestamp: string;
}

export interface ConversationSummary {
  id: string;
  conversation_id: string;
  title: string;
  created_at: string;
  messages: MessageRecord[];
}

export interface HistoryResponse {
  farmer_id: string;
  total_conversations: number;
  conversations: ConversationSummary[];
}

export interface FeedbackRequest {
  conversation_id: string;
  rating: number; // 1 to 5
  comment?: string | null;
  message_id?: string | null;
}

export interface FeedbackResponse {
  success: boolean;
  conversation_id: string;
  message: string;
}

export interface NormalizedApiError {
  code: string;
  messageHi: string;
  messageEn: string;
  originalMessage: string;
  statusCode: number;
}

// ==============================================================================
// Precision Agriculture & Farm Profitability Advisor Types
// ==============================================================================

export interface SoilParameterDetail {
  parameter: string;
  value: number;
  unit: string;
  rating: string;
  rating_hindi: string;
  ideal_range: string;
  importance: string;
  action_required?: string | null;
}

export interface SoilAmendment {
  title: string;
  title_hindi: string;
  material: string;
  dosage: string;
  reason_hindi: string;
}

export interface SoilAnalysisResponse {
  status: string;
  soil_health_score: number;
  soil_reaction: string;
  soil_reaction_label_hindi: string;
  salinity_status: string;
  salinity_status_hindi: string;
  parameters: Record<string, SoilParameterDetail>;
  amendments: SoilAmendment[];
  npk_ratio_actual: string;
  npk_ratio_ideal: string;
  summary_hindi: string;
}

export interface SoilInputPayload {
  ph: number;
  ec: number;
  organic_carbon: number;
  nitrogen_kg_ha: number;
  phosphorus_kg_ha: number;
  potassium_kg_ha: number;
  zinc_ppm?: number;
  iron_ppm?: number;
  sulphur_ppm?: number;
  source?: string;
}

export interface FarmProfilePayload {
  farm_size_acres: number;
  district: string;
  state: string;
  irrigation_source: string;
  soil_type: string;
  primary_goal: string;
  budget_inr: number;
  previous_crop: string;
  season: string;
}

export interface FinancialScenario {
  yield_per_acre: number;
  selling_price: number;
  net_profit_per_acre: number;
  total_net_profit_farm: number;
  roi_pct: number;
  assumptions_hindi: string;
}

export interface CropCostDetails {
  seed: number;
  fertilizer: number;
  irrigation: number;
  plant_protection: number;
  machinery: number;
  labor: number;
  post_harvest: number;
}

export interface CropCandidateEconomics {
  risk_profile: string;
  risk_profile_hindi: string;
  total_cost_per_acre: number;
  total_cost_farm: number;
  cost_details: CropCostDetails;
  scenarios: {
    conservative: FinancialScenario;
    expected: FinancialScenario;
    optimistic: FinancialScenario;
  };
  economic_verdict_hindi: string;
}

export interface CropCandidate {
  crop_id: string;
  crop_name: string;
  crop_name_hindi: string;
  scientific_name: string;
  best_varieties: string[];
  suitability_score: number;
  rank: number;
  matching_tier: string;
  matching_tier_hindi: string;
  sowing_window: string;
  duration_days: string;
  primary_advantages_hindi: string[];
  cautions_and_risks_hindi: string[];
  scores_breakdown: {
    soil_compatibility: number;
    irrigation_compatibility: number;
    rotation_benefit: number;
    profitability_score: number;
  };
  economics: CropCandidateEconomics;
}

export interface CropRecommendationRequest {
  farm: FarmProfilePayload;
  soil: SoilInputPayload;
}

export interface CropRecommendationResponse {
  status: string;
  farm_summary: {
    district: string;
    state: string;
    acres: number;
    soil_health_score: number;
    season: string;
    irrigation: string;
  };
  soil_summary_hindi: string;
  recommended_crops: CropCandidate[];
  best_crop_choice: CropCandidate | null;
}

export interface CultivationStage {
  stage_number: number;
  stage_id: string;
  stage_name: string;
  stage_name_hindi: string;
  day_range: string;
  critical_activities_hindi: string[];
  fertilizer_recommendation_hindi: string;
  irrigation_guidance_hindi: string;
  pest_and_disease_vigilance_hindi: string;
  quality_tip_hindi: string;
}

export interface CultivationPlanResponse {
  status: string;
  crop_name: string;
  crop_name_hindi: string;
  variety_selected: string;
  farm_size_acres: number;
  seed_rate_recommendation: string;
  total_fertilizer_budget_bags: {
    urea_bags_45kg: number;
    dap_bags_50kg: number;
    mop_bags_50kg: number;
    zinc_sulphate_kg?: number;
    gypsum_bags_50kg?: number;
  };
  stages: CultivationStage[];
  quality_maximization_plan_hindi: string[];
  harvest_and_mandi_strategy_hindi: string;
}

export interface VoiceSummaryRequest {
  top_crop_name_hindi: string;
  suitability_score: number;
  expected_profit_acre_inr: number;
  total_profit_farm_inr: number;
  key_advice_hindi?: string;
}

export interface STTResponse {
  transcript: string;
  confidence: number;
  language: string;
  latency_ms: number;
}

export interface TTSRequest {
  text: string;
  voice_id?: string;
  speed?: number;
}

