import { FarmProfilePayload, SoilInputPayload } from '../../types/api';

const farm: FarmProfilePayload = {
  farm_size_acres: 3,
  district: 'Meerut',
  state: 'Uttar Pradesh',
  irrigation_source: 'Tubewell',
  soil_type: 'Sandy Loam',
  primary_goal: 'max_profit',
  budget_inr: 50000,
  previous_crop: 'Paddy (धान)',
  season: 'Rabi',
};

/** Example fields, for trying the page without a soil card. */
export const SAMPLES: { id: string; hi: string; en: string; soil: SoilInputPayload; farm: FarmProfilePayload }[] = [
  {
    id: 'balanced',
    hi: 'संतुलित मिट्टी',
    en: 'Balanced soil',
    soil: { ph: 7.2, ec: 0.45, organic_carbon: 0.58, nitrogen_kg_ha: 265, phosphorus_kg_ha: 19, potassium_kg_ha: 230, zinc_ppm: 0.65, sulphur_ppm: 11 },
    farm,
  },
  {
    id: 'alkaline',
    hi: 'ऊसर मिट्टी',
    en: 'Alkaline soil',
    soil: { ph: 8.7, ec: 1.2, organic_carbon: 0.32, nitrogen_kg_ha: 190, phosphorus_kg_ha: 8.5, potassium_kg_ha: 160, zinc_ppm: 0.38, sulphur_ppm: 6 },
    farm: { ...farm, soil_type: 'Clay Loam', primary_goal: 'low_input', budget_inr: 35000 },
  },
  {
    id: 'poor',
    hi: 'कमज़ोर मिट्टी',
    en: 'Poor soil',
    soil: { ph: 6.9, ec: 0.35, organic_carbon: 0.41, nitrogen_kg_ha: 210, phosphorus_kg_ha: 14, potassium_kg_ha: 215, zinc_ppm: 0.48, sulphur_ppm: 7.5 },
    farm: { ...farm, farm_size_acres: 4, irrigation_source: 'Canal', primary_goal: 'sustainable', budget_inr: 45000, previous_crop: 'Maize (मक्का)' },
  },
];
