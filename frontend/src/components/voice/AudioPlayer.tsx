import React from 'react';
import { Play, Pause, RotateCcw, Volume2, VolumeX, Sparkles } from 'lucide-react';
import { UseAudioPlayerReturn } from '../../hooks/useAudioPlayer';

interface AudioPlayerProps {
  player: UseAudioPlayerReturn;
  language?: 'hi' | 'en';
}

function formatAudioTime(seconds: number): string {
  if (isNaN(seconds) || seconds < 0) return '00:00';
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins < 10 ? '0' : ''}${mins}:${secs < 10 ? '0' : ''}${secs}`;
}

export const AudioPlayer: React.FC<AudioPlayerProps> = ({ player, language = 'hi' }) => {
  const {
    isPlaying,
    currentTime,
    duration,
    playbackRate,
    volume,
    isMuted,
    autoplayBlocked,
    play,
    pause,
    replay,
    seek,
    setSpeed,
    setVolumeLevel,
    toggleMute,
    audioUrl,
  } = player;

  if (!audioUrl) return null;

  const speeds = [0.75, 1.0, 1.25, 1.5];

  return (
    <div className="w-full max-w-xl bg-white border border-stone-200 rounded-3xl p-5 shadow-lg shadow-emerald-950/5 animate-fadeIn">
      {/* Autoplay blocked prominent tap-to-play banner */}
      {autoplayBlocked && (
        <button
          onClick={play}
          className="w-full mb-4 py-3 px-4 bg-gradient-to-r from-amber-500 to-kisan-amber-700 text-white font-bold rounded-2xl shadow-md flex items-center justify-center gap-2 hover:brightness-105 active:scale-98 transition-all animate-bounce"
        >
          <Volume2 className="w-5 h-5" />
          <span>
            {language === 'hi'
              ? '🔊 किसान साथी का उत्तर सुनने के लिए यहाँ दबाएं'
              : '🔊 Tap here to listen to KisanSaathi answer'}
          </span>
        </button>
      )}

      {/* Header with Title and Live Playing Badge */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-800">
            <Volume2 className="w-4 h-4" />
          </div>
          <div>
            <h4 className="font-bold text-stone-800 text-sm">
              {language === 'hi' ? 'किसान साथी ऑडियो उत्तर' : 'KisanSaathi Audio Response'}
            </h4>
            <span className="text-xs text-stone-500 flex items-center gap-1">
              <Sparkles className="w-3 h-3 text-amber-500" />
              {language === 'hi' ? 'प्रमाणित हिन्दी आवाज़ (24kHz)' : 'Verified Hindi Voice (24kHz)'}
            </span>
          </div>
        </div>

        {/* Speed Selector Pills */}
        <div className="flex items-center gap-1 bg-stone-100 p-1 rounded-xl">
          {speeds.map((rate) => (
            <button
              key={rate}
              onClick={() => setSpeed(rate)}
              className={`text-xs px-2 py-1 rounded-lg font-medium transition-all ${
                playbackRate === rate
                  ? 'bg-emerald-600 text-white font-bold shadow-xs'
                  : 'text-stone-600 hover:text-stone-900'
              }`}
            >
              {rate}x
            </button>
          ))}
        </div>
      </div>

      {/* Scrubber Slider */}
      <div className="mb-3">
        <input
          type="range"
          min={0}
          max={duration || 100}
          step={0.1}
          value={currentTime}
          onChange={(e) => seek(parseFloat(e.target.value))}
          className="w-full h-2 bg-stone-200 rounded-lg appearance-none cursor-pointer accent-emerald-600 focus:outline-none"
        />
        <div className="flex justify-between items-center text-xs font-semibold text-stone-500 mt-1">
          <span>{formatAudioTime(currentTime)}</span>
          <span>{formatAudioTime(duration)}</span>
        </div>
      </div>

      {/* Control Buttons Bar */}
      <div className="flex items-center justify-between pt-1">
        {/* Left: Replay */}
        <button
          onClick={replay}
          title={language === 'hi' ? 'पुनः सुनें (Replay)' : 'Replay'}
          className="w-10 h-10 rounded-full flex items-center justify-center text-stone-600 hover:bg-stone-100 active:scale-95 transition-all"
        >
          <RotateCcw className="w-5 h-5" />
        </button>

        {/* Center: Big Play / Pause Toggle */}
        <button
          onClick={isPlaying ? pause : play}
          aria-label={isPlaying ? 'Pause' : 'Play'}
          className="w-14 h-14 rounded-full bg-emerald-600 text-white flex items-center justify-center shadow-lg shadow-emerald-700/30 hover:bg-emerald-700 active:scale-95 transition-all"
        >
          {isPlaying ? <Pause className="w-7 h-7 fill-current" /> : <Play className="w-7 h-7 fill-current ml-0.5" />}
        </button>

        {/* Right: Mute & Volume */}
        <div className="flex items-center gap-2">
          <button
            onClick={toggleMute}
            className="w-10 h-10 rounded-full flex items-center justify-center text-stone-600 hover:bg-stone-100 active:scale-95 transition-all"
          >
            {isMuted || volume === 0 ? <VolumeX className="w-5 h-5 text-red-500" /> : <Volume2 className="w-5 h-5" />}
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={isMuted ? 0 : volume}
            onChange={(e) => setVolumeLevel(parseFloat(e.target.value))}
            className="w-16 h-1.5 bg-stone-200 rounded-lg appearance-none cursor-pointer accent-emerald-600 hidden sm:block"
          />
        </div>
      </div>
    </div>
  );
};
