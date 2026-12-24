import React, { useEffect, useState } from 'react';
import { Camera, CloudSun, History as HistoryIcon, MessageCircle, Sprout } from 'lucide-react';
import { useLanguage } from './context/LanguageContext';
import { Ask } from './components/ask/Ask';
import { CropAdvisor } from './components/crops/CropAdvisor';
import { LeafCheck } from './components/leaf/LeafCheck';
import { SprayWeather } from './components/spray/SprayWeather';
import { History } from './components/history/History';
import { VoiceTest } from './components/voice/VoiceTest';

const TABS = [
  { id: 'ask', hi: 'सवाल पूछें', en: 'Ask', Icon: MessageCircle },
  { id: 'crops', hi: 'फसल चुनें', en: 'Crops', Icon: Sprout },
  { id: 'leaf', hi: 'पत्ती जांच', en: 'Leaf', Icon: Camera },
  { id: 'spray', hi: 'छिड़काव', en: 'Spray', Icon: CloudSun },
] as const;

const PAGES = [...TABS.map((t) => t.id), 'voice-test'] as string[];

function currentPage(): string {
  const page = window.location.hash.replace(/^#\/?/, '');
  return PAGES.includes(page) ? page : 'ask';
}

export const App: React.FC = () => {
  const { language, toggleLanguage, tr } = useLanguage();
  const [page, setPage] = useState(currentPage);
  const [historyOpen, setHistoryOpen] = useState(false);

  useEffect(() => {
    const onChange = () => {
      setPage(currentPage());
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);

  const tabs = (inHeader: boolean) =>
    TABS.map(({ id, hi, en, Icon }) => (
      <a
        key={id}
        href={`#/${id}`}
        aria-current={page === id ? 'page' : undefined}
        className={
          inHeader
            ? `flex min-h-[44px] items-center gap-2 rounded-lg px-3.5 text-base font-medium ${page === id ? 'bg-mustard text-ink' : 'text-white hover:bg-white/10'}`
            : `flex min-h-[60px] flex-col items-center justify-center gap-0.5 border-t-[3px] text-[13px] font-medium leading-tight ${page === id ? 'border-leaf text-leaf' : 'border-transparent text-muted'}`
        }
      >
        <Icon className={inHeader ? 'h-5 w-5' : 'h-6 w-6'} aria-hidden="true" />
        {tr(hi, en)}
      </a>
    ));

  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-white focus:p-3" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>
        {tr('सीधे मुख्य हिस्से पर जाएं', 'Skip to the main part')}
      </a>
      <header className="sticky top-0 z-30 bg-leaf text-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-4">
          <a href="#/ask" className="flex items-center gap-2.5 whitespace-nowrap text-xl font-bold">
            <img src="/favicon.svg" alt="" className="h-9 w-9 rounded-md" />
            {tr('किसान साथी', 'KisanSaathi')}
          </a>
          <nav aria-label={tr('मुख्य', 'Main')} className="hidden gap-1 md:flex">{tabs(true)}</nav>
          <div className="flex items-center gap-1">
            <button type="button" id="history-button" onClick={() => setHistoryOpen(true)} aria-label={tr('पुराने सवाल', 'Past questions')} className="grid h-12 w-12 place-items-center rounded-lg hover:bg-white/10">
              <HistoryIcon className="h-5 w-5" aria-hidden="true" />
            </button>
            <button type="button" id="language" onClick={toggleLanguage} lang={language === 'hi' ? 'en' : 'hi'} className="min-h-[44px] rounded-lg border border-white/40 px-3.5 font-medium hover:bg-white/10">
              {language === 'hi' ? 'English' : 'हिन्दी'}
            </button>
          </div>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 pb-28 pt-5 outline-none md:pb-10 md:pt-8">
        {page === 'ask' && <Ask />}
        {page === 'crops' && <CropAdvisor />}
        {page === 'leaf' && <LeafCheck />}
        {page === 'spray' && <SprayWeather />}
        {page === 'voice-test' && <VoiceTest />}
      </main>

      <nav aria-label={tr('मुख्य', 'Main')} className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
        {tabs(false)}
      </nav>

      {historyOpen && <History onClose={() => setHistoryOpen(false)} />}
    </div>
  );
};
