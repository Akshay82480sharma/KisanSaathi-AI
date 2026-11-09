import { useState, useRef, useCallback, useEffect } from 'react';

export interface UseAudioPlayerReturn {
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  playbackRate: number;
  volume: number;
  isMuted: boolean;
  autoplayBlocked: boolean;
  audioUrl: string | null;
  play: () => Promise<void>;
  pause: () => void;
  replay: () => void;
  seek: (seconds: number) => void;
  setSpeed: (rate: number) => void;
  setVolumeLevel: (vol: number) => void;
  toggleMute: () => void;
  loadAudioBlob: (blob: Blob, autoPlay?: boolean) => void;
  clearAudio: () => void;
}

export function useAudioPlayer(): UseAudioPlayerReturn {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [playbackRate, setPlaybackRate] = useState(1.0);
  const [volume, setVolume] = useState(1.0);
  const [isMuted, setIsMuted] = useState(false);
  const [autoplayBlocked, setAutoplayBlocked] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);

  // Initialize internal audio element once
  useEffect(() => {
    const audio = new Audio();
    audio.preload = 'auto';
    audioRef.current = audio;

    const handleTimeUpdate = () => {
      setCurrentTime(audio.currentTime);
    };

    const handleLoadedMetadata = () => {
      setDuration(audio.duration || 0);
    };

    const handleEnded = () => {
      setIsPlaying(false);
      setCurrentTime(0);
    };

    const handlePause = () => {
      setIsPlaying(false);
    };

    const handlePlay = () => {
      setIsPlaying(true);
      setAutoplayBlocked(false);
    };

    audio.addEventListener('timeupdate', handleTimeUpdate);
    audio.addEventListener('loadedmetadata', handleLoadedMetadata);
    audio.addEventListener('ended', handleEnded);
    audio.addEventListener('pause', handlePause);
    audio.addEventListener('play', handlePlay);

    return () => {
      audio.pause();
      audio.removeEventListener('timeupdate', handleTimeUpdate);
      audio.removeEventListener('loadedmetadata', handleLoadedMetadata);
      audio.removeEventListener('ended', handleEnded);
      audio.removeEventListener('pause', handlePause);
      audio.removeEventListener('play', handlePlay);
      audioRef.current = null;
    };
  }, []);

  const play = useCallback(async () => {
    const audio = audioRef.current;
    if (!audio) return;

    try {
      await audio.play();
      setIsPlaying(true);
      setAutoplayBlocked(false);
    } catch (err) {
      console.warn('Audio playback error (likely browser autoplay restriction):', err);
      setIsPlaying(false);
      setAutoplayBlocked(true);
    }
  }, []);

  const pause = useCallback(() => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      setIsPlaying(false);
    }
  }, []);

  const replay = useCallback(() => {
    const audio = audioRef.current;
    if (audio) {
      audio.currentTime = 0;
      setCurrentTime(0);
      play();
    }
  }, [play]);

  const seek = useCallback((seconds: number) => {
    const audio = audioRef.current;
    if (audio && !isNaN(seconds)) {
      const targetTime = Math.max(0, Math.min(seconds, audio.duration || seconds));
      audio.currentTime = targetTime;
      setCurrentTime(targetTime);
    }
  }, []);

  const setSpeed = useCallback((rate: number) => {
    const audio = audioRef.current;
    if (audio) {
      audio.playbackRate = rate;
      setPlaybackRate(rate);
    }
  }, []);

  const setVolumeLevel = useCallback((vol: number) => {
    const audio = audioRef.current;
    if (audio) {
      const clamped = Math.max(0, Math.min(1, vol));
      audio.volume = clamped;
      setVolume(clamped);
      if (clamped > 0 && isMuted) {
        audio.muted = false;
        setIsMuted(false);
      }
    }
  }, [isMuted]);

  const toggleMute = useCallback(() => {
    const audio = audioRef.current;
    if (audio) {
      const newMuted = !audio.muted;
      audio.muted = newMuted;
      setIsMuted(newMuted);
    }
  }, []);

  const clearAudio = useCallback(() => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.src = '';
    }
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    setAutoplayBlocked(false);
  }, [audioUrl]);

  const loadAudioBlob = useCallback(
    (blob: Blob, autoPlay: boolean = true) => {
      clearAudio();
      const url = URL.createObjectURL(blob);
      setAudioUrl(url);

      const audio = audioRef.current;
      if (audio) {
        audio.src = url;
        audio.playbackRate = playbackRate;
        audio.volume = volume;
        audio.muted = isMuted;

        if (autoPlay) {
          // Attempt immediate playback
          audio
            .play()
            .then(() => {
              setIsPlaying(true);
              setAutoplayBlocked(false);
            })
            .catch((err) => {
              console.warn('Autoplay prevented:', err);
              setIsPlaying(false);
              setAutoplayBlocked(true);
            });
        }
      }
    },
    [clearAudio, isMuted, playbackRate, volume]
  );

  // Clean up Object URL when unmounted
  useEffect(() => {
    return () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  return {
    isPlaying,
    currentTime,
    duration,
    playbackRate,
    volume,
    isMuted,
    autoplayBlocked,
    audioUrl,
    play,
    pause,
    replay,
    seek,
    setSpeed,
    setVolumeLevel,
    toggleMute,
    loadAudioBlob,
    clearAudio,
  };
}
