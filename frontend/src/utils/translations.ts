/**
 * Comprehensive Bilingual Dictionary for KisanSaathi-AI.
 * Hindi ('hi') and Indian English ('en').
 */

export type Language = 'hi' | 'en';

export interface Translations {
  appName: string;
  appSubtitle: string;
  tabs: {
    voice: string;
    chat: string;
    cropDoctor: string;
    weather: string;
    history: string;
    cropAdvisor: string;
  };
  voice: {
    tapToSpeak: string;
    listening: string;
    processing: string;
    playing: string;
    timeRemaining: string;
    yourQuestion: string;
    advisorReply: string;
    latency: string;
    citedSources: string;
    noAudioYet: string;
    slowSpeed: string;
    normalSpeed: string;
    fastSpeed: string;
    replay: string;
  };
  chat: {
    placeholder: string;
    send: string;
    quickPromptsTitle: string;
    quickPrompts: string[];
    noMessages: string;
    safetyAlert: string;
    weatherNotice: string;
    feedbackPrompt: string;
    feedbackThanks: string;
  };
  cropDoctor: {
    title: string;
    subtitle: string;
    dragDrop: string;
    takePhoto: string;
    selectFromGallery: string;
    analyzing: string;
    diagnoseButton: string;
    cropHintLabel: string;
    selectCropHint: string;
    cropHints: string[];
    resultTitle: string;
    crop: string;
    disease: string;
    pathogen: string;
    severity: string;
    confidence: string;
    organicControl: string;
    chemicalControl: string;
    safetyWarning: string;
    citedManual: string;
    ppeAlert: string;
  };
  weather: {
    title: string;
    subtitle: string;
    temperature: string;
    humidity: string;
    rainProb: string;
    sprayFeasible: string;
    sprayNotFeasible: string;
    advisoryTitle: string;
    autoDetectGps: string;
    detectingGps: string;
  };
  history: {
    title: string;
    farmerProfile: string;
    conversationsCount: string;
    noHistory: string;
    lastConsulted: string;
    viewSession: string;
  };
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
  common: {
    close: string;
    submit: string;
    cancel: string;
    retry: string;
    error: string;
    loading: string;
    verifiedIcar: string;
    verifiedCibrc: string;
  };
}

