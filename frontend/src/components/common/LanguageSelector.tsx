import React from 'react';
import { Languages } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export const LanguageSelector: React.FC = () => {
  const { language, toggleLanguage } = useLanguage();

  return (
    <button
      onClick={toggleLanguage}
      className="flex items-center gap-2 px-3 py-2 rounded-2xl bg-white/90 hover:bg-white text-stone-800 border border-stone-200 shadow-sm active:scale-95 transition-all focus:outline-none focus:ring-2 focus:ring-emerald-500 touch-target-accessible font-semibold text-sm"
      aria-label={language === 'hi' ? 'Switch to English' : 'हिन्दी में बदलें'}
      title={language === 'hi' ? 'Switch to English' : 'हिन्दी में बदलें'}
    >
      <Languages className="w-4 h-4 text-emerald-700" />
      <span className="flex items-center gap-1 font-bold">
        <span className={language === 'hi' ? 'text-emerald-700 font-extrabold' : 'text-stone-400'}>
          हि
        </span>
        <span className="text-stone-300">/</span>
        <span className={language === 'en' ? 'text-emerald-700 font-extrabold' : 'text-stone-400'}>
          EN
        </span>
      </span>
    </button>
  );
};
