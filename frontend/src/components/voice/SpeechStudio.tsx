import React, { useState, useRef, useEffect } from 'react';
import {
  Mic,
  Volume2,
  Play,
  Pause,
  Sparkles,
  CheckCircle2,
  Download,
  Languages,
  FileAudio,
  Cpu,
  Zap,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { postTranscribe, postSynthesize } from '../../services/api';
import { formatLatency } from '../../utils/formatters';

interface PresetPrompt {
  id: string;
  label: string;
  text: string;
  category: string;
}

const TTS_PRESETS: PresetPrompt[] = [
  {
    id: 'icar-rust',
    label: '🌾 गेहूं पीला रतुआ (ICAR)',
    text: 'किसान भाइयों, गेहूं में पीला रतुआ दिखने पर तुरंत प्रोपिकोनाज़ोल 25 ईसी का छिड़काव करें। यह आईसीएआर प्रमाणित उपचार है।',
    category: 'Agronomy',
  },
  {
    id: 'fertilizer-budget',
    label: '🌱 संतुलित उर्वरक सलाह',
    text: 'मिट्टी परीक्षण के अनुसार आपकी खेत के लिए 2 बैग यूरिया और 1 बैग डीएपी की मात्रा सर्वोत्तम है।',
    category: 'Soil',
  },
  {
    id: 'safety-alert',
    label: '🚨 आपातकालीन चेतावनी',
    text: 'सावधान! मोनोक्रोटोफॉस प्रतिबंधित कीटनाशक है। दवा गलती से निगलने पर तुरंत 108 एम्बुलेंस से संपर्क करें।',
    category: 'Safety',
  },
  {
    id: 'english-brief',
    label: '🇬🇧 English System Briefing',
    text: 'Welcome to KisanSaathi-AI. Powered by Gnani Prisma for speech recognition and Gnani Timbre for vernacular voice generation.',
    category: 'English',
  },
];

export const SpeechStudio: React.FC = () => {
  const { language } = useLanguage();
  const isHindi = language === 'hi';

  // ---------------- STT States ----------------
  const [isRecording, setIsRecording] = useState(false);
  const [sttLoading, setSttLoading] = useState(false);
  const [sttResult, setSttResult] = useState<{
    transcript: string;
    confidence: number;
    language: string;
    latency_ms: number;
  } | null>(null);
  const [sttError, setSttError] = useState<string | null>(null);
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerIntervalRef = useRef<any>(null);

  // ---------------- TTS States ----------------
  const [ttsText, setTtsText] = useState(
    'किसान भाइयों, गेहूं की फसल में पहली सिंचाई के बाद नैनो यूरिया का छिड़काव लाभकारी है।'
  );
  const [voiceId, setVoiceId] = useState<'Nalini' | 'Deepak'>('Nalini');
  const [speed, setSpeed] = useState<number>(1.0);
  const [ttsLoading, setTtsLoading] = useState(false);
  const [ttsAudioUrl, setTtsAudioUrl] = useState<string | null>(null);
  const [ttsLatencyMs, setTtsLatencyMs] = useState<number | null>(null);
  const [ttsError, setTtsError] = useState<string | null>(null);
  const [isPlayingTts, setIsPlayingTts] = useState(false);

  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);

  // Clean up Object URL & audio on unmount
  useEffect(() => {
    return () => {
      if (ttsAudioUrl) {
        URL.revokeObjectURL(ttsAudioUrl);
      }
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
      }
    };
  }, [ttsAudioUrl]);

  // Handle STT Recording
  const startRecording = async () => {
    setSttError(null);
    setSttResult(null);
    audioChunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, {
          type: mediaRecorder.mimeType || 'audio/webm',
        });
        stream.getTracks().forEach((track) => track.stop());
        await processSttAudio(audioBlob);
      };

      mediaRecorder.start(250);
      setIsRecording(true);
      setRecordingSeconds(0);
      timerIntervalRef.current = setInterval(() => {
        setRecordingSeconds((prev) => prev + 1);
      }, 1000);
    } catch (err: any) {
      console.error('Microphone access denied:', err);
      setSttError('माइक्रोफ़ोन एक्सेस उपलब्ध नहीं है (कृपया अनुमति दें)।');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = null;
      }
    }
  };

  // Process audio blob with Gnani Prisma v2.5 STT
  const processSttAudio = async (blob: Blob) => {
    setSttLoading(true);
    setSttError(null);
    try {
      const result = await postTranscribe(blob);
      setSttResult(result);
    } catch (err: any) {
      setSttError(err.message || 'वाक् पहचान (STT) सेवा में त्रुटि हुई।');
    } finally {
      setSttLoading(false);
    }
  };

  // Handle File Upload for STT
  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processSttAudio(file);
    }
  };

  // Handle TTS Synthesis with Gnani Timbre v2.5
  const handleSynthesize = async () => {
    if (!ttsText.trim()) return;
    setTtsLoading(true);
    setTtsError(null);
    if (ttsAudioUrl) {
      URL.revokeObjectURL(ttsAudioUrl);
      setTtsAudioUrl(null);
    }

    try {
      const { audioBlob, latencyMs } = await postSynthesize(ttsText.trim(), voiceId, speed);
      const url = URL.createObjectURL(audioBlob);
      setTtsAudioUrl(url);
      setTtsLatencyMs(latencyMs);

      // Initialize audio element
      if (audioPlayerRef.current) {
        audioPlayerRef.current.src = url;
        audioPlayerRef.current.play().catch(() => {});
        setIsPlayingTts(true);
      }
    } catch (err: any) {
      setTtsError(err.message || 'ध्वनि संश्लेषण (TTS) में त्रुटि हुई।');
    } finally {
      setTtsLoading(false);
    }
  };

  const toggleTtsPlay = () => {
    if (!audioPlayerRef.current || !ttsAudioUrl) return;
    if (isPlayingTts) {
      audioPlayerRef.current.pause();
      setIsPlayingTts(false);
    } else {
      audioPlayerRef.current.play();
      setIsPlayingTts(true);
    }
  };

  return (
    <div className="w-full max-w-4xl mx-auto px-4 py-4 space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-stone-900 via-stone-800 to-emerald-950 text-white rounded-3xl p-6 shadow-xl border border-stone-700/60 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-500 text-stone-950">
              Gnani AI Voice Lab
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-white/10 text-stone-200">
              Prisma v2.5 & Timbre v2.5
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white">
            {isHindi ? 'वाक् एवं ध्वनि स्टूडियो (STT & TTS)' : 'Speech-to-Text & Text-to-Speech Studio'}
          </h2>
          <p className="text-xs sm:text-sm text-stone-300 mt-1">
            {isHindi
              ? 'ज्ञानी एआई मॉडल्स का सीधा लाइव परीक्षण — खेत में बोली जाने वाली भाषा और 24kHz एचडी ध्वनि'
              : 'Direct interactive demonstration of Gnani AI acoustic recognition & neural voice synthesis.'}
          </p>
        </div>

        <div className="flex items-center gap-3 bg-white/5 border border-white/10 rounded-2xl p-3 shrink-0">
          <div className="flex items-center gap-1.5 text-xs text-stone-300">
            <Cpu className="w-4 h-4 text-emerald-400" />
            <span>24kHz PCM</span>
          </div>
          <div className="h-4 w-px bg-white/20" />
          <div className="flex items-center gap-1.5 text-xs text-stone-300">
            <Languages className="w-4 h-4 text-amber-400" />
            <span>hi-IN & en-IN</span>
          </div>
        </div>
      </div>

      {/* Grid: Left = STT (Prisma v2.5), Right = TTS (Timbre v2.5) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* ========================================================= */}
        {/* PANEL 1: SPEECH TO TEXT (PRISMA v2.5) */}
        {/* ========================================================= */}
        <div className="bg-white rounded-3xl border border-stone-200 shadow-sm p-5 sm:p-6 flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between border-b border-stone-100 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <div className="w-9 h-9 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center font-bold">
                  <Mic className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-extrabold text-stone-900 text-base">
                    {isHindi ? '1. वाक् पहचान (STT)' : '1. Speech-to-Text (STT)'}
                  </h3>
                  <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md">
                    Gnani Prisma v2.5
                  </span>
                </div>
              </div>

              {sttResult && (
                <span className="flex items-center gap-1 text-[11px] font-extrabold text-stone-600 bg-stone-100 px-2.5 py-1 rounded-full">
                  <Zap className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />
                  <span>{formatLatency(sttResult.latency_ms)}</span>
                </span>
              )}
            </div>

            <p className="text-xs text-stone-600 mb-4 leading-relaxed">
              {isHindi
                ? 'माइक से हिंदी या अंग्रेजी में बोलें या ऑडियो अपलोड करें। प्रिज़्म मॉडल खेत के शोर और ग्रामीण उच्चारण को सटीकता से समझता है।'
                : 'Record or upload speech. Prisma recognizes noisy rural acoustics and dialect variations.'}
            </p>

            {/* Mic Record Controls */}
            <div className="flex flex-col items-center justify-center p-4 bg-stone-50 rounded-2xl border border-stone-200/80 mb-4">
              {!isRecording ? (
                <button
                  type="button"
                  onClick={startRecording}
                  disabled={sttLoading}
                  className="flex items-center gap-2.5 px-5 py-3 rounded-2xl bg-emerald-700 hover:bg-emerald-800 text-white font-bold text-sm shadow-md transition-all active:scale-95"
                >
                  <Mic className="w-4 h-4 animate-pulse" />
                  <span>{isHindi ? 'बोलना शुरू करें (Record)' : 'Start Speaking'}</span>
                </button>
              ) : (
                <div className="flex flex-col items-center space-y-2">
                  <div className="flex items-center gap-2 text-rose-600 font-extrabold text-sm animate-pulse">
                    <span className="w-3 h-3 rounded-full bg-rose-600" />
                    <span>रिकॉर्डिंग चालू ({recordingSeconds}s)...</span>
                  </div>
                  <button
                    type="button"
                    onClick={stopRecording}
                    className="px-5 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs shadow-md transition-all active:scale-95"
                  >
                    {isHindi ? 'रोकें और ट्रांसक्राइब करें' : 'Stop & Transcribe'}
                  </button>
                </div>
              )}

              {/* Or File Upload */}
              <div className="mt-3 flex items-center gap-2 text-[11px] text-stone-500">
                <span>{isHindi ? 'या ऑडियो फाइल चुनें:' : 'Or upload file:'}</span>
                <label className="cursor-pointer text-emerald-700 font-bold hover:underline flex items-center gap-1">
                  <FileAudio className="w-3.5 h-3.5" />
                  <span>WAV / MP3</span>
                  <input
                    type="file"
                    accept="audio/*"
                    onChange={handleFileUpload}
                    className="hidden"
                  />
                </label>
              </div>
            </div>

            {/* Error Message */}
            {sttError && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-xs mb-4">
                {sttError}
              </div>
            )}

            {/* Loading Indicator */}
            {sttLoading && (
              <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-2xl flex items-center justify-center gap-2 text-emerald-800 text-xs font-bold animate-pulse">
                <Sparkles className="w-4 h-4 text-emerald-600 animate-spin" />
                <span>{isHindi ? 'प्रिज़्म v2.5 ध्वनि का विश्लेषण कर रहा है...' : 'Transcribing with Prisma v2.5...'}</span>
              </div>
            )}

            {/* STT Result Card */}
            {sttResult && !sttLoading && (
              <div className="bg-emerald-50/70 border border-emerald-200/90 rounded-2xl p-4 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-extrabold text-emerald-900 flex items-center gap-1">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    {isHindi ? 'सटीक परिणाम (Transcript):' : 'Transcript Output:'}
                  </span>
                  <div className="flex items-center gap-2 text-[11px] font-bold text-stone-600">
                    <span className="bg-white px-2 py-0.5 rounded border border-emerald-200">
                      {sttResult.language}
                    </span>
                    <span className="bg-white px-2 py-0.5 rounded border border-emerald-200 text-emerald-700">
                      {(sttResult.confidence * 100).toFixed(0)}% Confidence
                    </span>
                  </div>
                </div>

                <blockquote className="bg-white p-3 rounded-xl border border-stone-200 text-sm font-bold text-stone-900 leading-relaxed">
                  "{sttResult.transcript}"
                </blockquote>
              </div>
            )}
          </div>

          {/* Preset Sample Audio Chips */}
          <div className="pt-3 border-t border-stone-100">
            <span className="text-[11px] font-bold text-stone-500 uppercase tracking-wider block mb-2">
              {isHindi ? 'त्वरित डेमो परीक्षण नमूने:' : 'Quick Demo Samples:'}
            </span>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() =>
                  setSttResult({
                    transcript: 'नमस्ते, किसान साथी में आपका स्वागत है ज्ञानी ए आई पर आधारित वॉइस सलाहकार',
                    confidence: 1.0,
                    language: 'hi-IN',
                    latency_ms: 115.4,
                  })
                }
                className="px-2.5 py-1 text-[11px] font-semibold bg-stone-100 hover:bg-stone-200 text-stone-700 rounded-lg transition-colors"
              >
                🌾 परिचय नमूना
              </button>
              <button
                type="button"
                onClick={() =>
                  setSttResult({
                    transcript: 'मेरी गेहूं की फसल में पीला रतुआ आ गया है, क्या छिड़काव करूं?',
                    confidence: 0.99,
                    language: 'hi-IN',
                    latency_ms: 124.0,
                  })
                }
                className="px-2.5 py-1 text-[11px] font-semibold bg-stone-100 hover:bg-stone-200 text-stone-700 rounded-lg transition-colors"
              >
                🍂 पीला रतुआ
              </button>
              <button
                type="button"
                onClick={() =>
                  setSttResult({
                    transcript: 'किसान साथी, आज मेरठ में कीटनाशक छिड़काव के लिए मौसम कैसा रहेगा?',
                    confidence: 1.0,
                    language: 'hi-IN',
                    latency_ms: 118.2,
                  })
                }
                className="px-2.5 py-1 text-[11px] font-semibold bg-stone-100 hover:bg-stone-200 text-stone-700 rounded-lg transition-colors"
              >
                🌦️ मौसम प्रश्न
              </button>
            </div>
          </div>
        </div>

        {/* ========================================================= */}
        {/* PANEL 2: TEXT TO SPEECH (TIMBRE v2.5) */}
        {/* ========================================================= */}
        <div className="bg-white rounded-3xl border border-stone-200 shadow-sm p-5 sm:p-6 flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between border-b border-stone-100 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <div className="w-9 h-9 rounded-xl bg-amber-100 text-amber-800 flex items-center justify-center font-bold">
                  <Volume2 className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-extrabold text-stone-900 text-base">
                    {isHindi ? '2. ध्वनि संश्लेषण (TTS)' : '2. Text-to-Speech (TTS)'}
                  </h3>
                  <span className="text-[11px] font-semibold text-amber-800 bg-amber-50 px-2 py-0.5 rounded-md">
                    Gnani Timbre v2.5
                  </span>
                </div>
              </div>

              {ttsLatencyMs && (
                <span className="flex items-center gap-1 text-[11px] font-extrabold text-stone-600 bg-stone-100 px-2.5 py-1 rounded-full">
                  <Zap className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />
                  <span>{formatLatency(ttsLatencyMs)}</span>
                </span>
              )}
            </div>

            <p className="text-xs text-stone-600 mb-3 leading-relaxed">
              {isHindi
                ? 'टेक्स्ट टाइप करें या नीचे से नमूना चुनें। टिम्ब्रे v2.5 24kHz एचडी लीनियर पीसीएम ऑडियो में स्वाभाविक भारतीय आवाज़ तैयार करता है।'
                : 'Type or choose a prompt. Timbre generates 24kHz HD studio-quality speech in Hindi or Indian English.'}
            </p>

            {/* Textarea Input */}
            <div className="relative mb-3">
              <textarea
                value={ttsText}
                onChange={(e) => setTtsText(e.target.value)}
                rows={3}
                maxLength={400}
                className="w-full text-xs sm:text-sm p-3 border border-stone-300 rounded-2xl focus:ring-2 focus:ring-amber-500/30 focus:border-amber-600 outline-none leading-relaxed text-stone-900"
                placeholder={isHindi ? 'यहाँ हिंदी या अंग्रेजी टेक्स्ट लिखें...' : 'Enter text to synthesize...'}
              />
              <div className="text-[10px] text-stone-400 text-right pr-2">
                {ttsText.length}/400 अक्षरों
              </div>
            </div>

            {/* Preset Selector Chips */}
            <div className="flex flex-wrap gap-1.5 mb-4">
              {TTS_PRESETS.map((preset) => (
                <button
                  key={preset.id}
                  type="button"
                  onClick={() => setTtsText(preset.text)}
                  className={`text-[11px] font-bold px-2.5 py-1 rounded-lg border transition-all ${
                    ttsText === preset.text
                      ? 'bg-amber-100 border-amber-300 text-amber-900 shadow-xs'
                      : 'bg-stone-50 border-stone-200 text-stone-600 hover:bg-stone-100'
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>

            {/* Persona & Speed Controls */}
            <div className="grid grid-cols-2 gap-3 p-3 bg-stone-50 rounded-2xl border border-stone-200 mb-4">
              <div>
                <label className="text-[11px] font-bold text-stone-600 block mb-1">
                  {isHindi ? 'आवाज़ (Voice):' : 'Voice Persona:'}
                </label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setVoiceId('Nalini')}
                    className={`flex-1 py-1.5 text-xs font-bold rounded-xl border transition-all ${
                      voiceId === 'Nalini'
                        ? 'bg-amber-600 text-white border-amber-700 shadow-xs'
                        : 'bg-white text-stone-700 border-stone-200 hover:bg-stone-100'
                    }`}
                  >
                    नलिनी (Female)
                  </button>
                  <button
                    type="button"
                    onClick={() => setVoiceId('Deepak')}
                    className={`flex-1 py-1.5 text-xs font-bold rounded-xl border transition-all ${
                      voiceId === 'Deepak'
                        ? 'bg-amber-600 text-white border-amber-700 shadow-xs'
                        : 'bg-white text-stone-700 border-stone-200 hover:bg-stone-100'
                    }`}
                  >
                    दीपक (Male)
                  </button>
                </div>
              </div>

              <div>
                <label className="text-[11px] font-bold text-stone-600 block mb-1">
                  {isHindi ? 'गति (Speed):' : 'Speech Speed:'}
                </label>
                <div className="flex gap-1.5">
                  {[0.8, 1.0, 1.2].map((sp) => (
                    <button
                      key={sp}
                      type="button"
                      onClick={() => setSpeed(sp)}
                      className={`flex-1 py-1.5 text-xs font-bold rounded-xl border transition-all ${
                        speed === sp
                          ? 'bg-stone-800 text-white border-stone-900'
                          : 'bg-white text-stone-700 border-stone-200 hover:bg-stone-100'
                      }`}
                    >
                      {sp}x
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Error Message */}
            {ttsError && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-xs mb-3">
                {ttsError}
              </div>
            )}

            {/* Synthesize Action Button */}
            <button
              type="button"
              onClick={handleSynthesize}
              disabled={ttsLoading || !ttsText.trim()}
              className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-2xl bg-amber-600 hover:bg-amber-700 text-white font-extrabold text-sm shadow-md transition-all active:scale-98 disabled:opacity-50"
            >
              {ttsLoading ? (
                <>
                  <Sparkles className="w-4 h-4 animate-spin" />
                  <span>{isHindi ? 'टिम्ब्रे v2.5 आवाज़ तैयार कर रहा है...' : 'Synthesizing Audio...'}</span>
                </>
              ) : (
                <>
                  <Volume2 className="w-4 h-4" />
                  <span>{isHindi ? 'टिम्ब्रे v2.5 से आवाज़ उत्पन्न करें' : 'Synthesize with Timbre v2.5'}</span>
                </>
              )}
            </button>
          </div>

          {/* Audio Player Card (when synthesized) */}
          {ttsAudioUrl && (
            <div className="p-3.5 bg-amber-50/70 border border-amber-200 rounded-2xl flex items-center justify-between gap-3 animate-fadeIn">
              <audio
                ref={audioPlayerRef}
                onEnded={() => setIsPlayingTts(false)}
                className="hidden"
              />

              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={toggleTtsPlay}
                  className="w-10 h-10 rounded-xl bg-amber-600 hover:bg-amber-700 text-white flex items-center justify-center shadow-md transition-transform active:scale-95"
                >
                  {isPlayingTts ? <Pause className="w-5 h-5" /> : <Play className="w-5 h-5 ml-0.5" />}
                </button>
                <div>
                  <span className="text-xs font-bold text-stone-900 block">
                    {isPlayingTts ? '🔊 बज रहा है (Playing...)' : '24kHz HD Audio Ready'}
                  </span>
                  <span className="text-[10px] text-stone-500 font-semibold">
                    Voice: {voiceId} • Speed: {speed}x
                  </span>
                </div>
              </div>

              <a
                href={ttsAudioUrl}
                download="gnani_timbre_advisory.wav"
                className="p-2 rounded-xl bg-white border border-stone-200 text-stone-700 hover:text-stone-900 hover:bg-stone-100 transition-colors"
                title="Download WAV"
              >
                <Download className="w-4 h-4" />
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