export const translations: Record<Language, Translations> = {
  hi: {
    appName: 'किसान साथी',
    appSubtitle: 'आवाज़-आधारित प्रमाणित कृषि सहायक',
    tabs: {
      voice: 'आवाज़ सलाह',
      chat: 'चैट परामर्श',
      cropDoctor: 'फसल डॉक्टर',
      cropAdvisor: 'फसल व मुनाफा',
      weather: 'मौसम व छिड़काव',
      history: 'इतिहास',
    },
    voice: {
      tapToSpeak: 'बोलने के लिए दबाएं',
      listening: 'सुन रहे हैं... (रोकने के लिए दबाएं)',
      processing: 'उत्तर तैयार कर रहे हैं...',
      playing: 'उत्तर सुन रहे हैं...',
      timeRemaining: 'समय',
      yourQuestion: '🌾 आपका प्रश्न (Voice Query)',
      advisorReply: '🤖 किसान साथी परामर्श (ICAR Grounded)',
      latency: 'गति',
      citedSources: 'प्रमाणित वैज्ञानिक संदर्भ',
      noAudioYet: 'नीचे दिए गए माइक बटन को दबाकर अपना प्रश्न हिन्दी में बोलें।',
      slowSpeed: 'धीमी आवाज़',
      normalSpeed: 'सामान्य',
      fastSpeed: 'तेज़ आवाज़',
      replay: 'पुनः सुनें',
    },
    chat: {
      placeholder: 'अपनी फसल, कीट या खाद के बारे में यहाँ लिखें...',
      send: 'भेजें',
      quickPromptsTitle: 'त्वरित प्रश्न चुनें:',
      quickPrompts: [
        'गेहूं में पीला रतुआ का उपचार क्या है?',
        'टमाटर में पत्ती धब्बा रोग कैसे रोकें?',
        'क्या आज कीटनाशक छिड़काव के लिए मौसम सही है?',
        'कपास में गुलाबी सुंडी नियंत्रण के उपाय बताएं।',
      ],
      noMessages: 'अभी तक कोई संदेश नहीं है। नीचे त्वरित प्रश्न चुनें या लिखें।',
      safetyAlert: '⚠️ महत्वपूर्ण सुरक्षा चेतावनी',
      weatherNotice: '⛅ स्थानीय मौसम परामर्श',
      feedbackPrompt: 'क्या यह सलाह आपके लिए उपयोगी थी?',
      feedbackThanks: 'आपकी राय दर्ज करने के लिए धन्यवाद!',
    },
    cropDoctor: {
      title: 'फसल डॉक्टर (रोग निदान)',
      subtitle: 'प्रभावित पत्ते की फोटो खींचें और ICAR प्रमाणित उपचार पाएं',
      dragDrop: 'पत्ते की फोटो यहाँ खींचें या अपलोड करें',
      takePhoto: 'कैमरे से फोटो लें',
      selectFromGallery: 'गैलरी से चुनें',
      analyzing: 'AI रोग निदान कर रहा है...',
      diagnoseButton: 'रोग की जांच करें',
      cropHintLabel: 'फसल का प्रकार चुनें (वैकल्पिक):',
      selectCropHint: 'फसल चुनें',
      cropHints: ['गेहूं (Wheat)', 'कपास (Cotton)', 'टमाटर (Tomato)', 'धान (Rice)', 'सरसों (Mustard)'],
      resultTitle: 'निदान परिणाम एवं वैज्ञानिक सिफारिश',
      crop: 'फसल',
      disease: 'पहचाना गया रोग',
      pathogen: 'रोगजनक (Pathogen)',
      severity: 'तीव्रता (Severity)',
      confidence: 'सटीकता',
      organicControl: 'जैविक नियंत्रण (Organic Control)',
      chemicalControl: 'रासायनिक नियंत्रण (CIBRC Approved Chemical)',
      safetyWarning: 'सुरक्षा एवं पीपीई चेतावनी',
      citedManual: 'प्रमाणित अनुसंधान निर्देशिका',
      ppeAlert: 'कीटनाशक छिड़कते समय मास्क, दस्ताने और चश्मे का प्रयोग अनिवार्य है।',
    },
    weather: {
      title: 'कृषि मौसम एवं छिड़काव परामर्श',
      subtitle: 'Open-Meteo मौसम आंकड़ों पर आधारित छिड़काव अनुकूलता जांच',
      temperature: 'तापमान',
      humidity: 'आर्द्रता',
      rainProb: 'बारिश की संभावना',
      sprayFeasible: 'मौसम छिड़काव के अनुकूल है',
      sprayNotFeasible: 'मौसम छिड़काव के अनुकूल नहीं है (हवा या बारिश का खतरा)',
      advisoryTitle: 'विशेष कृषि मौसम सलाह',
      autoDetectGps: 'जीपीएस से स्थान प्राप्त करें',
      detectingGps: 'स्थान खोज रहे हैं...',
    },
    history: {
      title: 'परामर्श इतिहास',
      farmerProfile: 'किसान प्रोफ़ाइल',
      conversationsCount: 'कुल परामर्श सत्र',
      noHistory: 'अभी तक कोई पुराना परामर्श उपलब्ध नहीं है।',
      lastConsulted: 'दिनांक',
      viewSession: 'सत्र देखें',
    },
    emergency: {
      title: '🚨 आपातकालीन चिकित्सा चेतावनी (Acute Safety Warning)',
      call108: 'एम्बुलेंस 108 डायल करें',
      callKcc: 'किसान कॉल सेंटर 1800-180-1551',
      ambulanceNumber: '108',
      kccNumber: '18001801551',
      warningText: 'कीटनाशक विषाक्तता के लक्षण दिखने पर तुरंत प्राथमिक उपचार करें और अस्पताल जाएं:',
      firstAidStep1: '1. रोगी को तुरंत ताज़ी हवा में ले जाएं और कीटनाशक से सने कपड़े उतारें।',
      firstAidStep2: '2. त्वचा और आंखों को 15 मिनट तक बहते साफ पानी से अच्छी तरह धोएं।',
      firstAidStep3: '3. बिना डॉक्टर की सलाह के उल्टी न कराएं। 108 पर संपर्क करें।',
    },
    common: {
      close: 'बंद करें',
      submit: 'सबमिट करें',
      cancel: 'रद्द करें',
      retry: 'पुनः प्रयास करें',
      error: 'त्रुटि हुई',
      loading: 'लोड हो रहा है...',
      verifiedIcar: 'ICAR प्रमाणित',
      verifiedCibrc: 'CIBRC स्वीकृत',
    },
  },
  en: {
    appName: 'KisanSaathi-AI',
    appSubtitle: 'Voice-First Grounded Agricultural Assistant',
    tabs: {
      voice: 'Voice Mode',
      chat: 'Text Chat',
      cropDoctor: 'Crop Doctor',
      cropAdvisor: 'Crop & Profit Advisor',
      weather: 'Weather & Spray',
      history: 'History',
    },
    voice: {
      tapToSpeak: 'Tap to Speak',
      listening: 'Listening... (Tap to stop)',
      processing: 'Preparing your answer...',
      playing: 'Playing answer...',
      timeRemaining: 'Time',
      yourQuestion: '🌾 Your Voice Query',
      advisorReply: '🤖 KisanSaathi Advisory (ICAR Grounded)',
      latency: 'Latency',
      citedSources: 'Scientific Cited Sources',
      noAudioYet: 'Tap the microphone button below to speak your question in Hindi or English.',
      slowSpeed: 'Slow',
      normalSpeed: 'Normal',
      fastSpeed: 'Fast',
      replay: 'Replay',
    },
    chat: {
      placeholder: 'Ask about crop diseases, pest control, or fertilizers...',
      send: 'Send',
      quickPromptsTitle: 'Suggested queries:',
      quickPrompts: [
        'How to manage Yellow Rust in Wheat?',
        'Organic treatment for Tomato Early Blight',
        'Is today safe for chemical pesticide spraying?',
        'Control measures for Pink Bollworm in Cotton',
      ],
      noMessages: 'No messages yet. Select a suggested query or type below.',
      safetyAlert: '⚠️ Important Safety Alert',
      weatherNotice: '⛅ Local Weather Advisory',
      feedbackPrompt: 'Was this advisory helpful to you?',
      feedbackThanks: 'Thank you for your feedback!',
    },
    cropDoctor: {
      title: 'Crop Doctor (Disease Diagnosis)',
      subtitle: 'Upload leaf photo to receive ICAR-grounded multimodal pathology assessment',
      dragDrop: 'Drag and drop leaf image here or upload',
      takePhoto: 'Take Photo',
      selectFromGallery: 'Select from Gallery',
      analyzing: 'AI Pathologist Analyzing...',
      diagnoseButton: 'Diagnose Disease',
      cropHintLabel: 'Select Crop Hint (Optional):',
      selectCropHint: 'Select Crop',
      cropHints: ['Wheat', 'Cotton', 'Tomato', 'Rice', 'Mustard'],
      resultTitle: 'Diagnostic Assessment & Scientific Recommendation',
      crop: 'Crop',
      disease: 'Diagnosed Disease',
      pathogen: 'Pathogen',
      severity: 'Severity',
      confidence: 'Confidence',
      organicControl: 'Organic Control',
      chemicalControl: 'CIBRC Approved Chemical Control',
      safetyWarning: 'Safety & PPE Precautions',
      citedManual: 'Authoritative Guideline',
      ppeAlert: 'Mandatory PPE: Wear chemical-resistant gloves, respirator mask, and goggles during spraying.',
    },
    weather: {
      title: 'Agricultural Weather & Spray Advisory',
      subtitle: 'Open-Meteo meteorological heuristics for spray feasibility',
      temperature: 'Temperature',
      humidity: 'Humidity',
      rainProb: 'Rain Probability',
      sprayFeasible: 'Weather is favorable for pesticide spraying',
      sprayNotFeasible: 'Weather is NOT favorable for spraying (Risk of rain or high winds)',
      advisoryTitle: 'Localized Agricultural Advice',
      autoDetectGps: 'Auto-detect GPS Location',
      detectingGps: 'Locating...',
    },
    history: {
      title: 'Consultation History',
      farmerProfile: 'Farmer Profile',
      conversationsCount: 'Total Consultations',
      noHistory: 'No past consultations found.',
      lastConsulted: 'Date',
      viewSession: 'View Session',
    },
    emergency: {
      title: '🚨 CRITICAL MEDICAL EMERGENCY (Pesticide Poisoning Alert)',
      call108: 'Call 108 (Ambulance)',
      callKcc: 'Call 1800-180-1551 (Kisan Call Centre)',
      ambulanceNumber: '108',
      kccNumber: '18001801551',
      warningText: 'If symptoms of acute pesticide poisoning appear, take immediate first aid action:',
      firstAidStep1: '1. Move patient to fresh air immediately and remove contaminated clothes.',
      firstAidStep2: '2. Wash skin and eyes with clean running water for 15 minutes.',
      firstAidStep3: '3. Do not induce vomiting without medical supervision. Dial 108 immediately.',
    },
    common: {
      close: 'Close',
      submit: 'Submit',
      cancel: 'Cancel',
      retry: 'Retry',
      error: 'Error',
      loading: 'Loading...',
      verifiedIcar: 'ICAR Verified',
      verifiedCibrc: 'CIBRC Approved',
    },
  },
};
