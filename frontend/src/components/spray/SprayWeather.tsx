import React, { useCallback, useEffect, useState } from 'react';
import { Check, Loader2, LocateFixed, RefreshCw, X } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { PLACES, useFarmer } from '../../context/FarmerContext';
import { getWeather } from '../../services/api';
import { WeatherResponse } from '../../types/api';

export const SprayWeather: React.FC = () => {
  const { language, tr } = useLanguage();
  const { place, setPlace, locate, locating, locateFailed } = useFarmer();
  const [weather, setWeather] = useState<WeatherResponse | null>(null);
  const [readAt, setReadAt] = useState('');
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setState('loading');
    setWeather(null);
    getWeather(place.latitude, place.longitude)
      .then((reading) => {
        if (!current) return;
        // Sample values must never decide whether someone sprays today
        if (reading.simulated) return setState('failed');
        setWeather(reading);
        setReadAt(new Date().toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }));
        setState('ready');
      })
      .catch(() => current && setState('failed'));
    return () => { current = false; };
  }, [place, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const listed = PLACES.some((p) => p.en === place.en);

  // The same limits the server uses to decide
  const checks = weather && [
    { ok: weather.rain_prob_pct < 50, name: tr('अगले 6 घंटे में बारिश', 'Rain in the next 6 hours'), value: `${weather.rain_prob_pct}%`, limit: tr('50% से कम', 'under 50%') },
    { ok: weather.wind_speed_kmh < 15, name: tr('हवा', 'Wind'), value: `${weather.wind_speed_kmh} km/h`, limit: tr('15 से कम', 'under 15') },
    { ok: weather.temp_c >= 10 && weather.temp_c < 35, name: tr('तापमान', 'Temperature'), value: `${weather.temp_c}°C`, limit: tr('10 से 35 के बीच', '10 to 35') },
    { ok: weather.humidity_pct >= 30, name: tr('नमी', 'Humidity'), value: `${weather.humidity_pct}%`, limit: tr('30% से ज़्यादा', 'over 30%') },
  ];

  return (
    <div className="mx-auto w-full max-w-3xl">
      <h1 className="text-[1.75rem] sm:text-4xl">{tr('क्या अभी छिड़काव करें?', 'Is now a good time to spray?')}</h1>

      <div className="mt-5 grid grid-cols-[1fr_auto] items-end gap-2 sm:grid-cols-[16rem_auto]">
        <div>
          <label htmlFor="place" className="field-label">{tr('जगह', 'Place')}</label>
          <select id="place" className="field" value={listed ? place.en : 'here'} onChange={(e) => { const next = PLACES.find((p) => p.en === e.target.value); if (next) setPlace(next); }}>
            {!listed && <option value="here">{tr(place.hi, place.en)}</option>}
            {PLACES.map((p) => <option key={p.en} value={p.en}>{tr(p.hi, p.en)}</option>)}
          </select>
        </div>
        <button type="button" className="btn btn-line justify-self-start px-4" onClick={locate} disabled={locating}>
          {locating ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" /> : <LocateFixed className="h-5 w-5" aria-hidden="true" />}
          {tr('मेरी जगह', 'My location')}
        </button>
      </div>
      {locateFailed && <p role="alert" className="note mt-2">{tr('आपकी जगह नहीं मिली। सूची से चुनें।', 'Could not find your location. Pick a place from the list.')}</p>}

      <div className="mt-5" aria-live="polite">
        {state === 'loading' && <p className="panel flex min-h-[10rem] items-center justify-center gap-2 text-muted"><Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />{tr('अभी का मौसम देख रहे हैं…', 'Getting the weather now…')}</p>}

        {state === 'failed' && (
          <div role="alert" id="no-weather" className="rounded-xl border border-mustard bg-mustard-soft p-5">
            <h2 className="text-xl">{tr('अभी का मौसम नहीं मिला', "Could not get today's weather")}</h2>
            <p className="mt-1">{tr('इसलिए छिड़काव की सलाह नहीं दे सकते। थोड़ी देर में दोबारा देखें।', 'So there is no spray advice. Try again in a while.')}</p>
            <button type="button" className="btn btn-line mt-4" onClick={retry}>{tr('दोबारा देखें', 'Try again')}</button>
          </div>
        )}

        {state === 'ready' && weather && checks && (
          <>
            <section id="spray-answer" className={`rounded-xl p-5 text-white sm:p-7 ${weather.spray_feasible ? 'bg-leaf' : 'bg-danger'}`}>
              <h2 className="flex items-center gap-3 text-3xl sm:text-4xl">
                {weather.spray_feasible ? <Check className="h-9 w-9 shrink-0" strokeWidth={3} aria-hidden="true" /> : <X className="h-9 w-9 shrink-0" strokeWidth={3} aria-hidden="true" />}
                {weather.spray_feasible ? tr('हाँ, कर सकते हैं', 'Yes, you can') : tr('नहीं, अभी रुकें', 'No, wait')}
              </h2>
              <p className="mt-3 text-lg">{language === 'hi' ? weather.advisory : weather.advisory_en}</p>
            </section>
            <ul className="panel mt-4 divide-y divide-line">
              {checks.map((check) => (
                <li key={check.name} className="grid grid-cols-[1.75rem_1fr_auto] items-center gap-3 px-4 py-3">
                  {check.ok ? <Check className="h-6 w-6 text-leaf" strokeWidth={3} aria-label={tr('ठीक', 'OK')} /> : <X className="h-6 w-6 text-danger" strokeWidth={3} aria-label={tr('ठीक नहीं', 'Not OK')} />}
                  <span className="leading-snug">{check.name}<span className="note block">{tr('चाहिए', 'Needs')}: {check.limit}</span></span>
                  <strong className="text-xl">{check.value}</strong>
                </li>
              ))}
            </ul>
            <div className="mt-2 flex items-center justify-between gap-3">
              <p className="note">Open-Meteo, {readAt}. {tr('आसमान देखकर ही फैसला करें।', 'Look at the sky too before you decide.')}</p>
              <button type="button" onClick={retry} aria-label={tr('ताज़ा करें', 'Refresh')} className="grid h-12 w-12 shrink-0 place-items-center rounded-lg hover:bg-leaf-soft"><RefreshCw className="h-5 w-5" aria-hidden="true" /></button>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
