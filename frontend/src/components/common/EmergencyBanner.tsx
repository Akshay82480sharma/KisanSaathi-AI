import React from 'react';
import { AlertOctagon, PhoneCall, ShieldAlert, HeartPulse, X } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

interface EmergencyBannerProps {
  alertMessage?: string;
  onDismiss?: () => void;
}

export const EmergencyBanner: React.FC<EmergencyBannerProps> = ({ alertMessage, onDismiss }) => {
  const { language, t } = useLanguage();

  return (
    <div className="w-full bg-gradient-to-r from-red-600 via-rose-700 to-red-800 text-white shadow-xl border-b-4 border-red-900 animate-fadeIn select-none">
      <div className="max-w-5xl mx-auto px-4 py-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-2xl bg-white/20 flex items-center justify-center shrink-0 mt-0.5 animate-pulse">
              <AlertOctagon className="w-6 h-6 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="px-2.5 py-0.5 rounded-full bg-white text-red-700 text-xs font-black uppercase tracking-wider">
                  CRITICAL_MEDICAL_EMERGENCY
                </span>
                <span className="text-xs font-semibold text-rose-100">
                  {language === 'hi' ? 'कीटनाशक आपातकाल' : 'Acute Poisoning Alert'}
                </span>
              </div>
              <h3 className="text-base sm:text-lg font-bold text-white mt-1">
                {t.emergency.title}
              </h3>
              <p className="text-xs sm:text-sm text-rose-100 mt-1 max-w-2xl leading-relaxed">
                {alertMessage || t.emergency.warningText}
              </p>
            </div>
          </div>

          {onDismiss && (
            <button
              onClick={onDismiss}
              className="text-white/80 hover:text-white p-1 rounded-lg hover:bg-white/10 transition-colors"
              aria-label="Dismiss Emergency Alert"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* First Aid Steps Cards */}
        <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-2 text-xs bg-black/20 p-3 rounded-2xl border border-white/10">
          <div className="flex items-start gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-300 shrink-0 mt-0.5" />
            <span>{t.emergency.firstAidStep1}</span>
          </div>
          <div className="flex items-start gap-2">
            <HeartPulse className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" />
            <span>{t.emergency.firstAidStep2}</span>
          </div>
          <div className="flex items-start gap-2">
            <AlertOctagon className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" />
            <span>{t.emergency.firstAidStep3}</span>
          </div>
        </div>

        {/* Immediate One-Tap Dialing Buttons */}
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <a
            href="tel:108"
            className="flex-1 min-w-[200px] flex items-center justify-center gap-2 py-3 px-5 bg-white text-red-700 hover:bg-rose-50 font-black rounded-2xl shadow-lg active:scale-98 transition-all touch-target-accessible text-sm sm:text-base"
          >
            <PhoneCall className="w-5 h-5 text-red-600 animate-bounce" />
            <span>{t.emergency.call108}</span>
          </a>

          <a
            href="tel:18001801551"
            className="flex-1 min-w-[200px] flex items-center justify-center gap-2 py-3 px-5 bg-red-950/60 hover:bg-red-950/80 border border-white/20 text-white font-bold rounded-2xl shadow-md active:scale-98 transition-all touch-target-accessible text-sm sm:text-base"
          >
            <PhoneCall className="w-5 h-5 text-amber-400" />
            <span>{t.emergency.callKcc}</span>
          </a>
        </div>
      </div>
    </div>
  );
};
