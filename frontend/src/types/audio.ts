/**
 * Audio and Voice Interaction Types for KisanSaathi-AI.
 */

export type VoiceState = 'idle' | 'recording' | 'processing' | 'playing';

export interface VoiceError {
  code: string;
  hindiMessage: string;
  englishMessage: string;
  actionGuidanceHindi: string;
  actionGuidanceEnglish: string;
}

export interface AudioVisualizerProps {
  analyserNode: AnalyserNode | null;
  isRecording: boolean;
  barCount?: number;
  height?: number;
}
