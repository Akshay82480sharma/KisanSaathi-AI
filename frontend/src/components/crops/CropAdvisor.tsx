import React, { useRef, useState } from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { useSpeaker } from '../../hooks/useSpeaker';
import { analyzeSoilHealth, ApiError, getCropVoiceSummary, getCultivationPlan, getRecommendedCrops } from '../../services/api';
import { CropCandidate, CultivationPlanResponse, FarmProfilePayload, SoilAnalysisResponse, SoilInputPayload } from '../../types/api';
import { rupees } from '../../utils/formatters';
import { CropDetail } from './CropDetail';
import { CROP_NAMES, CropRanges } from './CropRanges';
import { FieldForm } from './FieldForm';
import { SoilResults } from './SoilResults';

interface Result {
  input: { soil: SoilInputPayload; farm: FarmProfilePayload };
  soil: SoilAnalysisResponse;
  crops: CropCandidate[];
}

export const CropAdvisor: React.FC = () => {
  const { tr } = useLanguage();
  const speaker = useSpeaker();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [crop, setCrop] = useState<CropCandidate | null>(null);
  const [plan, setPlan] = useState<CultivationPlanResponse | null>(null);
  const [planState, setPlanState] = useState<'loading' | 'ready' | 'none' | 'failed'>('loading');
  const [preparing, setPreparing] = useState(false);
  const [voiceNote, setVoiceNote] = useState(false);
  const wanted = useRef(0);
  const answer = useRef<HTMLDivElement | null>(null);

  const openCrop = async (next: CropCandidate, input: Result['input']) => {
    speaker.stop();
    setVoiceNote(false);
    setCrop(next);
    setPlan(null);
    setPlanState('loading');
    const request = ++wanted.current; // A slow reply for an earlier crop must not replace this one
    try {
      const steps = await getCultivationPlan(next.crop_id, input.farm.farm_size_acres, input.soil);
      if (request !== wanted.current) return;
      setPlan(steps);
      setPlanState('ready');
    } catch (err) {
      if (request === wanted.current) setPlanState(err instanceof ApiError && err.statusCode === 404 ? 'none' : 'failed');
    }
  };

  const find = async (soil: SoilInputPayload, farm: FarmProfilePayload) => {
    setBusy(true);
    setError(null);
    try {
      const [report, ranked] = await Promise.all([analyzeSoilHealth(soil), getRecommendedCrops({ soil, farm })]);
      const next = { input: { soil, farm }, soil: report, crops: ranked.recommended_crops };
      setResult(next);
      if (next.crops[0]) openCrop(next.crops[0], next.input);
      requestAnimationFrame(() => answer.current?.scrollIntoView({ behavior: 'instant', block: 'start' }));
    } catch {
      setError(tr('फसलें नहीं आ सकीं। इंटरनेट देखकर दोबारा दबाएं।', 'The crops did not load. Check your connection and try again.'));
    } finally {
      setBusy(false);
    }
  };

  const listen = async () => {
    if (speaker.speaking) return speaker.stop();
    if (!crop) return;
    setPreparing(true);
    setVoiceNote(false);
    try {
      const money = crop.economics.scenarios.expected;
      const summary = await getCropVoiceSummary({
        top_crop_name_hindi: crop.crop_name_hindi,
        suitability_score: crop.suitability_score,
        expected_profit_acre_inr: money.net_profit_per_acre,
        total_profit_farm_inr: money.total_net_profit_farm,
        key_advice_hindi: crop.primary_advantages_hindi.slice(0, 2).join('। ') + '।',
      });
      setVoiceNote(!(await speaker.say(summary.responseText, summary.speechSimulated ? null : summary.audioBlob)));
    } catch {
      setVoiceNote(true);
    } finally {
      setPreparing(false);
    }
  };

  const best = result?.crops[0];
  const acres = result?.input.farm.farm_size_acres ?? 0;

  return (
    <div>
      <h1 className="text-[1.75rem] sm:text-4xl">{tr('इस रबी में क्या बोएं?', 'What should you sow this winter?')}</h1>
      <p className="mt-1.5 max-w-2xl text-muted">{tr('मिट्टी, पानी और बजट बताएं। पांच रबी फसलों की कमाई, खर्च और जोखिम साथ में देखें। अभी पश्चिमी उत्तर प्रदेश के लिए।', 'Give your soil, water and budget. Compare income, cost and risk for five winter crops. For western Uttar Pradesh only, for now.')}</p>
      <div className="mt-6 grid items-start gap-5 lg:grid-cols-[23rem_minmax(0,1fr)]">
        <div className={result ? 'order-2 lg:order-none' : ''}>
          <FieldForm busy={busy} onSubmit={find} />
          {error && <p role="alert" className="mt-3 rounded-lg border border-danger bg-danger-soft px-4 py-3">{error}</p>}
        </div>

        {result && best && crop ? (
          <div ref={answer} id="answer" className="min-w-0 space-y-5">
            <section className="rounded-xl bg-leaf p-5 text-white sm:p-6">
              <p>{tr('आपके खेत के लिए सबसे अच्छी', 'Best for your field')}</p>
              <h2 className="mt-1 text-4xl sm:text-5xl">{tr(...CROP_NAMES[best.crop_id])}</h2>
              <p className="mt-2 text-lg">
                {tr(`${acres} एकड़ पर सामान्य साल में करीब `, `About `)}
                <strong className="text-mustard">{rupees(best.economics.scenarios.expected.total_net_profit_farm)}</strong>
                {tr(' की बचत', ` left after costs in a normal year, on ${acres} acres`)}
              </p>
            </section>
            <CropRanges crops={result.crops} acres={acres} budget={result.input.farm.budget_inr} selected={crop.crop_id} onSelect={(next) => { openCrop(next, result.input); document.getElementById('crop-detail')?.scrollIntoView({ behavior: 'smooth' }); }} />
            <CropDetail key={crop.crop_id} crop={crop} acres={acres} plan={plan} planState={planState} onRetryPlan={() => openCrop(crop, result.input)} speaking={speaker.speaking} preparing={preparing} onListen={listen} />
            {voiceNote && <p role="alert" className="rounded-lg border border-mustard bg-mustard-soft px-4 py-3">{tr('आवाज़ की सेवा अभी चालू नहीं है और इस फ़ोन में हिन्दी आवाज़ नहीं मिली।', 'The voice service is off, and this device has no Hindi voice.')}</p>}
            <SoilResults soil={result.soil} ph={result.input.soil.ph} />
          </div>
        ) : (
          <div className="hidden rounded-xl border-2 border-dashed border-line p-10 text-center text-muted lg:block">
            {tr('बाईं ओर खेत की जानकारी भरें। फसलें यहां दिखेंगी।', 'Fill in your field on the left. The crops will show here.')}
          </div>
        )}
      </div>
    </div>
  );
};
