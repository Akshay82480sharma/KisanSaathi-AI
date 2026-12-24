import { useCallback, useEffect, useRef, useState } from 'react';

/** Plays the server's recording, or reads the text with the phone's own voice when there is none. */
export function useSpeaker() {
  const audio = useRef<HTMLAudioElement | null>(null);
  const url = useRef<string | null>(null);
  const [speaking, setSpeaking] = useState(false);

  const stop = useCallback(() => {
    audio.current?.pause();
    audio.current = null;
    if (url.current) URL.revokeObjectURL(url.current);
    url.current = null;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
  }, []);

  useEffect(() => stop, [stop]);

  /** Resolves to false when nothing could be played. */
  const say = useCallback(
    async (text: string, recording?: Blob | null, lang = 'hi-IN'): Promise<boolean> => {
      stop();
      if (recording && recording.size > 0) {
        url.current = URL.createObjectURL(recording);
        const player = new Audio(url.current);
        audio.current = player;
        player.onended = stop;
        try {
          await player.play();
          setSpeaking(true);
          return true;
        } catch {
          stop();
          return false;
        }
      }
      const synth = window.speechSynthesis;
      const voice = synth?.getVoices().find((v) => v.lang.replace('_', '-').startsWith(lang.slice(0, 2)));
      if (!synth || !voice) return false;
      const speech = new SpeechSynthesisUtterance(text);
      speech.voice = voice;
      speech.lang = voice.lang;
      speech.rate = 0.95;
      speech.onend = speech.onerror = () => setSpeaking(false);
      synth.speak(speech);
      setSpeaking(true);
      return true;
    },
    [stop]
  );

  return { speaking, say, stop };
}
