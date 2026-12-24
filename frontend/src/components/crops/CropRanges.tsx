import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { CropCandidate } from '../../types/api';
import { rupees } from '../../utils/formatters';

/** The server's Hindi names carry extra words, so the names shown here are kept short. */
export const CROP_NAMES: Record<string, [string, string]> = {
  wheat: ['गेहूं', 'Wheat'],
  mustard: ['सरसों', 'Mustard'],
  chickpea: ['चना', 'Chickpea'],
  potato: ['आलू', 'Potato'],
  green_pea: ['हरी मटर', 'Green pea'],
};

const RISK: Record<string, [string, string]> = {
  LOW: ['कम जोखिम', 'Low risk'],
  LOW_TO_MODERATE: ['कम से मध्यम जोखिम', 'Low to medium risk'],
  MODERATE: ['मध्यम जोखिम', 'Medium risk'],
  MODERATE_TO_HIGH: ['मध्यम से ज़्यादा जोखिम', 'Medium to high risk'],
  HIGH: ['ज़्यादा जोखिम', 'High risk'],
};

interface Props {
  crops: CropCandidate[];
  acres: number;
  budget: number;
  selected: string;
  onSelect: (crop: CropCandidate) => void;
}

/** One bar per crop, all on the same scale: bad year on the left end, good year on the right, normal year marked. */
export const CropRanges: React.FC<Props> = ({ crops, acres, budget, selected, onSelect }) => {
  const { tr } = useLanguage();
  const value = (crop: CropCandidate, year: 'conservative' | 'expected' | 'optimistic') => crop.economics.scenarios[year].total_net_profit_farm;
  const top = Math.max(...crops.map((c) => value(c, 'optimistic')));
  const bottom = Math.min(0, ...crops.map((c) => value(c, 'conservative')));
  const at = (n: number) => ((n - bottom) / (top - bottom)) * 100;

  return (
    <section aria-labelledby="ranges-title" className="panel overflow-hidden">
      <div className="p-4 pb-3 sm:p-5 sm:pb-3">
        <h2 id="ranges-title" className="text-xl">{tr('पांच फसलें, एक ही खेत', 'Five crops, same field')}</h2>
        <p className="note mt-1">
          {tr(`${acres} एकड़ पर खर्च निकालकर बचत। पट्टी खराब साल से अच्छे साल तक है, काली लकीर सामान्य साल है। क्रम सिर्फ़ कमाई से नहीं, मिट्टी, पानी, पिछली फसल और बजट से भी तय होता है।`, `What is left after costs, on ${acres} acres. The bar runs from a bad year to a good year. The dark line is a normal year. The order also counts soil, water, last crop and budget, not just income.`)}
        </p>
      </div>
      <ul>
        {crops.map((crop) => {
          const [low, mid, high] = [value(crop, 'conservative'), value(crop, 'expected'), value(crop, 'optimistic')];
          const name = tr(...(CROP_NAMES[crop.crop_id] ?? [crop.crop_name_hindi, crop.crop_name]));
          const costly = crop.economics.total_cost_farm > budget;
          return (
            <li key={crop.crop_id} className="border-t border-line">
              <button type="button" data-crop={crop.crop_id} aria-pressed={selected === crop.crop_id} onClick={() => onSelect(crop)} className={`grid w-full gap-x-4 gap-y-2 px-4 py-3.5 text-left sm:grid-cols-[11rem_1fr] sm:px-5 ${selected === crop.crop_id ? 'bg-leaf-soft shadow-[inset_5px_0_0_#1f4d2b]' : 'hover:bg-page'}`}>
                <span className="flex items-baseline justify-between gap-2 sm:block">
                  <span className="text-lg font-semibold">{crop.rank}. {name}</span>
                  <span className="note block">{tr(...(RISK[crop.economics.risk_profile] ?? ['', '']))}</span>
                </span>
                <span className="block">
                  <span className="relative block h-4 rounded bg-[#d5decf]" aria-hidden="true">
                    <span className="absolute inset-y-0 rounded bg-leaf-mid" style={{ left: `${at(low)}%`, width: `${at(high) - at(low)}%` }} />
                    <span className="absolute -inset-y-1 w-[3px] rounded-sm bg-ink" style={{ left: `calc(${at(mid)}% - 1.5px)` }} />
                  </span>
                  <span className="mt-1.5 flex flex-wrap justify-between gap-x-3 text-[15px]">
                    <span><strong className="text-lg font-semibold">{rupees(mid)}</strong> <span className="text-muted">{tr('सामान्य साल', 'normal year')}</span></span>
                    <span className="self-end text-muted">{rupees(low)} {tr('से', 'to')} {rupees(high)}</span>
                  </span>
                  {costly && <span className="mt-1 block text-[15px] font-medium text-mustard-dark">{tr(`खर्च ${rupees(crop.economics.total_cost_farm)}, बजट से ज़्यादा`, `Costs ${rupees(crop.economics.total_cost_farm)}, over your budget`)}</span>}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
};
