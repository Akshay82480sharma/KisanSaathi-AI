import React, { useState } from 'react';
import { Mic, MessageSquareText, Leaf, CloudSun, TrendingUp } from 'lucide-react';
import { useLanguage } from './context/LanguageContext';
import { Header } from './components/common/Header';
import { EmergencyBanner } from './components/common/EmergencyBanner';
import { VoiceConsultation } from './components/voice/VoiceConsultation';
import { ChatInterface } from './components/chat/ChatInterface';
import { CropDiseaseUploader } from './components/crop/CropDiseaseUploader';
import { CropIntelligenceDashboard } from './components/crop/CropIntelligenceDashboard';
import { WeatherWidget } from './components/weather/WeatherWidget';
import { ConversationHistory } from './components/history/ConversationHistory';
import { WeatherResponse } from './types/api';

type ActiveTab = 'voice' | 'chat' | 'advisor' | 'crop' | 'weather';

export const App: React.FC = () => {
  const { t } = useLanguage();

  const [activeTab, setActiveTab] = useState<ActiveTab>('advisor');
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [currentWeather, setCurrentWeather] = useState<WeatherResponse | null>(null);
  const [emergencyAlert, setEmergencyAlert] = useState<string | null>(null);

  const handleEmergencyDetected = (alert: string) => {
    setEmergencyAlert(alert);
  };

  const navTabs: { id: ActiveTab; label: string; icon: React.ReactNode }[] = [
    {
      id: 'voice',
      label: t.tabs.voice,
      icon: <Mic className="w-5 h-5" />,
    },
    {
      id: 'advisor',
      label: t.tabs.cropAdvisor,
      icon: <TrendingUp className="w-5 h-5" />,
    },
    {
      id: 'chat',
      label: t.tabs.chat,
      icon: <MessageSquareText className="w-5 h-5" />,
    },
    {
      id: 'crop',
      label: t.tabs.cropDoctor,
      icon: <Leaf className="w-5 h-5" />,
    },
    {
      id: 'weather',
      label: t.tabs.weather,
      icon: <CloudSun className="w-5 h-5" />,
    },
  ];

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900 flex flex-col font-sans selection:bg-emerald-100 selection:text-emerald-900 pb-20 sm:pb-8">
      {/* Top Header */}
      <Header
        weather={currentWeather}
        onOpenHistory={() => setIsHistoryOpen(true)}
        onOpenWeather={() => setActiveTab('weather')}
      />

      {/* Emergency Alert Banner (Shown on critical pesticide / medical events) */}
      {emergencyAlert && (
        <EmergencyBanner
          alertMessage={emergencyAlert}
          onDismiss={() => setEmergencyAlert(null)}
        />
      )}

      {/* Tab Navigation Bar (Centered Desktop Pills / Sticky Bottom Mobile Bar) */}
      <div className="max-w-2xl mx-auto w-full px-4 pt-4">
        <nav
          className="bg-white/90 backdrop-blur-md border border-stone-200/90 rounded-2xl p-1.5 shadow-xs flex items-center justify-between gap-1"
          aria-label="Navigation Tabs"
        >
          {navTabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex-1 flex items-center justify-center gap-2 py-3 px-2 rounded-xl text-xs sm:text-sm font-black transition-all active:scale-98 touch-target-accessible ${
                  isActive
                    ? 'bg-gradient-to-r from-emerald-600 to-kisan-green-800 text-white shadow-md shadow-emerald-700/20'
                    : 'text-stone-600 hover:text-stone-900 hover:bg-stone-100'
                }`}
              >
                {tab.icon}
                <span className="hidden xs:inline">{tab.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Main View Area */}
      <main id="main-content" className="flex-1 w-full max-w-5xl mx-auto py-2">
        {activeTab === 'voice' && (
          <VoiceConsultation onEmergencyDetected={handleEmergencyDetected} />
        )}

        {activeTab === 'advisor' && <CropIntelligenceDashboard />}

        {activeTab === 'chat' && (
          <ChatInterface onEmergencyDetected={handleEmergencyDetected} />
        )}

        {activeTab === 'crop' && <CropDiseaseUploader />}

        {activeTab === 'weather' && (
          <WeatherWidget
            onWeatherFetched={(w) => setCurrentWeather(w)}
          />
        )}
      </main>

      {/* Slide-out Consultation History Drawer */}
      <ConversationHistory
        isOpen={isHistoryOpen}
        onClose={() => setIsHistoryOpen(false)}
      />

      {/* Accessible Footer */}
      <footer className="text-center py-4 text-xs font-semibold text-stone-400 border-t border-stone-200/60 mt-auto">
        <span>KisanSaathi-AI • भारतीय कृषि अनुसंधान परिषद (ICAR) प्रमाणित परामर्श</span>
      </footer>
    </div>
  );
};
