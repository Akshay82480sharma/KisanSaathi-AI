import React from 'react';
import { Sprout, History, CloudSun, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { LanguageSelector } from './LanguageSelector';
import { WeatherResponse } from '../../types/api';

interface HeaderProps {
  weather?: WeatherResponse | null;
  onOpenHistory: () => void;
  onOpenWeather: () => void;
}

export const Header: React.FC<HeaderProps> = ({ weather, onOpenHistory, onOpenWeather }) => {
  const { language, t } = useLanguage();

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-stone-200/80 shadow-xs">
      <div className="max-w-5xl mx-auto px-4 h-16 sm:h-18 flex items-center justify-between gap-2">
        {/* Brand Logo & Name */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 sm:w-11 sm:h-11 rounded-2xl bg-gradient-to-tr from-emerald-600 to-kisan-green-800 flex items-center justify-center text-white shadow-md shadow-emerald-700/20">
            <Sprout className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <h1 className="font-extrabold text-stone-900 text-base sm:text-lg tracking-tight">
                {language === 'hi' ? 'किसान साथी' : 'KisanSaathi-AI'}
              </h1>
              <span className="hidden xs:inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-bold">
                <ShieldCheck className="w-3 h-3 text-emerald-600" />
                ICAR
              </span>
            </div>
            <p className="text-[11px] font-medium text-stone-500 hidden sm:block">
              {t.appSubtitle}
            </p>
          </div>
        </div>

        {/* Right Action Items: Mini Weather Badge, History Trigger, Language Selector */}
        <div className="flex items-center gap-2">
          {/* Mini Weather Badge */}
          {weather && (
            <button
              onClick={onOpenWeather}
              title={language === 'hi' ? 'मौसम विवरण देखें' : 'View Weather Details'}
              className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-2xl bg-amber-50 hover:bg-amber-100/80 border border-amber-200 text-stone-800 text-xs font-semibold shadow-xs transition-colors"
            >
              <CloudSun className="w-4 h-4 text-amber-600" />
              <span>{Math.round(weather.temp_c)}°C</span>
              <span
                className={`w-2 h-2 rounded-full ${
                  weather.spray_feasible ? 'bg-emerald-500' : 'bg-rose-500'
                }`}
              />
              <span className="text-[11px] text-stone-600">
                {weather.spray_feasible
                  ? language === 'hi'
                    ? 'छिड़काव अनुकूल'
                    : 'Spray Feasible'
                  : language === 'hi'
                  ? 'छिड़काव न करें'
                  : 'No Spray'}
              </span>
            </button>
          )}

          {/* Consultation History Drawer Button */}
          <button
            onClick={onOpenHistory}
            className="flex items-center gap-1 px-3 py-2 rounded-2xl bg-stone-100 hover:bg-stone-200 text-stone-800 text-xs font-bold transition-all active:scale-95 touch-target-accessible"
            aria-label={t.history.title}
            title={t.history.title}
          >
            <History className="w-4 h-4 text-stone-700" />
            <span className="hidden md:inline">{t.history.title}</span>
          </button>

          {/* Bilingual Language Selector */}
          <LanguageSelector />
        </div>
      </div>
    </header>
  );
};
