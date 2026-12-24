import React, { useState } from 'react';
import { ChevronDown, Loader2, Square, Volume2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { CropCandidate, CropCostDetails, CultivationPlanResponse } from '../../types/api';
import { rupees } from '../../utils/formatters';
import { CROP_NAMES } from './CropRanges';

type Year = 'conservative' | 'expected' | 'optimistic';
const YEARS: [Year, string, string][] = [
  ['conservative', 'खराब साल', 'Bad year'],
  ['expected', 'सामान्य', 'Normal'],
  ['optimistic', 'अच्छा साल', 'Good year'],
];

const COSTS: [keyof CropCostDetails, string, string][] = [
  ['seed', 'बीज', 'Seed'],
  ['fertilizer', 'खाद', 'Fertiliser'],
  ['irrigation', 'सिंचाई', 'Water'],
  ['plant_protection', 'दवा', 'Crop protection'],
  ['machinery', 'जुताई और मशीन', 'Tractor and machines'],
  ['labor', 'मज़दूरी', 'Labour'],
  ['post_harvest', 'भराई और ढुलाई', 'Bagging and transport'],
];

interface Props {
  crop: CropCandidate;
  acres: number;
  plan: CultivationPlanResponse | null;
  planState: 'loading' | 'ready' | 'none' | 'failed';
  onRetryPlan: () => void;
  speaking: boolean;
  preparing: boolean;
  onListen: () => void;
}

export const CropDetail: React.FC<Props> = ({ crop, acres, plan, planState, onRetryPlan, speaking, preparing, onListen }) => {
  const { language, tr } = useLanguage();
  const [year, setYear] = useState<Year>('expected');
  const name = tr(...(CROP_NAMES[crop.crop_id] ?? [crop.crop_name_hindi, crop.crop_name]));
  const money = crop.economics.scenarios[year];
  const cost = crop.economics.total_cost_farm;
  const left = money.total_net_profit_farm;
  const biggest = Math.max(...COSTS.map(([key]) => crop.economics.cost_details[key]));
  const scores = crop.scores_breakdown;

  return (
    <section aria-labelledby="crop-title" id="crop-detail" className="panel p-4 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="crop-title" className="text-2xl">{name}</h2>
          <p className="note" lang="hi">{tr('बुवाई', 'Sowing')}: {crop.sowing_window}. {tr('समय', 'Time')}: {crop.duration_days}</p>
        </div>
        <button type="button" id="listen" onClick={onListen} disabled={preparing} className="btn btn-line">
          {preparing ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" /> : speaking ? <Square className="h-4 w-4" fill="currentColor" aria-hidden="true" /> : <Volume2 className="h-5 w-5" aria-hidden="true" />}
          {speaking ? tr('रोकें', 'Stop') : tr('सलाह सुनें', 'Listen in Hindi')}
        </button>
      </div>

      <h3 className="mt-6 text-lg">{tr(`${acres} एकड़ का हिसाब`, `The money, for ${acres} acres`)}</h3>
      <div role="group" aria-label={tr('साल कैसा रहे', 'Kind of year')} className="mt-3 grid grid-cols-3 rounded-lg border border-line bg-page p-1">
        {YEARS.map(([key, hi, en]) => (
          <button key={key} type="button" data-year={key} aria-pressed={year === key} onClick={() => setYear(key)} className={`min-h-[46px] rounded-md px-1 text-[15px] font-medium leading-tight ${year === key ? 'bg-leaf text-white' : 'hover:bg-leaf-soft'}`}>
            {tr(hi, en)}
          </button>
        ))}
      </div>
      <dl className="mt-4 divide-y divide-line border-y border-line">
        <Row label={tr('फसल बेचकर आए', 'Money in')} value={rupees(left + cost)} note={tr(`${money.yield_per_acre} क्विंटल/एकड़, ₹${money.selling_price.toLocaleString('en-IN')}/क्विंटल पर`, `${money.yield_per_acre} quintals an acre, at ₹${money.selling_price.toLocaleString('en-IN')} a quintal`)} />
        <Row label={tr('खर्च', 'Money out')} value={rupees(cost)} />
        <Row strong label={left < 0 ? tr('नुकसान', 'Loss') : tr('बचत', 'Left for you')} value={rupees(left)} />
      </dl>
      <p className="note mt-2">{tr('भाव और खर्च ऐप में रखे अनुमान हैं, आज का मंडी भाव नहीं। बेचने से पहले मंडी में पूछें।', "Prices and costs are estimates stored in the app, not today's market rate. Check your mandi before you decide.")}</p>

      <details className="group mt-4 border-t border-line">
        <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between font-semibold [&::-webkit-details-marker]:hidden">
          {tr('एक एकड़ में खर्च कहां जाता है', 'Where the money goes, per acre')}
          <ChevronDown className="h-5 w-5 group-open:rotate-180" aria-hidden="true" />
        </summary>
        <ul className="space-y-2.5 pb-3">
          {COSTS.map(([key, hi, en]) => (
            <li key={key} className="grid grid-cols-[8.5rem_1fr_4.5rem] items-center gap-3 text-[15px]">
              <span className="leading-tight">{tr(hi, en)}</span>
              <span className="h-3 rounded bg-[#e6ebe2]" aria-hidden="true"><span className="block h-full rounded bg-leaf-mid" style={{ width: `${(crop.economics.cost_details[key] / biggest) * 100}%` }} /></span>
              <span className="text-right">{rupees(crop.economics.cost_details[key])}</span>
            </li>
          ))}
        </ul>
      </details>

      <h3 className="mt-6 text-lg">{tr('यह फसल इस खेत के लिए क्यों', 'Why this crop for this field')}</h3>
      <dl className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-4">
        {([['मिट्टी', 'Soil', scores.soil_compatibility], ['पानी', 'Water', scores.irrigation_compatibility], ['फसल चक्र', 'After last crop', scores.rotation_benefit], ['कमाई', 'Income', scores.profitability_score]] as const).map(([hi, en, score]) => (
          <div key={en} className="flex items-baseline justify-between gap-2 border-b border-line py-1.5 sm:block sm:border-0">
            <dt className="note">{tr(hi, en)}</dt>
            <dd className="font-semibold">{score}<span className="font-normal text-muted">/100</span></dd>
          </div>
        ))}
      </dl>
      <div lang="hi" className="mt-3 grid gap-4 sm:grid-cols-2">
        <TextList title={tr('फ़ायदे', 'Good points')} items={crop.primary_advantages_hindi} />
        <TextList title={tr('ध्यान रखें', 'Watch out for')} items={crop.cautions_and_risks_hindi} />
      </div>
      {language === 'en' && <p className="note mt-3">The farming notes and steps are only in Hindi for now.</p>}

      <h3 className="mt-8 text-lg">{tr('बुवाई से कटाई तक', 'From sowing to harvest')}</h3>
      {planState === 'loading' && <p className="mt-2 flex items-center gap-2 text-muted" role="status"><Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />{tr('कदम ला रहे हैं…', 'Getting the steps…')}</p>}
      {planState === 'none' && <p id="no-plan" className="mt-2 rounded-lg border border-mustard bg-mustard-soft px-4 py-3">{tr('इस फसल के कदम अभी ऐप में नहीं हैं। अपने कृषि विज्ञान केंद्र से पूछें।', 'The app has no steps for this crop yet. Ask your local KVK (farm science centre).')}</p>}
      {planState === 'failed' && (
        <div role="alert" className="mt-2 rounded-lg border border-danger bg-danger-soft p-4">
          <p>{tr('कदम नहीं आ सके।', 'The steps did not load.')}</p>
          <button type="button" className="btn btn-line mt-3" onClick={onRetryPlan}>{tr('दोबारा कोशिश करें', 'Try again')}</button>
        </div>
      )}
      {planState === 'ready' && plan && (
        <>
          <div id="bags" className="mt-3 rounded-lg bg-leaf-soft p-4">
            <p className="font-semibold">{tr(`${acres} एकड़ के लिए खाद`, `Fertiliser for ${acres} acres`)}</p>
            <dl className="mt-2 grid grid-cols-3 gap-2">
              {([['यूरिया', 'Urea', plan.total_fertilizer_budget_bags.urea_bags_45kg, 45], ['डीएपी', 'DAP', plan.total_fertilizer_budget_bags.dap_bags_50kg, 50], ['पोटाश', 'Potash', plan.total_fertilizer_budget_bags.mop_bags_50kg, 50]] as const).map(([hi, en, bags, kg]) => (
                <div key={en}>
                  <dd className="text-2xl font-bold leading-tight">{bags} <span className="text-base font-medium">{tr('बोरी', 'bags')}</span></dd>
                  <dt className="note">{tr(hi, en)}, {kg} {tr('किलो', 'kg')}</dt>
                </div>
              ))}
            </dl>
            <p className="note mt-2" lang="hi">{tr('बीज', 'Seed')}: {plan.seed_rate_recommendation}</p>
          </div>
          <ol className="mt-3 divide-y divide-line border-y border-line">
            {plan.stages.map((stage) => (
              <li key={`${crop.crop_id}-${stage.stage_id}`}>
                <details className="stage group" open={stage.stage_number === 1}>
                  <summary className="flex min-h-[60px] cursor-pointer list-none items-center gap-3 py-2.5 [&::-webkit-details-marker]:hidden">
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-leaf font-semibold text-white">{stage.stage_number}</span>
                    <span className="flex-1 leading-snug">
                      <span className="block font-semibold">{tr(stage.stage_name_hindi, stage.stage_name)}</span>
                      <span className="note" lang="hi">{stage.day_range}</span>
                    </span>
                    <ChevronDown className="h-5 w-5 shrink-0 group-open:rotate-180" aria-hidden="true" />
                  </summary>
                  <div lang="hi" className="pb-4 sm:pl-11">
                    <ul className="list-disc space-y-1.5 pl-5">{stage.critical_activities_hindi.map((item) => <li key={item}>{item}</li>)}</ul>
                    <dl className="mt-3 space-y-2.5">
                      {([['खाद', 'Fertiliser', stage.fertilizer_recommendation_hindi], ['पानी', 'Water', stage.irrigation_guidance_hindi], ['कीट और रोग', 'Pests and disease', stage.pest_and_disease_vigilance_hindi], ['सुझाव', 'Tip', stage.quality_tip_hindi]] as const)
                        .filter(([, , text]) => text && !text.startsWith('लागू नहीं'))
                        .map(([hi, en, text]) => (
                          <div key={en}>
                            <dt className="font-semibold">{tr(hi, en)}</dt>
                            <dd>{text}</dd>
                          </div>
                        ))}
                    </dl>
                  </div>
                </details>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
};

const Row: React.FC<{ label: string; value: string; note?: string; strong?: boolean }> = ({ label, value, note, strong }) => (
  <div className={`flex items-baseline justify-between gap-4 py-3 ${strong ? 'text-xl font-bold' : ''}`}>
    <dt>{label}{note && <span className="note block">{note}</span>}</dt>
    <dd className="whitespace-nowrap font-semibold">{value}</dd>
  </div>
);

const TextList: React.FC<{ title: string; items: string[] }> = ({ title, items }) => (
  <div>
    <p className="font-semibold">{title}</p>
    <ul className="mt-1 list-disc space-y-1 pl-5">{items.map((item) => <li key={item}>{item}</li>)}</ul>
  </div>
);
