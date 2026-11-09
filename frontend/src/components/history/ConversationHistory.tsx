import React, { useEffect, useState } from 'react';
import { X, History, User, Calendar, MessageSquare, ChevronRight, Phone, MapPin } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { getHistory } from '../../services/api';
import { ConversationSummary } from '../../types/api';
import { formatDate } from '../../utils/formatters';

interface ConversationHistoryProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ConversationHistory: React.FC<ConversationHistoryProps> = ({ isOpen, onClose }) => {
  const { language, t } = useLanguage();
  const { farmerId, profile } = useFarmer();

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [selectedConv, setSelectedConv] = useState<ConversationSummary | null>(null);

  useEffect(() => {
    if (isOpen) {
      loadHistory();
    }
  }, [isOpen, farmerId]);

  const loadHistory = async () => {
    setIsLoading(true);
    try {
      const data = await getHistory(farmerId, 20, 0);
      setConversations(data.conversations || []);
    } catch (err) {
      console.warn('Could not load history:', err);
      setConversations([]);
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden select-none">
      {/* Backdrop */}
      <div
        onClick={onClose}
        className="absolute inset-0 bg-black/40 backdrop-blur-xs transition-opacity"
      />

      {/* Slide-out Drawer Panel */}
      <div className="absolute inset-y-0 right-0 max-w-full flex pl-10">
        <div className="w-screen max-w-md bg-stone-50 border-l border-stone-200 shadow-2xl flex flex-col">
          {/* Drawer Header */}
          <div className="px-5 py-4 bg-white border-b border-stone-200 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <History className="w-5 h-5 text-emerald-700" />
              <h3 className="font-extrabold text-stone-900 text-base">
                {t.history.title}
              </h3>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-xl text-stone-500 hover:text-stone-900 hover:bg-stone-100 transition-colors"
              aria-label={t.common.close}
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Drawer Content */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {/* Farmer Profile Card */}
            <div className="bg-white border border-stone-200 rounded-3xl p-4 shadow-xs">
              <div className="flex items-center gap-3 mb-3">
                <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-800 flex items-center justify-center font-bold text-lg">
                  <User className="w-6 h-6" />
                </div>
                <div>
                  <h4 className="font-bold text-stone-900 text-sm">
                    {profile.name}
                  </h4>
                  <p className="text-xs text-stone-500 flex items-center gap-1 mt-0.5">
                    <Phone className="w-3 h-3 text-stone-400" />
                    {profile.phone_number}
                  </p>
                </div>
              </div>

              <div className="pt-2 border-t border-stone-100 text-xs text-stone-600 space-y-1">
                <div className="flex items-center gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-emerald-600" />
                  <span>
                    {profile.district}, {profile.state}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 flex-wrap pt-1">
                  <span className="font-semibold text-stone-700">
                    {language === 'hi' ? 'प्रमुख फसलें:' : 'Crops:'}
                  </span>
                  {profile.crops.map((c, i) => (
                    <span
                      key={i}
                      className="px-2 py-0.5 rounded-lg bg-emerald-50 text-emerald-800 text-[10px] font-bold"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            {/* Conversation List / Detail View */}
            {selectedConv ? (
              /* Detail View of Selected Conversation */
              <div className="bg-white border border-stone-200 rounded-3xl p-4 shadow-xs space-y-3">
                <div className="flex items-center justify-between border-b border-stone-100 pb-2">
                  <button
                    onClick={() => setSelectedConv(null)}
                    className="text-xs font-bold text-emerald-700 hover:underline"
                  >
                    ← {language === 'hi' ? 'सभी सत्र देखें' : 'Back to Sessions'}
                  </button>
                  <span className="text-[11px] text-stone-400">
                    {formatDate(selectedConv.created_at, language)}
                  </span>
                </div>

                <h4 className="font-bold text-stone-900 text-sm">
                  {selectedConv.title || 'कृषि परामर्श सत्र'}
                </h4>

                <div className="space-y-3 pt-2 max-h-96 overflow-y-auto">
                  {selectedConv.messages.map((m, idx) => (
                    <div
                      key={idx}
                      className={`p-3 rounded-2xl text-xs leading-relaxed ${
                        m.role === 'user'
                          ? 'bg-emerald-50 text-emerald-950 ml-4 font-medium'
                          : 'bg-stone-50 border border-stone-200/60 text-stone-900 mr-4 font-normal'
                      }`}
                    >
                      <div className="font-bold text-[10px] text-stone-500 mb-1">
                        {m.role === 'user'
                          ? language === 'hi'
                            ? 'किसान (आप):'
                            : 'Farmer (You):'
                          : language === 'hi'
                          ? 'किसान साथी:'
                          : 'KisanSaathi:'}
                      </div>
                      <div>{m.content || m.query || m.reply}</div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              /* List of Previous Sessions */
              <div className="space-y-2">
                <span className="text-xs font-bold text-stone-600 px-1 block">
                  {language === 'hi' ? 'पिछले परामर्श सत्र' : 'Past Consultations'} (
                  {conversations.length})
                </span>

                {isLoading ? (
                  <div className="p-8 text-center text-xs text-stone-400">
                    {t.common.loading}
                  </div>
                ) : conversations.length === 0 ? (
                  <div className="bg-white border border-stone-200 rounded-3xl p-8 text-center text-stone-500 text-xs">
                    <p>{t.history.noHistory}</p>
                  </div>
                ) : (
                  conversations.map((conv) => (
                    <button
                      key={conv.id || conv.conversation_id}
                      onClick={() => setSelectedConv(conv)}
                      className="w-full text-left bg-white border border-stone-200 hover:border-emerald-500 hover:bg-emerald-50/30 rounded-2xl p-3.5 transition-all shadow-xs flex items-center justify-between group active:scale-99"
                    >
                      <div className="flex items-start gap-3 flex-1 min-w-0 pr-2">
                        <div className="w-8 h-8 rounded-xl bg-stone-100 group-hover:bg-emerald-100 text-stone-600 group-hover:text-emerald-700 flex items-center justify-center shrink-0 mt-0.5 transition-colors">
                          <MessageSquare className="w-4 h-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <h5 className="font-bold text-stone-900 text-xs truncate">
                            {conv.title || 'कृषि प्रश्नोत्तर सत्र'}
                          </h5>
                          <div className="flex items-center gap-2 text-[11px] text-stone-500 mt-1">
                            <span className="flex items-center gap-1">
                              <Calendar className="w-3 h-3 text-stone-400" />
                              {formatDate(conv.created_at, language)}
                            </span>
                            <span>•</span>
                            <span>
                              {conv.messages ? conv.messages.length : 0} {language === 'hi' ? 'संदेश' : 'msgs'}
                            </span>
                          </div>
                        </div>
                      </div>

                      <ChevronRight className="w-4 h-4 text-stone-400 group-hover:text-emerald-600 transition-colors shrink-0" />
                    </button>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
