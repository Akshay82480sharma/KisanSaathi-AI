import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2, Mic, SendHorizontal, Square, ThumbsDown, ThumbsUp, Volume2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { useAudioRecorder } from '../../hooks/useAudioRecorder';
import { useSpeaker } from '../../hooks/useSpeaker';
import { ApiError, postFeedback, postTextChat, postVoiceChat } from '../../services/api';
import { CitedSource } from '../../types/api';
import { Emergency } from './Emergency';

interface Answer {
  text: string;
  sources: CitedSource[];
  alert?: string | null;
  weather?: string | null;
  recording?: Blob | null;
  conversationId?: string;
}

interface Turn {
  id: number;
  question: string;
  answer?: Answer;
  failed?: string;
  rated?: 'up' | 'down';
}

const EMERGENCY = 'CRITICAL_MEDICAL_EMERGENCY';

const EXAMPLES = [
  { hi: 'गेहूं में पीला रतुआ का इलाज क्या है?', en: 'How do I treat yellow rust in wheat?' },
  { hi: 'सरसों में माहू कीट कैसे रोकें?', en: 'How do I control aphids in mustard?' },
  { hi: 'क्या मैं एंडोसल्फान का छिड़काव कर सकता हूँ?', en: 'Can I spray Endosulfan?' },
];

