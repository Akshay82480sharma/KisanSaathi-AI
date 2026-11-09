import React, { useState, useEffect, useRef } from 'react';
import {
  Sprout,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Volume2,
  Sparkles,
  Layers,
  ShieldCheck,
  RefreshCw,
  Info,
  Award,
  CircleDollarSign,
  Loader2,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import {
  analyzeSoilHealth,
  getRecommendedCrops,
  getCultivationPlan,
  getCropVoiceSummary,
} from '../../services/api';
import {
  SoilInputPayload,
  FarmProfilePayload,
  SoilAnalysisResponse,
  CropRecommendationResponse,
  CropCandidate,
  CultivationPlanResponse,
} from '../../types/api';

// Pre-defined soil test presets for quick demonstration & real-life field profiles
const SOIL_PRESETS = [
  {
    id: 'meerut_alluvial',
    nameHi: 'मेरठ सामान्य जलोढ़ दोमट (संतुलित उपजाऊ)',
    nameEn: 'Meerut Balanced Loam (High Fertility)',
    soil: {
      ph: 7.2,
      ec: 0.45,
      organic_carbon: 0.58,
      nitrogen_kg_ha: 265.0,
      phosphorus_kg_ha: 19.0,
      potassium_kg_ha: 230.0,
      zinc_ppm: 0.65,
      sulphur_ppm: 11.0,
    },
    farm: {
      farm_size_acres: 3.0,
      district: 'Meerut',
      state: 'Uttar Pradesh',
      irrigation_source: 'Tubewell',
      soil_type: 'Sandy Loam',
      primary_goal: 'max_profit',
      budget_inr: 50000,
      previous_crop: 'Paddy (धान)',
      season: 'Rabi',
    },
  },
  {
    id: 'sodic_alkaline',
    nameHi: 'ऊसर/क्षारीय भूमि (जिप्सम सुधार आवश्यक - pH 8.7)',
    nameEn: 'Sodic/Alkaline Soil (Gypsum Needed - pH 8.7)',
    soil: {
      ph: 8.7,
      ec: 1.2,
      organic_carbon: 0.32,
      nitrogen_kg_ha: 190.0,
      phosphorus_kg_ha: 8.5,
      potassium_kg_ha: 160.0,
      zinc_ppm: 0.38,
      sulphur_ppm: 6.0,
    },
    farm: {
      farm_size_acres: 3.0,
      district: 'Meerut',
      state: 'Uttar Pradesh',
      irrigation_source: 'Tubewell',
      soil_type: 'Clay Loam',
      primary_goal: 'low_input',
      budget_inr: 35000,
      previous_crop: 'Paddy (धान)',
      season: 'Rabi',
    },
  },
  {
    id: 'low_nitrogen_oc',
    nameHi: 'कम कार्बन व नाइट्रोजन (दलहन रोटेशन उपयुक्त)',
    nameEn: 'Low Carbon & N (Legume Rotation Suited)',
    soil: {
      ph: 6.9,
      ec: 0.35,
      organic_carbon: 0.41,
      nitrogen_kg_ha: 210.0,
      phosphorus_kg_ha: 14.0,
      potassium_kg_ha: 215.0,
      zinc_ppm: 0.48,
      sulphur_ppm: 7.5,
    },
    farm: {
      farm_size_acres: 4.0,
      district: 'Meerut',
      state: 'Uttar Pradesh',
      irrigation_source: 'Canal',
      soil_type: 'Sandy Loam',
      primary_goal: 'sustainable',
      budget_inr: 45000,
      previous_crop: 'Maize (मक्का)',
      season: 'Rabi',
    },
  },
];

export const CropIntelligenceDashboard: React.FC = () => {
  const { language } = useLanguage();
  const isHi = language === 'hi';

  // Form State
  const [selectedPreset, setSelectedPreset] = useState<string>('meerut_alluvial');
  const [soilInput, setSoilInput] = useState<SoilInputPayload>(SOIL_PRESETS[0].soil);
  const [farmInput, setFarmInput] = useState<FarmProfilePayload>(SOIL_PRESETS[0].farm);

  // Analysis & Recommendation Results State
  const [loading, setLoading] = useState<boolean>(false);
  const [soilReport, setSoilReport] = useState<SoilAnalysisResponse | null>(null);
  const [recommendationData, setRecommendationData] = useState<CropRecommendationResponse | null>(null);
  const [selectedCrop, setSelectedCrop] = useState<CropCandidate | null>(null);
  const [financialScenario, setFinancialScenario] = useState<'conservative' | 'expected' | 'optimistic'>('expected');
  const [cultivationPlan, setCultivationPlan] = useState<CultivationPlanResponse | null>(null);
  const [planLoading, setPlanLoading] = useState<boolean>(false);
  const [expandedStage, setExpandedStage] = useState<number | null>(1);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Voice Narration State
  const [isSynthesizingVoice, setIsSynthesizingVoice] = useState<boolean>(false);
  const [isPlayingAudio, setIsPlayingAudio] = useState<boolean>(false);
  const [spokenTranscript, setSpokenTranscript] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  // Run initial calculation on mount
  useEffect(() => {
    handleRunAnalysis(SOIL_PRESETS[0].soil, SOIL_PRESETS[0].farm);
  }, []);

  const handlePresetChange = (presetId: string) => {
    const preset = SOIL_PRESETS.find((p) => p.id === presetId);
    if (!preset) return;
    setSelectedPreset(presetId);
    setSoilInput(preset.soil);
    setFarmInput(preset.farm);
    handleRunAnalysis(preset.soil, preset.farm);
  };

  const handleRunAnalysis = async (soil = soilInput, farm = farmInput) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      // 1. Run Soil Analysis
      const soilRes = await analyzeSoilHealth(soil);
      setSoilReport(soilRes);

      // 2. Run Crop Recommendations
      const cropRes = await getRecommendedCrops({
        soil,
        farm,
      });
      setRecommendationData(cropRes);

      const topCrop = cropRes.best_crop_choice || (cropRes.recommended_crops[0] ?? null);
      setSelectedCrop(topCrop);

      // 3. Automatically fetch cultivation plan for top crop
      if (topCrop) {
        await fetchPlan(topCrop.crop_id, farm.farm_size_acres, soil);
      }
    } catch (err: any) {
      console.error('Failed to run crop intelligence:', err);
      setErrorMsg(
        isHi
          ? 'कृषि विश्लेषण प्राप्त करने में त्रुटि हुई। कृपया पुनः प्रयास करें।'
          : 'Failed to compute agricultural intelligence. Please retry.'
      );
    } finally {
      setLoading(false);
    }
  };

  const fetchPlan = async (cropId: string, acres: number, soil: SoilInputPayload) => {
    setPlanLoading(true);
    try {
      const plan = await getCultivationPlan(cropId, acres, soil);
      setCultivationPlan(plan);
      setExpandedStage(1);
    } catch (err) {
      console.error('Failed to fetch cultivation plan:', err);
    } finally {
      setPlanLoading(false);
    }
  };

  const handleSelectCrop = (cand: CropCandidate) => {
    setSelectedCrop(cand);
    fetchPlan(cand.crop_id, farmInput.farm_size_acres, soilInput);
  };

  // Voice Narration trigger via Gnani Timbre TTS
  const handlePlayVoiceSummary = async () => {
    if (isPlayingAudio && audioRef.current) {
      audioRef.current.pause();
      setIsPlayingAudio(false);
      return;
    }

    if (!selectedCrop) return;

    setIsSynthesizingVoice(true);
    setErrorMsg(null);
    try {
      const currentEconomics = selectedCrop.economics.scenarios[financialScenario];
      const res = await getCropVoiceSummary({
        top_crop_name_hindi: selectedCrop.crop_name_hindi,
        suitability_score: selectedCrop.suitability_score,
        expected_profit_acre_inr: currentEconomics.net_profit_per_acre,
        total_profit_farm_inr: currentEconomics.total_net_profit_farm,
        key_advice_hindi: selectedCrop.primary_advantages_hindi.slice(0, 2).join('; ') + '।',
      });

      setSpokenTranscript(res.responseText);

      const audioUrl = URL.createObjectURL(res.audioBlob);
      if (audioRef.current) {
        audioRef.current.src = audioUrl;
        audioRef.current.play();
        setIsPlayingAudio(true);
        audioRef.current.onended = () => {
          setIsPlayingAudio(false);
        };
      }
    } catch (err) {
      console.error('Voice summary failed:', err);
      setErrorMsg(
        isHi
          ? 'आवाज़ सारांश तैयार करने में असमर्थ। कृपया बाद में प्रयास करें।'
          : 'Unable to synthesize voice advisory. Please try again.'
      );
    } finally {
      setIsSynthesizingVoice(false);
    }
  };

  // Score color helpers
  const getScoreColor = (score: number) => {
    if (score >= 80) return 'text-emerald-700 bg-emerald-50 border-emerald-200';
    if (score >= 60) return 'text-amber-700 bg-amber-50 border-amber-200';
    return 'text-rose-700 bg-rose-50 border-rose-200';
  };

  const getRatingBadge = (rating: string) => {
    switch (rating.toLowerCase()) {
      case 'high':
      case 'sufficient':
        return 'bg-emerald-100 text-emerald-800 border-emerald-300';
      case 'medium':
      case 'normal':
        return 'bg-sky-100 text-sky-800 border-sky-300';
      case 'low':
      case 'deficient':
        return 'bg-amber-100 text-amber-800 border-amber-300';
      case 'acidic':
      case 'sodic':
        return 'bg-rose-100 text-rose-800 border-rose-300';
      default:
        return 'bg-stone-100 text-stone-700 border-stone-300';
    }
  };

  return (
    <div className="w-full max-w-5xl mx-auto px-4 py-4 space-y-6">
      {/* Hidden audio element for Gnani Timbre playback */}
      <audio ref={audioRef} className="hidden" />

      {/* Header Banner */}
      <div className="bg-gradient-to-r from-emerald-800 via-kisan-green-900 to-stone-900 text-white rounded-3xl p-6 sm:p-8 shadow-xl relative overflow-hidden">
        <div className="relative z-10 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-black bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
              <Sparkles className="w-3.5 h-3.5" />
              {isHi ? 'मुख्य नवाचार • AI क्रॉप व प्रॉफिट एडवाइजर' : 'Flagship Feature • AI Crop & Profit Advisor'}
            </span>
            <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-white/10 text-stone-200">
              📍 {isHi ? 'पायलट: मेरठ (पश्चिमी उत्तर प्रदेश)' : 'Pilot: Meerut (Western UP)'}
            </span>
            <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-white/10 text-stone-200">
              🌾 {isHi ? 'रबी मौसम (Rabi 2025-26)' : 'Rabi Season'}
            </span>
          </div>

          <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-white">
            {isHi ? 'खेत व फसल मुनाफा सलाहकार' : 'Precision Agriculture & Farm Profitability Advisor'}
          </h1>
          <p className="text-stone-300 text-sm sm:text-base max-w-3xl leading-relaxed">
            {isHi
              ? 'आपकी मिट्टी की जांच (मृदा स्वास्थ्य कार्ड), सिंचाई, फसल चक्र और बजट के आधार पर वैज्ञानिक फसल चयन, सटीक खाद मात्रा (यूरिया/डीएपी बैग) और 3-स्तरीय लाभ अनुमान।'
              : 'Scientific crop selection, soil deficit-based fertilizer bag calculation, and 3-scenario profitability modeling grounded in Soil Health Card (SHC) & CACP cost standards.'}
          </p>

          {/* Audio Narration Quick Button */}
          {selectedCrop && (
            <div className="pt-2 flex flex-wrap items-center gap-3">
              <button
                onClick={handlePlayVoiceSummary}
                disabled={isSynthesizingVoice}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-gradient-to-r from-amber-400 to-amber-500 text-stone-900 font-black text-sm shadow-lg hover:brightness-105 active:scale-98 transition-all disabled:opacity-50"
              >
                {isSynthesizingVoice ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin text-stone-900" />
                    <span>{isHi ? 'आवाज़ तैयार हो रही है...' : 'Generating Voice...'}</span>
                  </>
                ) : isPlayingAudio ? (
                  <>
                    <div className="w-2.5 h-2.5 rounded-full bg-rose-600 animate-ping" />
                    <span>{isHi ? 'रोकें (Pause Advisory)' : 'Pause Audio'}</span>
                  </>
                ) : (
                  <>
                    <Volume2 className="w-4 h-4 text-stone-900" />
                    <span>
                      {isHi
                        ? `सुनिए अपनी सलाह (${selectedCrop.crop_name_hindi}) • Gnani Timbre TTS`
                        : `Listen to Spoken Advisory (${selectedCrop.crop_name})`}
                    </span>
                  </>
                )}
              </button>

              <span className="text-xs text-stone-400">
                {isHi ? '24kHz स्पष्ट हिन्दी ऑडियो परामर्श' : 'High-fidelity 24kHz Hindi audio'}
              </span>
            </div>
          )}

          {spokenTranscript && isPlayingAudio && (
            <div className="bg-white/10 backdrop-blur-md rounded-2xl p-3 border border-white/20 text-xs sm:text-sm text-amber-200 mt-2">
              🎙️ "{spokenTranscript}"
            </div>
          )}
        </div>
      </div>

      {errorMsg && (
        <div className="bg-rose-50 border border-rose-200 rounded-2xl p-4 text-rose-800 text-sm flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 flex-shrink-0 text-rose-600" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Preset Selector & Farm Profile Form */}
      <div className="bg-white rounded-3xl p-6 border border-stone-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-stone-100 pb-4">
          <div>
            <h2 className="text-lg font-black text-stone-900 flex items-center gap-2">
              <Layers className="w-5 h-5 text-emerald-600" />
              {isHi ? 'खेत एवं मिट्टी प्रोफाइल (Farm & Soil Profile)' : 'Farm & Soil Intelligence Input'}
            </h2>
            <p className="text-xs text-stone-500">
              {isHi
                ? 'परीक्षण हेतु पहले से तैयार केस स्टडी चुनें या अपने खेत के मान भरें:'
                : 'Select a verified field preset or enter soil test card parameters:'}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-stone-600 hidden sm:inline">
              {isHi ? 'नमूना खेत:' : 'Preset:'}
            </span>
            <select
              value={selectedPreset}
              onChange={(e) => handlePresetChange(e.target.value)}
              className="px-3 py-2 bg-stone-50 border border-stone-300 rounded-xl text-xs font-bold text-stone-800 focus:outline-hidden focus:ring-2 focus:ring-emerald-500"
            >
              {SOIL_PRESETS.map((p) => (
                <option key={p.id} value={p.id}>
                  {isHi ? p.nameHi : p.nameEn}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Inputs Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              {isHi ? 'खेत का आकार (एकड़)' : 'Farm Size (Acres)'}
            </label>
            <input
              type="number"
              step="0.5"
              min="0.5"
              max="100"
              value={farmInput.farm_size_acres}
              onChange={(e) =>
                setFarmInput({ ...farmInput, farm_size_acres: parseFloat(e.target.value) || 1.0 })
              }
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            />
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              {isHi ? 'सिंचाई साधन' : 'Irrigation'}
            </label>
            <select
              value={farmInput.irrigation_source}
              onChange={(e) => setFarmInput({ ...farmInput, irrigation_source: e.target.value })}
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            >
              <option value="Tubewell">ट्यूबवेल / नलकूप (Tubewell)</option>
              <option value="Canal">नहर (Canal)</option>
              <option value="Rainfed">वर्षा आधारित (Rainfed)</option>
              <option value="Drip">ड्रिप सिंचाई (Drip Irrigation)</option>
            </select>
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              {isHi ? 'पिछली फसल (Rotation)' : 'Previous Crop'}
            </label>
            <select
              value={farmInput.previous_crop}
              onChange={(e) => setFarmInput({ ...farmInput, previous_crop: e.target.value })}
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            >
              <option value="Paddy (धान)">धान (Paddy)</option>
              <option value="Maize (मक्का)">मक्का (Maize)</option>
              <option value="Sugarcane (गन्ना)">गन्ना (Sugarcane)</option>
              <option value="Pulses (दलहन)">दलहन (Legumes)</option>
            </select>
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              {isHi ? 'किसान का मुख्य लक्ष्य' : 'Primary Goal'}
            </label>
            <select
              value={farmInput.primary_goal}
              onChange={(e) => setFarmInput({ ...farmInput, primary_goal: e.target.value })}
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            >
              <option value="max_profit">अधिकतम शुद्ध मुनाफा (Max Profit)</option>
              <option value="low_input">कम लागत व जोखिम (Low Risk)</option>
              <option value="highest_quality">सर्वोच्च गुणवत्ता व मंडी भाव</option>
              <option value="sustainable">टिकाऊ व प्राकृतिक संतुलन</option>
            </select>
          </div>

          {/* Soil Values */}
          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              pH मान (आदर्श: 6.5 - 7.5)
            </label>
            <input
              type="number"
              step="0.1"
              value={soilInput.ph}
              onChange={(e) => setSoilInput({ ...soilInput, ph: parseFloat(e.target.value) || 7.0 })}
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            />
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              जैविक कार्बन OC % (आदर्श &gt;0.75%)
            </label>
            <input
              type="number"
              step="0.05"
              value={soilInput.organic_carbon}
              onChange={(e) =>
                setSoilInput({ ...soilInput, organic_carbon: parseFloat(e.target.value) || 0.5 })
              }
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            />
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              उपलब्ध नाइट्रोजन (N kg/ha)
            </label>
            <input
              type="number"
              step="5"
              value={soilInput.nitrogen_kg_ha}
              onChange={(e) =>
                setSoilInput({ ...soilInput, nitrogen_kg_ha: parseFloat(e.target.value) || 250 })
              }
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            />
          </div>

          <div>
            <label className="font-semibold text-stone-600 block mb-1">
              उपलब्ध फास्फोरस (P kg/ha)
            </label>
            <input
              type="number"
              step="1"
              value={soilInput.phosphorus_kg_ha}
              onChange={(e) =>
                setSoilInput({ ...soilInput, phosphorus_kg_ha: parseFloat(e.target.value) || 15 })
              }
              className="w-full px-3 py-2 bg-stone-50 border border-stone-200 rounded-xl font-bold text-stone-800"
            />
          </div>
        </div>

        <div className="pt-2 flex justify-end">
          <button
            onClick={() => handleRunAnalysis(soilInput, farmInput)}
            disabled={loading}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-black text-xs sm:text-sm rounded-xl shadow-md transition-all active:scale-98 disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <RefreshCw className="w-4 h-4" />
            )}
            <span>{isHi ? 'पुनः विश्लेषण करें (Analyze Field)' : 'Re-calculate Intelligence'}</span>
          </button>
        </div>
      </div>

      {/* SECTION 1: Soil Health Scorecard & Amendments */}
      {soilReport && (
        <div className="bg-white rounded-3xl p-6 border border-stone-200 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-stone-100 pb-3">
            <div className="flex items-center gap-3">
              <div
                className={`w-14 h-14 rounded-2xl flex flex-col items-center justify-center font-black border ${getScoreColor(
                  soilReport.soil_health_score
                )}`}
              >
                <span className="text-xl leading-none">{soilReport.soil_health_score}</span>
                <span className="text-[10px] uppercase font-bold tracking-wider">/ 100</span>
              </div>
              <div>
                <h3 className="font-black text-stone-900 text-base">
                  {isHi ? 'मृदा स्वास्थ्य सूचकांक (Soil Health Card Score)' : 'Soil Health Index'}
                </h3>
                <p className="text-xs text-stone-600">
                  {soilReport.soil_reaction_label_hindi} • {soilReport.salinity_status_hindi} • NPK:{' '}
                  <span className="font-mono font-bold text-stone-800">
                    {soilReport.npk_ratio_actual}
                  </span>{' '}
                  ({isHi ? 'आदर्श 4:2:1' : 'Ideal 4:2:1'})
                </p>
              </div>
            </div>

            <div className="text-xs bg-stone-50 border border-stone-200 px-3 py-2 rounded-xl text-stone-600">
              🏷️ {isHi ? 'मृदा कार्ड विश्लेषण:' : 'Summary:'}{' '}
              <span className="font-semibold text-stone-800">{soilReport.summary_hindi}</span>
            </div>
          </div>

          {/* Nutrient Badges */}
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
            {Object.entries(soilReport.parameters).map(([key, item]) => (
              <div
                key={key}
                className="bg-stone-50/80 rounded-xl p-2.5 border border-stone-200 flex flex-col justify-between"
              >
                <div>
                  <span className="text-[11px] font-bold text-stone-600 block truncate">
                    {item.parameter}
                  </span>
                  <div className="flex items-baseline gap-1 mt-0.5">
                    <span className="text-base font-black text-stone-900">{item.value}</span>
                    <span className="text-[10px] text-stone-500 font-semibold">{item.unit}</span>
                  </div>
                </div>
                <div className="mt-2">
                  <span
                    className={`inline-block text-[10px] font-black px-1.5 py-0.5 rounded-md border ${getRatingBadge(
                      item.rating
                    )}`}
                  >
                    {item.rating_hindi}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Corrective Amendments Banner */}
          {soilReport.amendments.length > 0 && (
            <div className="bg-amber-50/70 border border-amber-200 rounded-2xl p-3.5 space-y-2">
              <div className="flex items-center gap-2 text-xs font-black text-amber-900">
                <ShieldCheck className="w-4 h-4 text-amber-700" />
                <span>
                  {isHi
                    ? 'सरकारी मृदा स्वास्थ्य कार्ड अनुशंसित सुधार (Soil Amendments Required):'
                    : 'Recommended Soil Health Amendments:'}
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                {soilReport.amendments.map((amend, idx) => (
                  <div
                    key={idx}
                    className="bg-white/80 border border-amber-200 rounded-xl p-2 flex items-start gap-2"
                  >
                    <span className="w-5 h-5 rounded-full bg-amber-200 text-amber-900 font-bold flex items-center justify-center flex-shrink-0 text-[11px]">
                      {idx + 1}
                    </span>
                    <div>
                      <span className="font-bold text-stone-900 block">{amend.title_hindi}</span>
                      <span className="text-stone-600 text-[11px] leading-relaxed">
                        {amend.action_hindi}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* SECTION 2: Crop Recommendation Ranking Cards */}
      {recommendationData && recommendationData.recommended_crops.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-black text-stone-900 flex items-center gap-2">
                <Award className="w-5 h-5 text-amber-600" />
                {isHi ? 'वैज्ञानिक फसल अनुशंसा व वरीयता' : 'Multi-Criteria Crop Ranking'}
              </h2>
              <p className="text-xs text-stone-500">
                {isHi
                  ? 'मिट्टी, पानी, फसल चक्र और जोखिम-आधारित मुनाफे के अनुसार रैंक की गई फसलें:'
                  : 'Crops ranked on soil compatibility, water source, rotation, and risk-adjusted economics:'}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {recommendationData.recommended_crops.map((cand) => {
              const isSelected = selectedCrop?.crop_id === cand.crop_id;
              const expectedEco = cand.economics.scenarios.expected;

              return (
                <div
                  key={cand.crop_id}
                  onClick={() => handleSelectCrop(cand)}
                  className={`cursor-pointer rounded-3xl p-5 border-2 transition-all relative flex flex-col justify-between ${
                    isSelected
                      ? 'border-emerald-600 bg-emerald-50/40 shadow-md ring-2 ring-emerald-500/20'
                      : 'border-stone-200 bg-white hover:border-emerald-300 hover:shadow-xs'
                  }`}
                >
                  {/* Top Rank Badge */}
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="w-6 h-6 rounded-full bg-stone-900 text-white text-xs font-black flex items-center justify-center">
                          #{cand.rank}
                        </span>
                        <h4 className="font-black text-stone-900 text-lg">{cand.crop_name_hindi}</h4>
                      </div>
                      <span className="text-xs text-stone-500 font-medium">
                        {cand.crop_name} • {cand.duration_days} {isHi ? 'दिन' : 'days'}
                      </span>
                    </div>

                    <div className="text-right">
                      <span className="text-2xl font-black text-emerald-700">
                        {cand.suitability_score}%
                      </span>
                      <span className="block text-[10px] font-bold text-stone-500 uppercase tracking-wider">
                        {cand.matching_tier_hindi}
                      </span>
                    </div>
                  </div>

                  {/* Profit Preview */}
                  <div className="bg-white rounded-2xl p-3 border border-stone-200/80 my-3">
                    <div className="flex justify-between items-baseline">
                      <span className="text-xs text-stone-500 font-medium">
                        {isHi ? 'अनुमानित शुद्ध लाभ/एकड़:' : 'Est. Net Profit/Acre:'}
                      </span>
                      <span className="text-base font-black text-emerald-800">
                        ₹{expectedEco.net_profit_per_acre.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="flex justify-between items-baseline mt-1">
                      <span className="text-xs text-stone-500 font-medium">
                        {isHi ? 'कुल खेत पर मुनाफा:' : 'Total Farm Net:'}
                      </span>
                      <span className="text-xs font-bold text-stone-800">
                        ₹{expectedEco.total_net_profit_farm.toLocaleString('en-IN')}
                      </span>
                    </div>
                  </div>

                  {/* Key Advantages */}
                  <div className="space-y-1 mb-3">
                    {cand.primary_advantages_hindi.slice(0, 2).map((adv, i) => (
                      <div key={i} className="flex items-start gap-1.5 text-xs text-stone-700">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 mt-0.5 flex-shrink-0" />
                        <span className="line-clamp-1">{adv}</span>
                      </div>
                    ))}
                  </div>

                  {/* Selection Button */}
                  <button
                    className={`w-full py-2 rounded-xl text-xs font-black transition-all ${
                      isSelected
                        ? 'bg-emerald-600 text-white shadow-xs'
                        : 'bg-stone-100 text-stone-700 hover:bg-stone-200'
                    }`}
                  >
                    {isSelected
                      ? isHi
                        ? 'चयनित फसल (Selected)'
                        : 'Currently Viewing'
                      : isHi
                      ? 'कार्ययोजना व अर्थशास्त्र देखें'
                      : 'View Plan & Economics'}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* SECTION 3: Deep Economics & 3-Scenario Profit Optimizer */}
      {selectedCrop && (
        <div className="bg-white rounded-3xl p-6 border border-stone-200 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-stone-100 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <CircleDollarSign className="w-5 h-5 text-emerald-600" />
                <h3 className="font-black text-stone-900 text-lg">
                  {isHi
                    ? `${selectedCrop.crop_name_hindi} • आर्थिक विश्लेषण एवं 3 परिदृश्य मॉडल`
                    : `${selectedCrop.crop_name} • 3-Scenario Economic Model`}
                </h3>
              </div>
              <p className="text-xs text-stone-500 mt-0.5">
                {isHi
                  ? 'CACP (A2+FL) लागत मॉडल व सरकारी न्यूनतम समर्थन मूल्य (MSP)/मंडी भाव पर आधारित वास्तविक गणना:'
                  : 'Grounded in CACP cost-of-cultivation and official MSP / Agmarknet price benchmarks:'}
              </p>
            </div>

            {/* Scenario Toggle */}
            <div className="flex items-center bg-stone-100 p-1 rounded-2xl border border-stone-200">
              <button
                onClick={() => setFinancialScenario('conservative')}
                className={`px-3 py-1.5 rounded-xl text-xs font-black transition-all ${
                  financialScenario === 'conservative'
                    ? 'bg-white text-stone-900 shadow-xs'
                    : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                {isHi ? 'रूढ़िवादी (कम)' : 'Conservative'}
              </button>
              <button
                onClick={() => setFinancialScenario('expected')}
                className={`px-3 py-1.5 rounded-xl text-xs font-black transition-all ${
                  financialScenario === 'expected'
                    ? 'bg-emerald-600 text-white shadow-xs'
                    : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                {isHi ? 'अपेक्षित (संतुलित)' : 'Expected'}
              </button>
              <button
                onClick={() => setFinancialScenario('optimistic')}
                className={`px-3 py-1.5 rounded-xl text-xs font-black transition-all ${
                  financialScenario === 'optimistic'
                    ? 'bg-white text-stone-900 shadow-xs'
                    : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                {isHi ? 'आशावादी (अधिकतम)' : 'Optimistic'}
              </button>
            </div>
          </div>

          {/* Scenario Numbers Grid */}
          {(() => {
            const eco = selectedCrop.economics;
            const sc = eco.scenarios[financialScenario];

            return (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="bg-stone-50 rounded-2xl p-4 border border-stone-200">
                    <span className="text-xs text-stone-500 font-semibold block">
                      {isHi ? 'अनुमानित पैदावार' : 'Expected Yield'}
                    </span>
                    <span className="text-xl font-black text-stone-900 mt-1 block">
                      {sc.yield_per_acre}{' '}
                      <span className="text-xs font-medium text-stone-600">
                        {isHi ? 'क्विंटल/एकड़' : 'q/acre'}
                      </span>
                    </span>
                    <span className="text-[11px] text-stone-500 mt-1 block">
                      {isHi ? 'कुल खेत:' : 'Total:'}{' '}
                      {(sc.yield_per_acre * farmInput.farm_size_acres).toFixed(1)}{' '}
                      {isHi ? 'क्विंटल' : 'q'}
                    </span>
                  </div>

                  <div className="bg-stone-50 rounded-2xl p-4 border border-stone-200">
                    <span className="text-xs text-stone-500 font-semibold block">
                      {isHi ? 'अनुमानित विक्रय दर' : 'Selling Price'}
                    </span>
                    <span className="text-xl font-black text-stone-900 mt-1 block">
                      ₹{sc.selling_price.toLocaleString('en-IN')}{' '}
                      <span className="text-xs font-medium text-stone-600">
                        {isHi ? '/क्विंटल' : '/q'}
                      </span>
                    </span>
                    <span className="text-[11px] text-emerald-700 font-semibold mt-1 block">
                      {isHi ? 'MSP / मंडी मानक' : 'Official Benchmark'}
                    </span>
                  </div>

                  <div className="bg-stone-50 rounded-2xl p-4 border border-stone-200">
                    <span className="text-xs text-stone-500 font-semibold block">
                      {isHi ? 'लागत (A2+FL)' : 'Cultivation Cost'}
                    </span>
                    <span className="text-xl font-black text-stone-900 mt-1 block">
                      ₹{eco.total_cost_per_acre.toLocaleString('en-IN')}{' '}
                      <span className="text-xs font-medium text-stone-600">
                        {isHi ? '/एकड़' : '/acre'}
                      </span>
                    </span>
                    <span className="text-[11px] text-stone-500 mt-1 block">
                      {isHi ? 'कुल खेत लागत:' : 'Total Cost:'} ₹
                      {eco.total_cost_farm.toLocaleString('en-IN')}
                    </span>
                  </div>

                  <div className="bg-emerald-50 rounded-2xl p-4 border border-emerald-300">
                    <span className="text-xs text-emerald-800 font-bold block">
                      {isHi ? 'शुद्ध मुनाफा (Net Profit)' : 'Net Profit'}
                    </span>
                    <span className="text-xl font-black text-emerald-900 mt-1 block">
                      ₹{sc.net_profit_per_acre.toLocaleString('en-IN')}{' '}
                      <span className="text-xs font-bold text-emerald-700">
                        {isHi ? '/एकड़' : '/acre'}
                      </span>
                    </span>
                    <span className="text-xs text-emerald-800 font-black mt-1 block">
                      {isHi ? 'कुल खेत शुद्ध लाभ:' : 'Total Farm Net:'} ₹
                      {sc.total_net_profit_farm.toLocaleString('en-IN')} (ROI {sc.roi_pct}%)
                    </span>
                  </div>
                </div>

                {/* Scenario Assumptions Pill */}
                <div className="bg-stone-50 border border-stone-200 rounded-2xl p-3 text-xs text-stone-700 flex items-start gap-2">
                  <Info className="w-4 h-4 text-stone-500 mt-0.5 flex-shrink-0" />
                  <span>
                    <strong className="text-stone-900">
                      {isHi ? 'परिदृश्य की मुख्य मान्यताएं:' : 'Assumptions:'}
                    </strong>{' '}
                    {sc.assumptions_hindi}
                  </span>
                </div>

                {/* Cost Breakdown Accordion Preview */}
                <div className="bg-stone-50/70 border border-stone-200 rounded-2xl p-4 space-y-2">
                  <span className="text-xs font-black text-stone-900 block">
                    {isHi
                      ? 'लागत मद विवरण (CACP Breakdown per Acre):'
                      : 'CACP Cost Breakdown per Acre:'}
                  </span>
                  <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2 text-xs">
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">{isHi ? 'बीज' : 'Seeds'}</span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.seed.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'खाद/उर्वरक' : 'Fertilizers'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.fertilizer.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'सिंचाई/ईंधन' : 'Irrigation'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.irrigation.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'कीट नियंत्रण' : 'Protection'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.plant_protection.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'ट्रैक्टर/जुताई' : 'Machinery'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.machinery.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'मानव श्रम' : 'Labor'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.labor.toLocaleString('en-IN')}
                      </span>
                    </div>
                    <div className="bg-white p-2 rounded-xl border border-stone-200">
                      <span className="text-stone-500 block text-[11px]">
                        {isHi ? 'कटाई/पैकिंग' : 'Post-Harvest'}
                      </span>
                      <span className="font-bold text-stone-900">
                        ₹{eco.cost_details.post_harvest.toLocaleString('en-IN')}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            );
          })()}
        </div>
      )}

      {/* SECTION 4: Smart 6-Stage Cultivation Roadmap & Fertilizer Bags */}
      {cultivationPlan && (
        <div className="bg-white rounded-3xl p-6 border border-stone-200 shadow-sm space-y-5">
          <div className="border-b border-stone-100 pb-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="font-black text-stone-900 text-lg flex items-center gap-2">
                <Sprout className="w-5 h-5 text-emerald-600" />
                <span>
                  {isHi
                    ? `${cultivationPlan.crop_name_hindi} • 6-चरणीय वैज्ञानिक कार्ययोजना`
                    : `${cultivationPlan.crop_name} • 6-Stage Cultivation Roadmap`}
                </span>
                {planLoading && <Loader2 className="w-4 h-4 animate-spin text-emerald-600" />}
              </h3>
              <p className="text-xs text-stone-500 mt-0.5">
                {isHi
                  ? `खेत का आकार: ${cultivationPlan.farm_size_acres} एकड़ | अनुमोदित प्रजातियां: ${cultivationPlan.variety_selected}`
                  : `Farm size: ${cultivationPlan.farm_size_acres} acres | Recommended Varieties: ${cultivationPlan.variety_selected}`}
              </p>
            </div>

            {/* Total Fertilizer Bag Calculation Box */}
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-3 flex items-center gap-3">
              <span className="text-xs font-black text-emerald-900">
                {isHi ? 'कुल आवश्यक खाद (खेत हेतु):' : 'Farm Fertilizer Bags:'}
              </span>
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-800">
                <span className="px-2 py-0.5 bg-white rounded-lg border border-emerald-200">
                  यूरिया: {cultivationPlan.total_fertilizer_budget_bags.urea_bags_45kg} बैग
                </span>
                <span className="px-2 py-0.5 bg-white rounded-lg border border-emerald-200">
                  डीएपी: {cultivationPlan.total_fertilizer_budget_bags.dap_bags_50kg} बैग
                </span>
                <span className="px-2 py-0.5 bg-white rounded-lg border border-emerald-200">
                  पोटाश: {cultivationPlan.total_fertilizer_budget_bags.mop_bags_50kg} बैग
                </span>
              </div>
            </div>
          </div>

          {/* Seed rate */}
          <div className="bg-stone-50 border border-stone-200 rounded-2xl p-3 text-xs text-stone-700 flex items-center justify-between">
            <span>
              🌱 <strong className="text-stone-900">{isHi ? 'बीज दर अनुशंसा:' : 'Seed Rate:'}</strong>{' '}
              {cultivationPlan.seed_rate_recommendation}
            </span>
            <span className="text-emerald-700 font-bold hidden sm:inline">
              ✓ {isHi ? 'प्रमाणित बीज उपचार अनिवार्य' : 'Certified Seed Treatment'}
            </span>
          </div>

          {/* Chronological 6-Stage Accordion */}
          <div className="space-y-3">
            {cultivationPlan.stages.map((stage) => {
              const isExpanded = expandedStage === stage.stage_number;

              return (
                <div
                  key={stage.stage_id}
                  className="border border-stone-200 rounded-2xl overflow-hidden transition-all"
                >
                  <button
                    onClick={() => setExpandedStage(isExpanded ? null : stage.stage_number)}
                    className="w-full px-4 py-3.5 bg-stone-50/70 hover:bg-stone-100 flex items-center justify-between text-left transition-all"
                  >
                    <div className="flex items-center gap-3">
                      <span className="w-7 h-7 rounded-full bg-emerald-600 text-white font-black text-xs flex items-center justify-center">
                        {stage.stage_number}
                      </span>
                      <div>
                        <span className="font-black text-stone-900 text-sm block">
                          {stage.stage_name_hindi} ({stage.stage_name})
                        </span>
                        <span className="text-xs text-stone-500 font-semibold">
                          📅 {stage.day_range}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-emerald-700 hidden sm:inline">
                        {stage.critical_activities_hindi.length} {isHi ? 'मुख्य गतिविधियां' : 'activities'}
                      </span>
                      {isExpanded ? (
                        <ChevronUp className="w-5 h-5 text-stone-400" />
                      ) : (
                        <ChevronDown className="w-5 h-5 text-stone-400" />
                      )}
                    </div>
                  </button>

                  {isExpanded && (
                    <div className="p-4 bg-white space-y-3 text-xs border-t border-stone-200">
                      <div>
                        <strong className="text-stone-900 block mb-1">
                          {isHi ? '📋 इस चरण की प्राथमिक गतिविधियां:' : 'Critical Activities:'}
                        </strong>
                        <ul className="list-disc list-inside space-y-1 text-stone-700">
                          {stage.critical_activities_hindi.map((act, i) => (
                            <li key={i}>{act}</li>
                          ))}
                        </ul>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                        <div className="bg-emerald-50/70 p-3 rounded-xl border border-emerald-200">
                          <span className="font-black text-emerald-900 block mb-0.5">
                            🌾 {isHi ? 'उर्वरक/खाद निर्देश:' : 'Fertilizer Advice:'}
                          </span>
                          <span className="text-emerald-800 leading-relaxed block">
                            {stage.fertilizer_recommendation_hindi}
                          </span>
                        </div>

                        <div className="bg-sky-50/70 p-3 rounded-xl border border-sky-200">
                          <span className="font-black text-sky-900 block mb-0.5">
                            💧 {isHi ? 'सिंचाई प्रबंधन:' : 'Irrigation Guide:'}
                          </span>
                          <span className="text-sky-800 leading-relaxed block">
                            {stage.irrigation_guidance_hindi}
                          </span>
                        </div>
                      </div>

                      <div className="bg-amber-50/70 p-3 rounded-xl border border-amber-200">
                        <span className="font-black text-amber-900 block mb-0.5">
                          🔍 {isHi ? 'रोग व कीट निगरानी (ICAR):' : 'Pest/Disease Vigilance:'}
                        </span>
                        <span className="text-amber-800 leading-relaxed block">
                          {stage.pest_and_disease_vigilance_hindi}
                        </span>
                      </div>

                      <div className="bg-purple-50/70 p-3 rounded-xl border border-purple-200">
                        <span className="font-black text-purple-900 block mb-0.5">
                          ⭐ {isHi ? 'फसल गुणवत्ता व दाना वजन सुधार टिप:' : 'Quality & Yield Tip:'}
                        </span>
                        <span className="text-purple-800 leading-relaxed block">
                          {stage.quality_tip_hindi}
                        </span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Mandi & Harvesting Strategy Box */}
          <div className="bg-gradient-to-r from-stone-900 to-emerald-950 text-white rounded-2xl p-4 space-y-2">
            <span className="text-xs font-black text-amber-300 block">
              🏪 {isHi ? 'मंडी विपणन व अधिकतम लाभ रणनीति:' : 'Mandi Strategy & Premium Realization:'}
            </span>
            <p className="text-xs text-stone-200 leading-relaxed">
              {cultivationPlan.harvest_and_mandi_strategy_hindi}
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
