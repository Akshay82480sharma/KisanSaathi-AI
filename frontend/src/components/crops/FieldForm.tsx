import React, { useId, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { FarmProfilePayload, SoilInputPayload } from '../../types/api';
import { SAMPLES } from './samples';

type SoilKey = Exclude<keyof SoilInputPayload, 'source'>;

const SOIL_FIELDS: { key: SoilKey; hi: string; en: string; unit: string; min: number; max: number }[] = [
  { key: 'ph', hi: 'pH', en: 'pH', unit: '', min: 3.5, max: 11 },
  { key: 'organic_carbon', hi: 'जैविक कार्बन', en: 'Organic carbon', unit: '%', min: 0, max: 10 },
  { key: 'nitrogen_kg_ha', hi: 'नाइट्रोजन (N)', en: 'Nitrogen (N)', unit: 'kg/ha', min: 0, max: 1500 },
  { key: 'phosphorus_kg_ha', hi: 'फास्फोरस (P)', en: 'Phosphorus (P)', unit: 'kg/ha', min: 0, max: 200 },
  { key: 'potassium_kg_ha', hi: 'पोटाश (K)', en: 'Potassium (K)', unit: 'kg/ha', min: 0, max: 1000 },
  { key: 'ec', hi: 'लवणता (EC)', en: 'Salt level (EC)', unit: 'dS/m', min: 0, max: 20 },
  { key: 'zinc_ppm', hi: 'जिंक (Zn)', en: 'Zinc (Zn)', unit: 'ppm', min: 0, max: 50 },
  { key: 'sulphur_ppm', hi: 'गंधक (S)', en: 'Sulphur (S)', unit: 'ppm', min: 0, max: 100 },
];

const CHOICES: { key: 'irrigation_source' | 'previous_crop' | 'primary_goal'; hi: string; en: string; options: [string, string, string][] }[] = [
  { key: 'irrigation_source', hi: 'पानी का साधन', en: 'Water source', options: [['Tubewell', 'ट्यूबवेल', 'Tubewell'], ['Canal', 'नहर', 'Canal'], ['Rainfed', 'सिर्फ़ बारिश', 'Rain only'], ['Drip', 'ड्रिप', 'Drip']] },
  { key: 'previous_crop', hi: 'पिछली फसल', en: 'Last crop', options: [['Paddy (धान)', 'धान', 'Paddy'], ['Maize (मक्का)', 'मक्का', 'Maize'], ['Sugarcane (गन्ना)', 'गन्ना', 'Sugarcane'], ['Legume (दलहन)', 'दलहन', 'Pulses']] },
  { key: 'primary_goal', hi: 'आप क्या चाहते हैं', en: 'What matters most', options: [['max_profit', 'ज़्यादा कमाई', 'More income'], ['low_input', 'कम खर्च, कम जोखिम', 'Low cost, low risk'], ['highest_quality', 'अच्छी क्वालिटी', 'Better quality'], ['sustainable', 'मिट्टी की सेहत', 'Soil health']] },
];

interface Props {
  busy: boolean;
  onSubmit: (soil: SoilInputPayload, farm: FarmProfilePayload) => void;
}

export const FieldForm: React.FC<Props> = ({ busy, onSubmit }) => {
  const { tr } = useLanguage();
  const id = useId();
  const [sample, setSample] = useState<string | null>(SAMPLES[0].id);
  // Kept as text, so a box can be emptied and retyped
  const [soil, setSoil] = useState(() => asText(SAMPLES[0].soil));
  const [farm, setFarm] = useState(SAMPLES[0].farm);
  const [acres, setAcres] = useState(String(SAMPLES[0].farm.farm_size_acres));
  const [budget, setBudget] = useState(String(SAMPLES[0].farm.budget_inr));

  const useSample = (picked: (typeof SAMPLES)[number]) => {
    setSample(picked.id);
    setSoil(asText(picked.soil));
    setFarm(picked.farm);
    setAcres(String(picked.farm.farm_size_acres));
    setBudget(String(picked.farm.budget_inr));
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const values = Object.fromEntries(SOIL_FIELDS.map(({ key }) => [key, Number(soil[key])])) as unknown as SoilInputPayload;
    onSubmit({ ...values, source: sample ? 'manual_entry' : 'soil_health_card' }, { ...farm, farm_size_acres: Number(acres), budget_inr: Number(budget) });
  };

  return (
    <form onSubmit={submit} className="panel p-4 sm:p-5">
      <fieldset>
        <legend className="field-label">{tr('नमूना खेत से देखें', 'Try an example field')}</legend>
        <div className="grid grid-cols-3 gap-2">
          {SAMPLES.map((s) => (
            <button key={s.id} type="button" data-sample={s.id} aria-pressed={sample === s.id} onClick={() => useSample(s)} className={`min-h-[52px] rounded-lg border px-1.5 text-[15px] font-medium leading-tight ${sample === s.id ? 'border-leaf bg-leaf text-white' : 'border-line hover:border-leaf'}`}>
              {tr(s.hi, s.en)}
            </button>
          ))}
        </div>
      </fieldset>

      <h2 className="mt-6 text-lg">{tr('आपका खेत', 'Your field')}</h2>
      <div className="mt-3 grid grid-cols-2 gap-3">
        <div>
          <label className="field-label" htmlFor={`${id}acres`}>{tr('ज़मीन (एकड़)', 'Land (acres)')}</label>
          <input id={`${id}acres`} className="field" type="number" inputMode="decimal" required min={0.1} max={500} step={0.1} value={acres} onChange={(e) => setAcres(e.target.value)} />
        </div>
        <div>
          <label className="field-label" htmlFor={`${id}budget`}>{tr('बजट (₹)', 'Budget (₹)')}</label>
          <input id={`${id}budget`} className="field" type="number" inputMode="numeric" required min={1000} step={500} value={budget} onChange={(e) => setBudget(e.target.value)} />
        </div>
        {CHOICES.map((choice) => (
          <div key={choice.key} className={choice.key === 'primary_goal' ? 'col-span-2' : ''}>
            <label className="field-label" htmlFor={id + choice.key}>{tr(choice.hi, choice.en)}</label>
            <select id={id + choice.key} className="field" value={farm[choice.key]} onChange={(e) => setFarm({ ...farm, [choice.key]: e.target.value })}>
              {choice.options.map(([value, hi, en]) => <option key={value} value={value}>{tr(hi, en)}</option>)}
            </select>
          </div>
        ))}
      </div>

      <h2 className="mt-6 text-lg">{tr('मिट्टी की जांच', 'Soil test')}</h2>
      <p className="note">{tr('ये नंबर आपके मृदा स्वास्थ्य कार्ड पर हैं।', 'These numbers are on your Soil Health Card.')}</p>
      <div className="mt-3 grid grid-cols-2 gap-3">
        {SOIL_FIELDS.map((f) => (
          <div key={f.key}>
            <label className="field-label" htmlFor={id + f.key}>
              {tr(f.hi, f.en)} {f.unit && <span className="font-normal text-muted">{f.unit}</span>}
            </label>
            <input
              id={id + f.key}
              className="field"
              type="number"
              inputMode="decimal"
              required
              min={f.min}
              max={f.max}
              step="any"
              value={soil[f.key]}
              onChange={(e) => {
                setSample(null);
                setSoil({ ...soil, [f.key]: e.target.value });
              }}
            />
          </div>
        ))}
      </div>

      <button type="submit" id="find-crops" disabled={busy} className="btn btn-main mt-6 min-h-[56px] w-full text-lg">
        {busy && <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />}
        {busy ? tr('देख रहे हैं…', 'Checking…') : tr('मेरे खेत के लिए फसल देखें', 'Show crops for my field')}
      </button>
    </form>
  );
};

function asText(soil: SoilInputPayload): Record<SoilKey, string> {
  return Object.fromEntries(SOIL_FIELDS.map(({ key }) => [key, String(soil[key] ?? '')])) as Record<SoilKey, string>;
}
