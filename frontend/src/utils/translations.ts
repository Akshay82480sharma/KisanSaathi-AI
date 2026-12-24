/**
 * First-aid wording, kept in one place because it must never drift between screens.
 * All other text sits next to where it is used, through `tr(hindi, english)`.
 */
export type Language = 'hi' | 'en';

export interface Translations {
  emergency: {
    title: string;
    call108: string;
    callKcc: string;
    ambulanceNumber: string;
    kccNumber: string;
    warningText: string;
    firstAidStep1: string;
    firstAidStep2: string;
    firstAidStep3: string;
  };
}

export const translations: Record<Language, Translations> = {
  hi: {
    emergency: {
      title: 'आपातकालीन: अभी 108 पर कॉल करें',
      call108: '108 एम्बुलेंस को कॉल करें',
      callKcc: 'किसान कॉल सेंटर 1800-180-1551',
      ambulanceNumber: '108',
      kccNumber: '18001801551',
      warningText: 'कीटनाशक का ज़हर जानलेवा हो सकता है। मदद आने तक ये करें:',
      firstAidStep1: 'मरीज़ को तुरंत खुली हवा में ले जाएं और कीटनाशक से सने कपड़े उतारें।',
      firstAidStep2: 'त्वचा और आंखों को 15 मिनट तक बहते साफ़ पानी से धोएं।',
      firstAidStep3: 'डॉक्टर के कहे बिना उल्टी न कराएं। दवा का डिब्बा अस्पताल साथ ले जाएं।',
    },
  },
  en: {
    emergency: {
      title: 'Medical emergency: call 108 now',
      call108: 'Call 108 for an ambulance',
      callKcc: 'Kisan Call Centre 1800-180-1551',
      ambulanceNumber: '108',
      kccNumber: '18001801551',
      warningText: 'Pesticide poisoning can kill. Until help arrives:',
      firstAidStep1: 'Move the person to fresh air and take off clothes with pesticide on them.',
      firstAidStep2: 'Wash skin and eyes with clean running water for 15 minutes.',
      firstAidStep3: 'Do not make them vomit unless a doctor says so. Take the pesticide container to the hospital.',
    },
  },
};
