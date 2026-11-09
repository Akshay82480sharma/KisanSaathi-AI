import { useState, useRef, useCallback, useEffect } from 'react';
import { VoiceError } from '../types/audio';
import { mapMediaErrorToVoiceError } from '../utils/voiceErrorMapper';
import { encodeWAV, downsampleBuffer } from '../utils/wavEncoder';

export interface UseAudioRecorderReturn {
  isRecording: boolean;
  recordingDuration: number;
  audioBlob: Blob | null;
  error: VoiceError | null;
  analyserNode: AnalyserNode | null;
  volumeLevel: number; // 0 to 1
  startRecording: () => Promise<void>;
  stopRecording: () => Promise<Blob | null>;
  cancelRecording: () => void;
  resetRecorder: () => void;
}

const MAX_RECORDING_SECONDS = 25; // 25.0s safety cutoff (backend maximum is 30.0s)

export function useAudioRecorder(): UseAudioRecorderReturn {
  const [isRecording, setIsRecording] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [error, setError] = useState<VoiceError | null>(null);
  const [analyserNode, setAnalyserNode] = useState<AnalyserNode | null>(null);
  const [volumeLevel, setVolumeLevel] = useState(0);

  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sourceNodeRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorNodeRef = useRef<ScriptProcessorNode | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaRecorderChunksRef = useRef<Blob[]>([]);

  const rawAudioBuffersRef = useRef<Float32Array[]>([]);
  const timerRef = useRef<number | null>(null);
  const durationRef = useRef<number>(0);
  const animFrameRef = useRef<number | null>(null);

  const cleanupAudioNodes = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (processorNodeRef.current) {
      processorNodeRef.current.disconnect();
      processorNodeRef.current = null;
    }
    if (sourceNodeRef.current) {
      sourceNodeRef.current.disconnect();
      sourceNodeRef.current = null;
    }
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    setAnalyserNode(null);
    setVolumeLevel(0);
  }, []);

  const stopRecording = useCallback((): Promise<Blob | null> => {
    return new Promise((resolve) => {
      if (!isRecording && !mediaStreamRef.current) {
        resolve(null);
        return;
      }

      setIsRecording(false);

      // Stop MediaRecorder if running
      const mr = mediaRecorderRef.current;
      if (mr && mr.state !== 'inactive') {
        try {
          mr.stop();
        } catch {
          // ignore
        }
      }

      // Check if we captured raw float32 samples
      const buffers = rawAudioBuffersRef.current;
      let finalBlob: Blob | null = null;

      if (buffers.length > 0 && audioContextRef.current) {
        const inputRate = audioContextRef.current.sampleRate;
        const totalLength = buffers.reduce((acc, b) => acc + b.length, 0);
        const mergedBuffer = new Float32Array(totalLength);
        let offset = 0;
        for (const b of buffers) {
          mergedBuffer.set(b, offset);
          offset += b.length;
        }

        // Downsample to 16000Hz (Gnani Prisma STT native sample rate)
        const targetRate = 16000;
        const downsampled = downsampleBuffer(mergedBuffer, inputRate, targetRate);
        finalBlob = encodeWAV(downsampled, targetRate);
      } else if (mediaRecorderChunksRef.current.length > 0) {
        // Fallback to MediaRecorder Blob
        const mime = mr?.mimeType || 'audio/webm';
        finalBlob = new Blob(mediaRecorderChunksRef.current, { type: mime });
      }

      rawAudioBuffersRef.current = [];
      mediaRecorderChunksRef.current = [];
      cleanupAudioNodes();

      if (finalBlob) {
        setAudioBlob(finalBlob);
        resolve(finalBlob);
      } else {
        resolve(null);
      }
    });
  }, [cleanupAudioNodes, isRecording]);

  const startRecording = useCallback(async () => {
    setError(null);
    setAudioBlob(null);
    setRecordingDuration(0);
    durationRef.current = 0;
    rawAudioBuffersRef.current = [];
    mediaRecorderChunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          sampleRate: 16000,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
        video: false,
      });
      mediaStreamRef.current = stream;

      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioContextRef.current = audioCtx;

      const sourceNode = audioCtx.createMediaStreamSource(stream);
      sourceNodeRef.current = sourceNode;

      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.82;
      sourceNode.connect(analyser);
      setAnalyserNode(analyser);

      // Raw PCM Capture via ScriptProcessorNode (bufferSize=4096, 1 input, 1 output)
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      processorNodeRef.current = processor;
      processor.onaudioprocess = (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        rawAudioBuffersRef.current.push(new Float32Array(inputData));
      };
      sourceNode.connect(processor);
      // Connect to a mute node rather than destination to prevent speaker feedback
      const muteGain = audioCtx.createGain();
      muteGain.gain.value = 0;
      processor.connect(muteGain);
      muteGain.connect(audioCtx.destination);

      // Volume monitoring loop
      const pcmData = new Uint8Array(analyser.frequencyBinCount);
      const updateVolume = () => {
        if (!analyser) return;
        analyser.getByteFrequencyData(pcmData);
        let sum = 0;
        for (let i = 0; i < pcmData.length; i++) {
          sum += pcmData[i];
        }
        const avg = sum / pcmData.length / 255;
        setVolumeLevel(avg);
        animFrameRef.current = requestAnimationFrame(updateVolume);
      };
      animFrameRef.current = requestAnimationFrame(updateVolume);

      // Parallel MediaRecorder as safety backup
      try {
        let mime = 'audio/webm;codecs=opus';
        if (typeof MediaRecorder !== 'undefined') {
          if (!MediaRecorder.isTypeSupported(mime)) {
            mime = MediaRecorder.isTypeSupported('audio/webm')
              ? 'audio/webm'
              : MediaRecorder.isTypeSupported('audio/wav')
              ? 'audio/wav'
              : '';
          }
          const mr = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
          mediaRecorderRef.current = mr;
          mr.ondataavailable = (event) => {
            if (event.data && event.data.size > 0) {
              mediaRecorderChunksRef.current.push(event.data);
            }
          };
          mr.start(250);
        }
      } catch (mrErr) {
        console.warn('MediaRecorder init fallback note:', mrErr);
      }

      setIsRecording(true);

      // Safety countdown timer (max 25.0 seconds)
      timerRef.current = window.setInterval(() => {
        durationRef.current += 1;
        setRecordingDuration(durationRef.current);

        if (durationRef.current >= MAX_RECORDING_SECONDS) {
          console.warn('Recording reached 25.0s safety cutoff. Auto-stopping.');
          stopRecording();
        }
      }, 1000);
    } catch (err) {
      console.error('Failed to start audio recording:', err);
      const voiceErr = mapMediaErrorToVoiceError(err);
      setError(voiceErr);
      cleanupAudioNodes();
      setIsRecording(false);
    }
  }, [cleanupAudioNodes, stopRecording]);

  const cancelRecording = useCallback(() => {
    rawAudioBuffersRef.current = [];
    mediaRecorderChunksRef.current = [];
    cleanupAudioNodes();
    setIsRecording(false);
    setAudioBlob(null);
    setRecordingDuration(0);
  }, [cleanupAudioNodes]);

  const resetRecorder = useCallback(() => {
    cancelRecording();
    setError(null);
  }, [cancelRecording]);

  useEffect(() => {
    return () => {
      cleanupAudioNodes();
    };
  }, [cleanupAudioNodes]);

  return {
    isRecording,
    recordingDuration,
    audioBlob,
    error,
    analyserNode,
    volumeLevel,
    startRecording,
    stopRecording,
    cancelRecording,
    resetRecorder,
  };
}
