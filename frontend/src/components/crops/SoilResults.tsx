import React from 'react';
import { useLanguage } from '../../context/LanguageContext';
import { SoilAnalysisResponse } from '../../types/api';

const NAMES: Record<string, [string, string]> = {
  organic_carbon: ['जैविक कार्बन', 'Organic carbon'],
  nitrogen: ['नाइट्रोजन', 'Nitrogen'],
  phosphorus: ['फास्फोरस', 'Phosphorus'],
  potassium: ['पोटाश', 'Potassium'],
  zinc: ['जिंक', 'Zinc'],
  sulphur: ['गंधक', 'Sulphur'],
};
const RATINGS: Record<string, [string, string]> = {
  LOW: ['कम', 'Low'],
  DEFICIENT: ['कम', 'Low'],
  MEDIUM: ['ठीक', 'Fair'],
  HIGH: ['अच्छा', 'Good'],
  SUFFICIENT: ['अच्छा', 'Good'],
};
const PH: Record<string, [string, string]> = {
  STRONGLY_ACIDIC: ['बहुत अम्लीय', 'very acidic'],
  MODERATELY_ACIDIC: ['थोड़ी अम्लीय', 'slightly acidic'],
  NEUTRAL: ['ठीक', 'just right'],
  MODERATELY_ALKALINE: ['थोड़ी क्षारीय', 'slightly alkaline'],
  STRONGLY_ALKALINE_SODIC: ['ऊसर, बहुत क्षारीय', 'very alkaline'],
};

export const SoilResults: React.FC<{ soil: SoilAnalysisResponse; ph: number }> = ({ soil, ph }) => {
  const { tr } = useLanguage();
  return (
    <section aria-labelledby="soil-title" id="soil" className="panel p-4 sm:p-6">
      <h2 id="soil-title" className="text-xl">{tr('आपकी मिट्टी', 'Your soil')}</h2>
      <p className="mt-1"><strong className="text-2xl">{soil.soil_health_score}</strong><span className="text-muted">/100.</span> pH {ph}: {tr(...(PH[soil.soil_reaction] ?? [soil.soil_reaction_label_hindi, soil.soil_reaction]))}.</p>
      <table className="mt-3 w-full text-left">
        <thead className="note"><tr><th className="py-1 font-medium">{tr('क्या', 'What')}</th><th className="font-medium">{tr('आपका', 'Yours')}</th><th className="hidden font-medium sm:table-cell">{tr('सही मात्रा', 'Healthy range')}</th><th className="text-right font-medium">{tr('हाल', 'Level')}</th></tr></thead>
        <tbody>
          {/* The server also rates iron from a default value, which nobody entered */}
          {Object.entries(soil.parameters).filter(([key]) => key in NAMES).map(([key, item]) => {
            const low = item.rating === 'LOW' || item.rating === 'DEFICIENT';
            return (
              <tr key={key} className="border-t border-line">
                <th scope="row" className="py-2.5 pr-2 font-medium">{tr(...(NAMES[key]))}</th>
                <td className="whitespace-nowrap">{item.value} <span className="text-[15px] text-muted">{item.unit}</span></td>
                <td className="hidden text-muted sm:table-cell">{item.ideal_range}</td>
                <td className="text-right"><span className={`inline-block rounded-md px-2.5 py-0.5 text-[15px] font-semibold ${low ? 'bg-mustard text-ink' : 'bg-leaf-soft text-leaf'}`}>{tr(...(RATINGS[item.rating] ?? [item.rating_hindi, item.rating]))}</span></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {soil.amendments.length > 0 && (
        <>
          <h3 className="mt-6 text-lg">{tr('मिट्टी सुधारने के लिए', 'To improve it')}</h3>
          <ul lang="hi" className="amendments mt-2 divide-y divide-line border-y border-line">
            {soil.amendments.map((item) => (
              <li key={item.title} className="py-3">
                <p className="font-semibold">{item.material}</p>
                <p>{item.dosage}</p>
                <p className="note mt-0.5">{item.reason_hindi}</p>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
};
