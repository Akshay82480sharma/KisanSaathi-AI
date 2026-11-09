import React, { useEffect, useState } from 'react';
import {
  CloudSun,
  Droplets,
  CloudRain,
  Thermometer,
  MapPin,
  CheckCircle2,
  XCircle,
  LocateFixed,
  RefreshCw,
  Info,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { getWeather } from '../../services/api';
import { WeatherResponse } from '../../types/api';

interface WeatherWidgetProps {
  onWeatherFetched?: (w: WeatherResponse) => void;
}

export const WeatherWidget: React.FC<WeatherWidgetProps> = ({ onWeatherFetched }) => {
  const { language, t } = useLanguage();
  const { location, isLocating, requestLocation } = useFarmer();

  const [weather, setWeather] = useState<WeatherResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchWeatherData = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getWeather(location.latitude, location.longitude);
      setWeather(data);
      if (onWeatherFetched) {
        onWeatherFetched(data);
      }
    } catch (err: any) {
      console.error('Failed to load weather:', err);
      setError(
        language === 'hi'
          ? 'मौसम डेटा प्राप्त नहीं हो सका।'
          : 'Unable to retrieve weather data.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchWeatherData();
  }, [location.latitude, location.longitude]);

  return (
    <div className="w-full max-w-2xl mx-auto px-4 py-4 space-y-6">
      {/* Header & Location Controls */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-xl sm:text-2xl font-black text-stone-900 tracking-tight flex items-center gap-2">
            <CloudSun className="w-6 h-6 text-amber-500" />
            <span>{t.weather.title}</span>
          </h2>
          <p className="text-xs sm:text-sm text-stone-500 mt-0.5">
            {t.weather.subtitle}
          </p>
        </div>

        {/* GPS Auto-locate & Refresh */}
        <div className="flex items-center gap-2 self-end sm:self-center">
          <button
            onClick={() => requestLocation()}
            disabled={isLocating}
            className="flex items-center gap-1.5 px-3 py-2 rounded-2xl bg-white border border-stone-200 text-stone-700 hover:text-emerald-700 hover:border-emerald-500 text-xs font-bold transition-all shadow-xs active:scale-95 touch-target-accessible"
            title={t.weather.autoDetectGps}
          >
            <LocateFixed className={`w-4 h-4 ${isLocating ? 'animate-spin text-emerald-600' : ''}`} />
            <span>{isLocating ? t.weather.detectingGps : t.weather.autoDetectGps}</span>
          </button>

          <button
            onClick={fetchWeatherData}
            disabled={isLoading}
            className="p-2.5 rounded-2xl bg-white border border-stone-200 text-stone-700 hover:bg-stone-50 transition-colors shadow-xs"
            title="Refresh"
            aria-label="Refresh weather"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Current District & GPS Pill */}
      <div className="flex items-center gap-2 text-xs font-semibold text-stone-600 bg-stone-100/90 py-2 px-3.5 rounded-2xl w-fit">
        <MapPin className="w-3.5 h-3.5 text-emerald-700" />
        <span>
          {weather?.district || location.district || 'Varanasi'} (
          {location.latitude.toFixed(2)}°N, {location.longitude.toFixed(2)}°E)
        </span>
      </div>

      {/* Loading Skeleton */}
      {isLoading && !weather && (
        <div className="h-64 rounded-3xl bg-stone-100 animate-pulse flex items-center justify-center text-stone-400 font-bold text-sm">
          {language === 'hi' ? 'मौसम जानकारी लोड हो रही है...' : 'Loading weather data...'}
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-2xl text-red-900 text-xs sm:text-sm">
          {error}
        </div>
      )}

      {/* Main Weather Card */}
      {weather && (
        <div className="bg-white border border-stone-200 rounded-3xl p-5 sm:p-6 shadow-md space-y-6 animate-fadeIn">
          {/* Prominent Spray Feasibility Status Banner */}
          <div
            className={`p-4 rounded-2xl border-2 flex items-start gap-3.5 ${
              weather.spray_feasible
                ? 'bg-emerald-50/90 border-emerald-500 text-emerald-950'
                : 'bg-rose-50/90 border-rose-500 text-rose-950'
            }`}
          >
            {weather.spray_feasible ? (
              <CheckCircle2 className="w-7 h-7 text-emerald-600 shrink-0 mt-0.5" />
            ) : (
              <XCircle className="w-7 h-7 text-rose-600 shrink-0 mt-0.5" />
            )}

            <div>
              <span className="text-[11px] font-extrabold uppercase tracking-wider block">
                {language === 'hi' ? 'छिड़काव उपयुक्तता निर्णय' : 'Spray Feasibility Decision'}
              </span>
              <h3 className="text-base sm:text-lg font-black mt-0.5">
                {weather.spray_feasible
                  ? t.weather.sprayFeasible
                  : t.weather.sprayNotFeasible}
              </h3>
              <p className="text-xs sm:text-sm mt-1 opacity-90 leading-relaxed font-medium">
                {weather.advisory}
              </p>
            </div>
          </div>

          {/* Metric Grid */}
          <div className="grid grid-cols-3 gap-3">
            {/* Temperature */}
            <div className="bg-stone-50 border border-stone-200/80 rounded-2xl p-4 text-center">
              <Thermometer className="w-6 h-6 text-amber-500 mx-auto mb-1.5" />
              <span className="text-xs font-bold text-stone-500 block">
                {t.weather.temperature}
              </span>
              <span className="text-xl sm:text-2xl font-black text-stone-900 mt-1 block">
                {weather.temp_c.toFixed(1)}°C
              </span>
            </div>

            {/* Humidity */}
            <div className="bg-stone-50 border border-stone-200/80 rounded-2xl p-4 text-center">
              <Droplets className="w-6 h-6 text-sky-500 mx-auto mb-1.5" />
              <span className="text-xs font-bold text-stone-500 block">
                {t.weather.humidity}
              </span>
              <span className="text-xl sm:text-2xl font-black text-stone-900 mt-1 block">
                {weather.humidity_pct}%
              </span>
            </div>

            {/* Rain Probability */}
            <div className="bg-stone-50 border border-stone-200/80 rounded-2xl p-4 text-center">
              <CloudRain className="w-6 h-6 text-indigo-500 mx-auto mb-1.5" />
              <span className="text-xs font-bold text-stone-500 block">
                {t.weather.rainProb}
              </span>
              <span className="text-xl sm:text-2xl font-black text-stone-900 mt-1 block">
                {weather.rain_prob_pct}%
              </span>
            </div>
          </div>

          {/* Agricultural Spray Rules & Heuristics Card */}
          <div className="bg-stone-50 border border-stone-200/60 rounded-2xl p-4 text-xs text-stone-600 space-y-1.5">
            <div className="flex items-center gap-1.5 font-bold text-stone-800 text-xs mb-1">
              <Info className="w-4 h-4 text-emerald-700" />
              <span>
                {language === 'hi'
                  ? 'ICAR मौसम छिड़काव मानक दिशा-निर्देश:'
                  : 'ICAR Meteorological Spray Guidelines:'}
              </span>
            </div>
            <p>
              • {language === 'hi'
                ? 'हवा की गति 5 से 15 किमी/घंटा और तापमान 32°C से कम होने पर ही छिड़काव करें।'
                : 'Spray when wind speed is between 5-15 km/h and temperature is below 32°C.'}
            </p>
            <p>
              • {language === 'hi'
                ? 'बारिश की संभावना 20% से अधिक होने पर छिड़काव तुरंत टालें।'
                : 'Postpone spraying if rain probability exceeds 20% to avoid chemical runoff.'}
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
