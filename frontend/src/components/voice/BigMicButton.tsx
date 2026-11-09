import React from 'react';
import { Mic, Square, Loader2, Volume2, AlertCircle } from 'lucide-react';
import { VoiceState, VoiceError } from '../../types/audio';

interface BigMicButtonProps {
  state: VoiceState;
  durationSeconds: number;
  maxSeconds?: number;
  volumeLevel?: number; // 0 to 1
  error: VoiceError | null;
  onStart: () => void;
  onStop: () => void;
  onTogglePlay?: () => void;
  onClearError?: () => void;
  language?: 'hi' | 'en';
}

export const BigMicButton: React.FC<BigMicButtonProps> = ({
  state,
  durationSeconds,
  maxSeconds = 25,
  volumeLevel = 0,
  error,
  onStart,
  onStop,
  onTogglePlay,
  onClearError,
  language = 'hi',
}) => {
  // SVG Circular progress computation
  const radius = 68;
  const circumference = 2 * Math.PI * radius;
  const progressRatio = Math.min(1, durationSeconds / maxSeconds);
  const strokeDashoffset = circumference - progressRatio * circumference;

  // Countdown color transitions: green -> amber -> red
  let ringColor = '#10b981'; // emerald
  if (durationSeconds >= 22) {
    ringColor = '#ef4444'; // red
  } else if (durationSeconds >= 18) {
    ringColor = '#f59e0b'; // amber
  }

  const handleClick = () => {
    if (state === 'idle') {
      onStart();
    } else if (state === 'recording') {
      onStop();
    } else if (state === 'playing' && onTogglePlay) {
      onTogglePlay();
    }
  };

  return (
    <div className="flex flex-col items-center justify-center select-none">
      {/* Error Banner if mic error occurred */}
      {error && (
        <div className="mb-6 w-full max-w-md p-4 bg-red-50 border-2 border-red-200 rounded-2xl shadow-sm text-red-900 animate-fadeIn">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
            <div className="flex-1">
              <h4 className="font-bold text-sm">
                {language === 'hi' ? error.hindiMessage : error.englishMessage}
              </h4>
              <p className="text-xs text-red-700 mt-1">
                {language === 'hi' ? error.actionGuidanceHindi : error.actionGuidanceEnglish}
              </p>
            </div>
            {onClearError && (
              <button
                onClick={onClearError}
                className="text-xs font-semibold px-2 py-1 bg-red-100 hover:bg-red-200 text-red-800 rounded-lg transition-colors"
              >
                {language === 'hi' ? 'हटाएं' : 'Dismiss'}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Main Mic Button Target with Outer Ripple Ring */}
      <div className="relative flex items-center justify-center p-4">
        {/* Pulsating background radar ring when recording */}
        {state === 'recording' && (
          <div
            className="absolute rounded-full bg-rose-400 opacity-30 animate-ping pointer-events-none"
            style={{
              width: `${148 + volumeLevel * 30}px`,
              height: `${148 + volumeLevel * 30}px`,
            }}
          />
        )}

        {/* Outer Circular SVG Countdown Timer for Recording */}
        {state === 'recording' && (
          <svg
            className="absolute pointer-events-none -rotate-90"
            width="160"
            height="160"
            viewBox="0 0 160 160"
          >
            {/* Background circle track */}
            <circle
              cx="80"
              cy="80"
              r={radius}
              stroke="#e2e8f0"
              strokeWidth="6"
              fill="transparent"
            />
            {/* Animated progress circle */}
            <circle
              cx="80"
              cy="80"
              r={radius}
              stroke={ringColor}
              strokeWidth="6"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              fill="transparent"
              style={{ transition: 'stroke-dashoffset 0.8s linear, stroke 0.3s' }}
            />
          </svg>
        )}

        {/* 128px Tactile Button */}
        <button
          onClick={handleClick}
          disabled={state === 'processing'}
          aria-label={
            state === 'idle'
              ? 'आवाज़ रिकॉर्ड करें (Record Voice)'
              : state === 'recording'
              ? 'रिकॉर्डिंग रोकें (Stop Recording)'
              : state === 'playing'
              ? 'ऑडियो सुनें (Listen Audio)'
              : 'प्रतीक्षा करें (Processing)'
          }
          className={`
            relative z-10 w-32 h-32 md:w-36 md:h-36 rounded-full flex flex-col items-center justify-center
            shadow-2xl transition-all duration-300 transform active:scale-95 focus:outline-none
            focus:ring-4 focus:ring-offset-2
            ${
              state === 'idle'
                ? 'bg-gradient-to-br from-emerald-500 via-emerald-600 to-kisan-green-800 text-white shadow-emerald-700/40 hover:brightness-105 focus:ring-emerald-500'
                : state === 'recording'
                ? 'bg-gradient-to-br from-rose-500 to-rose-700 text-white shadow-rose-600/40 animate-pulse focus:ring-rose-500'
                : state === 'processing'
                ? 'bg-gradient-to-br from-amber-400 via-amber-500 to-kisan-amber-700 text-white shadow-amber-600/40 cursor-wait focus:ring-amber-400'
                : 'bg-gradient-to-br from-indigo-500 via-indigo-600 to-indigo-800 text-white shadow-indigo-600/40 focus:ring-indigo-500'
            }
          `}
        >
          {state === 'idle' && (
            <>
              <Mic className="w-12 h-12 stroke-[2.2] mb-1" />
              <span className="text-xs font-semibold tracking-wide">बोलें</span>
            </>
          )}

          {state === 'recording' && (
            <>
              <Square className="w-10 h-10 fill-current mb-1" />
              <span className="text-xs font-bold tracking-wide">रोकें</span>
            </>
          )}

          {state === 'processing' && (
            <>
              <Loader2 className="w-12 h-12 animate-spin mb-1" />
              <span className="text-xs font-bold tracking-wide">सोच रहे हैं...</span>
            </>
          )}

          {state === 'playing' && (
            <>
              <Volume2 className="w-12 h-12 animate-bounce mb-1" />
              <span className="text-xs font-bold tracking-wide">चल रहा है</span>
            </>
          )}
        </button>
      </div>

      {/* State Label & Guidance */}
      <div className="mt-3 text-center">
        {state === 'idle' && (
          <div>
            <p className="text-lg font-bold text-stone-800">बोलने के लिए दबाएं</p>
            <p className="text-xs font-medium text-stone-500">Tap to speak your question</p>
          </div>
        )}

        {state === 'recording' && (
          <div>
            <p className="text-lg font-bold text-rose-700 flex items-center justify-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-600 animate-ping inline-block" />
              सुन रहे हैं... (रोकने के लिए दबाएं)
            </p>
            <p className="text-xs font-bold text-stone-600 mt-0.5">
              समय: 00:{durationSeconds < 10 ? `0${durationSeconds}` : durationSeconds} / 00:{maxSeconds}
            </p>
          </div>
        )}

        {state === 'processing' && (
          <div>
            <p className="text-lg font-bold text-amber-700">उत्तर तैयार कर रहे हैं...</p>
            <p className="text-xs font-medium text-stone-500">AI कृषि विशेषज्ञ से परामर्श जारी है</p>
          </div>
        )}

        {state === 'playing' && (
          <div>
            <p className="text-lg font-bold text-indigo-700">उत्तर सुन रहे हैं...</p>
            <p className="text-xs font-medium text-stone-500">Playing KisanSaathi Audio</p>
          </div>
        )}
      </div>
    </div>
  );
};
