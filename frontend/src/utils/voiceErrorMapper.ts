import { VoiceError } from '../types/audio';

export function mapMediaErrorToVoiceError(err: unknown): VoiceError {
  const error = err as Error;
  const name = error?.name || '';

  switch (name) {
    case 'NotAllowedError':
    case 'PermissionDeniedError':
      return {
        code: 'PERMISSION_DENIED',
        hindiMessage: 'माइक्रोफ़ोन की अनुमति अस्वीकृत है।',
        englishMessage: 'Microphone permission was denied.',
        actionGuidanceHindi: 'कृपया ब्राउज़र सेटिंग्स में जाकर माइक्रोफ़ोन की अनुमति (Allow) दें और पुनः प्रयास करें।',
        actionGuidanceEnglish: 'Please allow microphone access in your browser site settings.',
      };
    case 'NotFoundError':
    case 'DevicesNotFoundError':
      return {
        code: 'DEVICE_NOT_FOUND',
        hindiMessage: 'कोई माइक्रोफ़ोन नहीं मिला।',
        englishMessage: 'No microphone was detected on your device.',
        actionGuidanceHindi: 'कृपया जांचें कि आपका हेडसेट या माइक ठीक से जुड़ा हुआ है।',
        actionGuidanceEnglish: 'Please connect a working microphone or headset.',
      };
    case 'NotReadableError':
    case 'TrackStartError':
      return {
        code: 'HARDWARE_BUSY',
        hindiMessage: 'माइक्रोफ़ोन चालू नहीं हो सका।',
        englishMessage: 'Microphone hardware is busy or in use.',
        actionGuidanceHindi: 'हो सकता है माइक किसी अन्य ऐप में उपयोग हो रहा हो। कृपया अन्य ऐप बंद करें।',
        actionGuidanceEnglish: 'The microphone is in use by another application.',
      };
    case 'SecurityError':
      return {
        code: 'INSECURE_CONTEXT',
        hindiMessage: 'माइक्रोफ़ोन के लिए सुरक्षित कनेक्शन आवश्यक है।',
        englishMessage: 'Microphone requires a secure connection (HTTPS).',
        actionGuidanceHindi: 'कृपया वेबसाइट को HTTPS या localhost पर खोलें।',
        actionGuidanceEnglish: 'Please access the application over HTTPS or localhost.',
      };
    default:
      return {
        code: 'UNKNOWN_ERROR',
        hindiMessage: 'आवाज़ रिकॉर्ड करने में त्रुटि हुई।',
        englishMessage: error?.message || 'An error occurred while accessing the microphone.',
        actionGuidanceHindi: 'कृपया पृष्ठ को रीफ़्रेश करें और पुनः प्रयास करें।',
        actionGuidanceEnglish: 'Please refresh the page and try again.',
      };
  }
}