export const Ask: React.FC = () => {
  const { language, tr } = useLanguage();
  const { farmerId, place } = useFarmer();
  const recorder = useAudioRecorder();
  const speaker = useSpeaker();

  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [conversation, setConversation] = useState<string | undefined>();
  const nextId = useRef(1);
  const last = useRef<HTMLLIElement | null>(null);

  useEffect(() => {
    last.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [turns.length, busy]);

  const update = (id: number, change: Partial<Turn>) =>
    setTurns((all) => all.map((turn) => (turn.id === id ? { ...turn, ...change } : turn)));

  const ask = async (question: string) => {
    const query = question.trim();
    if (!query || busy) return;
    const id = nextId.current++;
    setTurns((all) => [...all, { id, question: query }]);
    setText('');
    setNotice(null);
    setBusy(true);
    try {
      const reply = await postTextChat({
        query,
        farmer_id: farmerId,
        conversation_id: conversation,
        latitude: place.latitude,
        longitude: place.longitude,
      });
      setConversation(reply.conversation_id);
      update(id, {
        answer: {
          text: reply.reply,
          sources: reply.cited_sources,
          alert: reply.safety_alert,
          weather: reply.weather_advisory,
          conversationId: reply.conversation_id,
        },
      });
    } catch {
      update(id, { failed: query });
    } finally {
      setBusy(false);
    }
  };

  const sendRecording = useCallback(
    async (recording: Blob) => {
      setBusy(true);
      setNotice(null);
      try {
        const reply = await postVoiceChat(recording, farmerId, place.latitude, place.longitude);
        if (reply.heardSimulated) {
          // Never answer a question the farmer did not ask
          setNotice(tr('इस सर्वर पर आवाज़ पहचानने की सेवा चालू नहीं है। कृपया सवाल लिखकर पूछें।', 'Speech is not switched on for this server. Please type your question.'));
          return;
        }
        const spoken = reply.speechSimulated ? null : reply.audioBlob;
        setTurns((all) => [
          ...all,
          {
            id: nextId.current++,
            question: reply.transcript,
            answer: {
              text: reply.responseText,
              sources: reply.citedSources,
              alert: reply.escalated ? EMERGENCY : null,
              recording: spoken,
              conversationId: reply.conversationId,
            },
          },
        ]);
        speaker.say(reply.responseText, spoken);
      } catch (err) {
        setNotice(err instanceof ApiError && /no speech/i.test(err.message) ? tr('कुछ सुनाई नहीं दिया। माइक के पास बोलें।', 'Nothing was heard. Speak closer to the phone.') : tr('आपकी आवाज़ नहीं भेजी जा सकी। दोबारा कोशिश करें या सवाल लिखें।', 'Your recording could not be sent. Try again, or type your question.'));
      } finally {
        setBusy(false);
      }
    },
    [farmerId, place, speaker, tr]
  );

  // The recorder also stops by itself after 25 seconds, so send whenever a recording is ready
  const { audioBlob, resetRecorder } = recorder;
  useEffect(() => {
    if (!audioBlob) return;
    resetRecorder();
    if (audioBlob.size > 0) sendRecording(audioBlob);
  }, [audioBlob, resetRecorder, sendRecording]);

  const toggleMic = () => {
    setNotice(null);
    speaker.stop();
    if (recorder.isRecording) recorder.stopRecording();
    else recorder.startRecording();
  };

  const listen = async (answer: Answer) => {
    if (speaker.speaking) return speaker.stop();
    if (!(await speaker.say(answer.text, answer.recording))) {
      setNotice(tr('इस फ़ोन में हिन्दी आवाज़ नहीं मिली।', 'This device has no Hindi voice to read with.'));
    }
  };

  const rate = (turn: Turn, rated: 'up' | 'down') => {
    update(turn.id, { rated });
    if (turn.answer?.conversationId) {
      postFeedback({ conversation_id: turn.answer.conversationId, rating: rated === 'up' ? 5 : 1 }).catch(() => undefined);
    }
  };

  const empty = turns.length === 0;
  const micLabel = recorder.isRecording ? tr('रोकें और भेजें', 'Stop and send') : tr('बोलकर पूछें', 'Ask by voice');
  const micNotice = recorder.error && `${language === 'hi' ? recorder.error.hindiMessage : recorder.error.englishMessage} ${language === 'hi' ? recorder.error.actionGuidanceHindi : recorder.error.actionGuidanceEnglish}`;

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col">
      {empty ? (
        <div className="flex flex-1 flex-col items-center justify-center py-2 text-center sm:py-6">
          <h1 className="text-[2rem] sm:text-4xl">{tr('खेती का कोई सवाल है?', 'Have a farming question?')}</h1>
          <p className="mt-2 text-muted">{tr('बोलकर या लिखकर पूछें। जवाब हिन्दी में मिलेगा।', 'Speak or type. Answers are in Hindi.')}</p>
          <button
            type="button"
            onClick={toggleMic}
            disabled={busy}
            className={`mt-5 grid h-28 w-28 sm:mt-8 sm:h-32 sm:w-32 place-items-center rounded-full disabled:opacity-60 ${recorder.isRecording ? 'bg-danger text-white' : 'bg-mustard text-ink hover:bg-[#ffc31f]'}`}
            style={recorder.isRecording ? { boxShadow: `0 0 0 ${8 + recorder.volumeLevel * 28}px #fbe6e3` } : undefined}
            aria-label={micLabel}
          >
            {busy ? <Loader2 className="h-12 w-12 animate-spin" aria-hidden="true" /> : recorder.isRecording ? <Square className="h-11 w-11" fill="currentColor" aria-hidden="true" /> : <Mic className="h-14 w-14" aria-hidden="true" />}
          </button>
          <p className="mt-3 text-lg font-semibold" aria-live="polite">
            {recorder.isRecording ? tr(`सुन रहे हैं… ${Math.floor(recorder.recordingDuration)} सेकंड`, `Listening… ${Math.floor(recorder.recordingDuration)} s`) : micLabel}
          </p>

          <div className="mt-5 w-full text-left sm:mt-8">
            <h2 className="text-base font-semibold">{tr('या इनमें से चुनें', 'Or pick one')}</h2>
            <ul className="panel mt-2 divide-y divide-line overflow-hidden">
              {EXAMPLES.map((example) => (
                <li key={example.en}>
                  <button type="button" onClick={() => ask(tr(example.hi, example.en))} disabled={busy} className="example min-h-[54px] w-full px-4 py-2.5 text-left hover:bg-leaf-soft">
                    {tr(example.hi, example.en)}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : (
        <ol className="flex-1 space-y-7">
          {turns.map((turn, i) => (
            <li key={turn.id} ref={i === turns.length - 1 ? last : undefined} className="turn scroll-mt-20">
              <h2 className="text-xl">{turn.question}</h2>
              {turn.answer?.alert === EMERGENCY && <div className="mt-3"><Emergency /></div>}
              {turn.answer && turn.answer.alert !== EMERGENCY && <AnswerCard answer={turn.answer} speaking={speaker.speaking} rated={turn.rated} onListen={() => listen(turn.answer!)} onRate={(r) => rate(turn, r)} />}
              {turn.failed && (
                <div role="alert" className="mt-3 rounded-xl border border-danger bg-danger-soft p-4">
                  <p>{tr('जवाब नहीं आ सका। इंटरनेट देखकर दोबारा पूछें।', 'No answer came back. Check your connection and ask again.')}</p>
                  <button type="button" className="btn btn-line mt-3" onClick={() => ask(turn.failed!)}>{tr('दोबारा पूछें', 'Ask again')}</button>
                </div>
              )}
              {!turn.answer && !turn.failed && (
                <p className="mt-3 flex items-center gap-2 text-muted" role="status">
                  <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
                  {tr('जवाब ढूंढ रहे हैं…', 'Finding an answer…')}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}

      <div className="sticky bottom-[calc(61px+env(safe-area-inset-bottom))] z-20 -mx-4 bg-page px-4 pb-2 pt-3 md:bottom-0 md:mx-0 md:px-0 md:pb-4">
        {(notice || micNotice) && (
          <p role="alert" className="notice mb-2 rounded-lg border border-mustard bg-mustard-soft px-4 py-2.5 text-[15px]">{notice || micNotice}</p>
        )}
        <form
          className="flex items-center gap-1.5 rounded-xl border border-[#8b9a84] bg-white p-1.5 focus-within:border-leaf focus-within:ring-2 focus-within:ring-leaf"
          onSubmit={(event) => {
            event.preventDefault();
            ask(text);
          }}
        >
          <input
            id="question"
            aria-label={tr('अपना सवाल लिखें', 'Type your question')}
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={tr('अपना सवाल लिखें', 'Type your question')}
            className="min-h-[48px] min-w-0 flex-1 bg-transparent px-3 placeholder:text-muted focus-visible:outline-none"
          />
          {!empty && (
            <button type="button" onClick={toggleMic} disabled={busy} aria-label={micLabel} className={`grid h-12 w-12 shrink-0 place-items-center rounded-lg ${recorder.isRecording ? 'bg-danger text-white' : 'text-leaf hover:bg-leaf-soft'}`}>
              {recorder.isRecording ? <Square className="h-5 w-5" fill="currentColor" aria-hidden="true" /> : <Mic className="h-6 w-6" aria-hidden="true" />}
            </button>
          )}
          <button type="submit" id="send" disabled={!text.trim() || busy} aria-label={tr('भेजें', 'Send')} className="btn btn-main h-12 w-12 shrink-0 px-0">
            <SendHorizontal className="h-5 w-5" aria-hidden="true" />
          </button>
        </form>
        <p className="mt-2 text-center text-[13px] leading-snug text-muted">
          {tr('दवा डालने से पहले कृषि विज्ञान केंद्र या ', 'Before using any chemical, check with your local KVK or call ')}
          <a className="whitespace-nowrap underline" href="tel:18001801551">1800-180-1551</a>
          {tr(' पर पूछ लें।', '.')}
        </p>
      </div>
    </div>
  );
};

const AnswerCard: React.FC<{
  answer: Answer;
  speaking: boolean;
  rated?: 'up' | 'down';
  onListen: () => void;
  onRate: (rated: 'up' | 'down') => void;
}> = ({ answer, speaking, rated, onListen, onRate }) => {
  const { tr } = useLanguage();
  const banned = answer.alert?.startsWith('BANNED_CHEMICAL');
  const pest = answer.alert === 'QUARANTINE_PEST_ALERT';

  return (
    <div className={`answer mt-3 overflow-hidden rounded-xl border bg-white ${banned ? 'border-danger' : 'border-line'}`}>
      {banned && <p className="bg-danger px-4 py-2.5 text-lg font-bold text-white">{tr('यह दवा प्रतिबंधित है। इस्तेमाल न करें।', 'This chemical is banned. Do not use it.')}</p>}
      {pest && <p className="bg-mustard px-4 py-2.5 text-lg font-bold">{tr('यह कीट तेज़ी से फैलता है। तुरंत सूचना दें।', 'This pest spreads fast. Report it now.')}</p>}
      <div className="p-4 sm:p-5">
        <p lang="hi" className="whitespace-pre-line">{answer.text}</p>
        {answer.weather && <p lang="hi" className="mt-4 rounded-lg bg-mustard-soft px-3.5 py-2.5 text-[15px]">{answer.weather}</p>}
        {answer.sources.length > 0 && (
          <p className="note mt-4">
            {tr('आधार: ', 'Based on: ')}
            {answer.sources.map((source) => `${source.title} (${source.authority}, ${source.year})`).join('; ')}
          </p>
        )}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button type="button" onClick={onListen} className="btn btn-line">
            {speaking ? <Square className="h-4 w-4" fill="currentColor" aria-hidden="true" /> : <Volume2 className="h-5 w-5" aria-hidden="true" />}
            {speaking ? tr('रोकें', 'Stop') : tr('सुनें', 'Listen')}
          </button>
          <span className="ml-auto text-[15px] text-muted">{rated ? tr('धन्यवाद', 'Thank you') : tr('काम आया?', 'Helpful?')}</span>
          {(['up', 'down'] as const).map((way) => {
            const Icon = way === 'up' ? ThumbsUp : ThumbsDown;
            return (
              <button key={way} type="button" disabled={!!rated} onClick={() => onRate(way)} aria-label={way === 'up' ? tr('हाँ, काम आया', 'Yes, helpful') : tr('नहीं, काम नहीं आया', 'No, not helpful')} aria-pressed={rated === way} className={`grid h-12 w-12 place-items-center rounded-lg border border-line ${rated === way ? 'bg-leaf text-white' : 'hover:border-leaf'}`}>
                <Icon className="h-5 w-5" aria-hidden="true" />
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
