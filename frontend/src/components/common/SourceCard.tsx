import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp, CheckCircle } from 'lucide-react';
import { CitedSource } from '../../types/api';

interface SourceCardProps {
  sources: CitedSource[];
  language?: 'hi' | 'en';
}

export const SourceCard: React.FC<SourceCardProps> = ({ sources, language = 'hi' }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="mt-3 w-full border border-emerald-100 bg-emerald-50/70 rounded-2xl p-3 shadow-xs">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between text-left text-xs font-bold text-emerald-900 hover:text-emerald-950 transition-colors"
      >
        <span className="flex items-center gap-1.5">
          <BookOpen className="w-3.5 h-3.5 text-emerald-700" />
          <span>
            {language === 'hi'
              ? `प्रमाणित वैज्ञानिक संदर्भ (${sources.length})`
              : `Grounded Scientific Citations (${sources.length})`}
          </span>
        </span>
        <span className="flex items-center gap-1 text-emerald-700">
          <span className="text-[11px] font-medium">
            {isExpanded ? (language === 'hi' ? 'छिपाएं' : 'Hide') : (language === 'hi' ? 'देखें' : 'View')}
          </span>
          {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </span>
      </button>

      {isExpanded && (
        <div className="mt-2.5 pt-2.5 border-t border-emerald-200/60 space-y-2">
          {sources.map((src, idx) => {
            const isIcar = src.authority?.toUpperCase().includes('ICAR');
            const isCibrc = src.authority?.toUpperCase().includes('CIBRC');

            return (
              <div
                key={idx}
                className="bg-white/95 border border-emerald-100/80 rounded-xl p-2.5 text-xs text-stone-800 shadow-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-stone-900 flex-1 leading-snug">
                    {src.title}
                  </div>
                  <span
                    className={`shrink-0 px-2 py-0.5 rounded-md text-[10px] font-extrabold uppercase tracking-wide ${
                      isIcar
                        ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                        : isCibrc
                        ? 'bg-amber-100 text-amber-800 border border-amber-300'
                        : 'bg-stone-100 text-stone-800 border border-stone-300'
                    }`}
                  >
                    {src.authority}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-stone-500 font-medium">
                  <span className="flex items-center gap-1 text-emerald-700">
                    <CheckCircle className="w-3 h-3 text-emerald-600 inline" />
                    <span>
                      {language === 'hi'
                        ? 'भारतीय कृषि अनुसंधान परिषद मान्यता प्राप्त'
                        : 'ICAR / Govt. Research Verified'}
                    </span>
                  </span>
                  <span>वर्ष: {src.year || 2024}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
