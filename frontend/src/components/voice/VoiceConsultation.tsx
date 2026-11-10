import React, { useState, useCallback } from 'react';
import { Sparkles, Zap, MessageSquare, Bot, AlertTriangle, Radio, Sliders } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { useAudioRecorder } from '../../hooks/useAudioRecorder';
import { useAudioPlayer } from '../../hooks/useAudioPlayer';
import { BigMicButton } from './BigMicButton';
import { AudioVisualizer } from './AudioVisualizer';
import { AudioPlayer } from './AudioPlayer';
import { SpeechStudio } from './SpeechStudio';
import { SourceCard } from '../common/SourceCard';
import { postVoiceChat } from '../../services/api';
import { VoiceState } from '../../types/audio';
import { CitedSource } from '../../types/api';
import { formatLatency } from '../../utils/formatters';

interface VoiceConsultationProps {
  onEmergencyDetected?: (alert: string) => void;
}

export const VoiceConsultation: React.FC<VoiceConsultationProps> = ({ onEmergencyDetected }) => {
  const { language, t } = useLanguage();
  const isHindi = language === 'hi';
  const { farmerId, location } = useFarmer();

  const [activeVoiceMode, setActiveVoiceMode] = useState<'assistant' | 'studio'>('assistant');
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const [lastTranscript, setLastTranscript] = useState<string>('');
  const [lastReply, setLastReply] = useState<string>('');
  const [lastSources, setLastSources] = useState<CitedSource[]>([]);
  const [lastLatencyMs, setLastLatencyMs] = useState<number>(0);
  const [apiErrorMessage, setApiErrorMessage] = useState<string | null>(null);

  const recorder = useAudioRecorder();
  const player = useAudioPlayer();

  // Handle start recording
  const handleStartRecording = useCallback(async () => {
    setApiErrorMessage(null);
    player.clearAudio();
    await recorder.startRecording();
    setVoiceState('recording');
  }, [player, recorder]);

  // Handle stop recording & send voice to backend
  const handleStopRecording = useCallback(async () => {
    setVoiceState('processing');
    const recordedBlob = await recorder.stopRecording();

    if (!recordedBlob || recordedBlob.size === 0) {
      setVoiceState('idle');
      return;
    }

    try {
      const response = await postVoiceChat(
        recordedBlob,
        farmerId,
        location.latitude,
        location.longitude
      );

      setLastTranscript(response.transcript);
      setLastReply(response.responseText);
      setLastSources(response.citedSources);
      setLastLatencyMs(response.totalLatencyMs);

      // Check for emergency keywords in the response
      const text = response.responseText.toLowerCase();
      if (
        text.includes('108') ||
        text.includes('आपातकाल') ||
        text.includes('emergency') ||
        text.includes('poisoning') ||
        text.includes('विषाक्तता')
      ) {
        if (onEmergencyDetected) {
          onEmergencyDetected(response.responseText);
        }
      }

      // Load binary WAV blob into player and trigger autoplay
      player.loadAudioBlob(response.audioBlob, true);
      setVoiceState('playing');
    } catch (err: any) {
      console.error('Voice chat request failed:', err);
      setApiErrorMessage(err.message || 'आवाज़ सेवा से जुड़ने में त्रुटि हुई।');
      setVoiceState('idle');
    }
  }, [farmerId, location.latitude, location.longitude, onEmergencyDetected, player, recorder]);

  // Sync player state back to idle when audio finishes
  React.useEffect(() => {
    if (voiceState === 'playing' && !player.isPlaying && player.currentTime === 0) {
      setVoiceState('idle');
    }
  }, [player.isPlaying, player.currentTime, voiceState]);

  return (
    <div className="flex flex-col items-center w-full max-w-4xl mx-auto px-4 py-4 space-y-6">
      {/* Sub-mode Switcher: Farmer Voice Assistant vs STT & TTS Studio */}
      <div className="flex items-center justify-center p-1 bg-stone-200/70 rounded-2xl w-full max-w-md mx-auto shadow-inner">
        <button
          type="button"
          onClick={() => setActiveVoiceMode('assistant')}
          className={`flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl text-xs sm:text-sm font-black transition-all ${
            activeVoiceMode === 'assistant'
              ? 'bg-white text-emerald-950 shadow-sm'
              : 'text-stone-600 hover:text-stone-900'
          }`}
        >
          <Radio className="w-4 h-4 text-emerald-600" />
          <span>{isHindi ? 'किसान वॉयस सहायक' : 'Voice Assistant'}</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveVoiceMode('studio')}
          className={`flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl text-xs sm:text-sm font-black transition-all ${
            activeVoiceMode === 'studio'
              ? 'bg-white text-emerald-950 shadow-sm'
              : 'text-stone-600 hover:text-stone-900'
          }`}
        >
          <Sliders className="w-4 h-4 text-amber-600" />
          <span>{isHindi ? 'वाक् एवं ध्वनि लैब (STT/TTS)' : 'STT & TTS Lab'}</span>
        </button>
      </div>

      {activeVoiceMode === 'studio' ? (
        <SpeechStudio />
      ) : (
        <div className="flex flex-col items-center w-full max-w-2xl mx-auto space-y-6">
          {/* Top Welcome Title */}
          <div className="text-center">
            <h2 className="text-xl sm:text-2xl font-black text-stone-900 tracking-tight flex items-center justify-center gap-2">
              <span>{t.voice.tapToSpeak}</span>
              <Sparkles className="w-5 h-5 text-amber-500 inline" />
            </h2>
            <p className="text-xs sm:text-sm text-stone-600 mt-1 max-w-md mx-auto">
              {t.voice.noAudioYet}
            </p>
          </div>

          {/* Real-time Waveform Visualizer */}
          <div className="w-full">
            <AudioVisualizer
              analyserNode={recorder.analyserNode}
              isRecording={recorder.isRecording}
              barCount={28}
              height={68}
            />
          </div>

          {/* 128px Tactile BigMicButton */}
          <BigMicButton
            state={voiceState}
            durationSeconds={recorder.recordingDuration}
            maxSeconds={25}
            volumeLevel={recorder.volumeLevel}
            error={recorder.error}
            onStart={handleStartRecording}
            onStop={handleStopRecording}
            onTogglePlay={() => {
              if (player.isPlaying) {
                player.pause();
              } else {
                player.play();
              }
            }}
            onClearError={() => recorder.resetRecorder()}
            language={language}
          />

          {/* API Error Alert if request failed */}
          {apiErrorMessage && (
            <div className="w-full p-4 bg-amber-50 border border-amber-300 rounded-2xl flex items-center gap-3 text-amber-900 text-xs sm:text-sm">
              <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
              <span>{apiErrorMessage}</span>
            </div>
          )}

          {/* Audio Playback Controls Card */}
          {player.audioUrl && (
            <div className="w-full flex justify-center">
              <AudioPlayer player={player} language={language} />
            </div>
          )}

          {/* Extracted Voice Turn Result Display */}
          {lastReply && (
            <div className="w-full bg-white border border-stone-200/90 rounded-3xl p-5 sm:p-6 shadow-md space-y-4 animate-fadeIn">
              {/* Latency and Status Header */}
              <div className="flex items-center justify-between border-b border-stone-100 pb-3">
                <span className="flex items-center gap-1.5 text-xs font-bold text-emerald-800 bg-emerald-50 px-3 py-1 rounded-full border border-emerald-200">
                  <Bot className="w-4 h-4 text-emerald-700" />
                  <span>{t.voice.advisorReply}</span>
                </span>

                {lastLatencyMs > 0 && (
                  <span className="flex items-center gap-1 text-[11px] font-extrabold text-stone-600 bg-stone-100 px-2.5 py-1 rounded-full">
                    <Zap className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />
                    <span>{formatLatency(lastLatencyMs)}</span>
                  </span>
                )}
              </div>

              {/* User Hindi Query Transcript */}
              {lastTranscript && (
                <div className="bg-stone-50 border border-stone-200/80 rounded-2xl p-3.5 text-xs sm:text-sm text-stone-800">
                  <div className="flex items-center gap-1.5 font-bold text-stone-600 mb-1 text-xs">
                    <MessageSquare className="w-3.5 h-3.5 text-emerald-600" />
                    <span>{t.voice.yourQuestion}</span>
                  </div>
                  <p className="font-medium text-stone-900 leading-relaxed pl-1">
                    "{lastTranscript}"
                  </p>
                </div>
              )}

              {/* Grounded Agricultural Response */}
              <div className="text-stone-900 text-sm sm:text-base leading-relaxed font-normal whitespace-pre-line pl-1">
                {lastReply}
              </div>

              {/* Expandable Grounded Source Cards */}
              {lastSources.length > 0 && (
                <SourceCard sources={lastSources} language={language} />
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );

};
