import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Mic, Square, Volume2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useAudioRecorder } from '../../hooks/useAudioRecorder';
import { useSpeaker } from '../../hooks/useSpeaker';
import { postSynthesize, postTranscribe } from '../../services/api';

/** For developers: tries speech-to-text and text-to-speech on their own. Reached at #/voice-test. */
export const VoiceTest: React.FC = () => {
  const { tr } = useLanguage();
  const recorder = useAudioRecorder();
  const speaker = useSpeaker();
  const [busy, setBusy] = useState<'hear' | 'speak' | null>(null);
  const [heard, setHeard] = useState<string | null>(null);
  const [text, setText] = useState('गेहूं में पहली सिंचाई बुवाई के 21 से 25 दिन बाद करें।');
  const [voice, setVoice] = useState('Nalini');
  const [speed, setSpeed] = useState(1);
  const [status, setStatus] = useState<string | null>(null);

  const off = tr('यह सेवा इस सर्वर पर चालू नहीं है।', 'This service is not switched on for this server.');

  const transcribe = useCallback(async (audio: Blob) => {
    setBusy('hear');
    setHeard(null);
    try {
      const result = await postTranscribe(audio);
      setHeard(result.simulated ? off : `${result.transcript} (${Math.round(result.latency_ms)} ms)`);
    } catch (err) {
      setHeard(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }, [off]);

  const { audioBlob, resetRecorder } = recorder;
  useEffect(() => {
    if (!audioBlob) return;
    resetRecorder();
    transcribe(audioBlob);
  }, [audioBlob, resetRecorder, transcribe]);

  const speak = async () => {
    if (speaker.speaking) return speaker.stop();
    setBusy('speak');
    setStatus(null);
    try {
      const result = await postSynthesize(text.trim(), voice, speed);
      if (result.simulated) setStatus(off);
      else {
        await speaker.say(text, result.audioBlob);
        setStatus(`${Math.round(result.latencyMs)} ms`);
      }
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl">
      <h1 className="text-3xl">{tr('आवाज़ की जांच', 'Voice test')}</h1>
      <section className="panel mt-6 p-5">
        <h2 className="text-xl">{tr('बोलकर लिखवाएं', 'Speech to text')}</h2>
        <button type="button" className={`btn mt-3 ${recorder.isRecording ? 'bg-danger text-white' : 'btn-main'}`} disabled={busy === 'hear'} onClick={() => (recorder.isRecording ? recorder.stopRecording() : recorder.startRecording())}>
          {busy === 'hear' ? <Loader2 className="h-5 w-5 animate-spin" /> : recorder.isRecording ? <Square className="h-4 w-4" fill="currentColor" /> : <Mic className="h-5 w-5" />}
          {recorder.isRecording ? `${tr('रोकें', 'Stop')} (${recorder.recordingDuration}s)` : tr('बोलें', 'Speak')}
        </button>
        <p aria-live="polite" className="mt-3">{recorder.error ? tr(recorder.error.hindiMessage, recorder.error.englishMessage) : heard}</p>
      </section>
      <section className="panel mt-5 p-5">
        <h2 className="text-xl">{tr('लिखा हुआ सुनें', 'Text to speech')}</h2>
        <label className="field-label mt-3" htmlFor="speech-text">{tr('क्या बोलें', 'What to say')}</label>
        <textarea id="speech-text" className="field min-h-[110px] py-2" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="mt-3 grid grid-cols-2 gap-3">
          <div>
            <label className="field-label" htmlFor="speech-voice">{tr('आवाज़', 'Voice')}</label>
            <select id="speech-voice" className="field" value={voice} onChange={(e) => setVoice(e.target.value)}><option>Nalini</option><option>Deepak</option></select>
          </div>
          <div>
            <label className="field-label" htmlFor="speech-speed">{tr('गति', 'Speed')}</label>
            <select id="speech-speed" className="field" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}><option value={0.8}>0.8</option><option value={1}>1.0</option><option value={1.2}>1.2</option></select>
          </div>
        </div>
        <button type="button" className="btn btn-main mt-4" disabled={busy === 'speak' || !text.trim()} onClick={speak}>
          {busy === 'speak' ? <Loader2 className="h-5 w-5 animate-spin" /> : speaker.speaking ? <Square className="h-4 w-4" fill="currentColor" /> : <Volume2 className="h-5 w-5" />}
          {speaker.speaking ? tr('रोकें', 'Stop') : tr('सुनें', 'Listen')}
        </button>
        <p aria-live="polite" className="mt-3">{status}</p>
      </section>
    </div>
  );
};
