import React, { useState, useRef, useEffect } from 'react';
import { Send, User, Bot, Star, AlertTriangle, Sparkles, MessageCircleQuestion } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { SourceCard } from '../common/SourceCard';
import { postTextChat, postFeedback } from '../../services/api';
import { CitedSource } from '../../types/api';

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  citedSources?: CitedSource[];
  safetyAlert?: string | null;
  weatherAdvisory?: string | null;
  ratingSubmitted?: boolean;
}

interface ChatInterfaceProps {
  onEmergencyDetected?: (alert: string) => void;
}

export const ChatInterface: React.FC<ChatInterfaceProps> = ({ onEmergencyDetected }) => {
  const { language, t } = useLanguage();
  const { farmerId, location } = useFarmer();

  const [inputQuery, setInputQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [feedbackRatings, setFeedbackRatings] = useState<Record<string, number>>({});
  const [feedbackSubmitted, setFeedbackSubmitted] = useState<Record<string, boolean>>({});

  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async (queryText?: string) => {
    const textToSend = (queryText || inputQuery).trim();
    if (!textToSend || isLoading) return;

    setInputQuery('');
    const userMsgId = `user-${Date.now()}`;
    const newMessages: ChatMessage[] = [
      ...messages,
      {
        id: userMsgId,
        role: 'user',
        content: textToSend,
        timestamp: new Date().toISOString(),
      },
    ];
    setMessages(newMessages);
    setIsLoading(true);

    try {
      const response = await postTextChat({
        query: textToSend,
        farmer_id: farmerId,
        conversation_id: conversationId,
        latitude: location.latitude,
        longitude: location.longitude,
      });

      setConversationId(response.conversation_id);

      // Check for emergency escalation
      if (response.safety_alert && response.safety_alert.includes('CRITICAL_MEDICAL_EMERGENCY')) {
        if (onEmergencyDetected) {
          onEmergencyDetected(response.safety_alert);
        }
      }

      const assistantMsgId = `asst-${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        {
          id: assistantMsgId,
          role: 'assistant',
          content: response.reply,
          timestamp: new Date().toISOString(),
          citedSources: response.cited_sources,
          safetyAlert: response.safety_alert,
          weatherAdvisory: response.weather_advisory,
        },
      ]);
    } catch (err: any) {
      console.error('Text chat error:', err);
      const errorMsgId = `err-${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        {
          id: errorMsgId,
          role: 'assistant',
          content:
            language === 'hi'
              ? 'क्षमा करें, आपके अनुरोध को पूरा करने में समस्या आई। कृपया पुनः प्रयास करें।'
              : 'Sorry, could not process your query at this moment. Please retry.',
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRating = async (msgId: string, rating: number) => {
    setFeedbackRatings((prev) => ({ ...prev, [msgId]: rating }));
    setFeedbackSubmitted((prev) => ({ ...prev, [msgId]: true }));

    if (conversationId) {
      try {
        await postFeedback({
          conversation_id: conversationId,
          rating,
          message_id: msgId,
          comment: `Rating: ${rating} stars`,
        });
      } catch (err) {
        console.warn('Feedback submit error:', err);
      }
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] max-w-3xl mx-auto px-4 py-2">
      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto space-y-4 pr-1 py-2">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center py-10 px-4">
            <div className="w-16 h-16 rounded-3xl bg-emerald-100 text-emerald-800 flex items-center justify-center mb-4 shadow-sm">
              <Sparkles className="w-8 h-8" />
            </div>
            <h3 className="font-bold text-stone-800 text-base sm:text-lg mb-1">
              {language === 'hi' ? 'नमस्ते किसान भाई!' : 'Welcome Farmer!'}
            </h3>
            <p className="text-xs sm:text-sm text-stone-500 max-w-sm mb-6">
              {t.chat.noMessages}
            </p>

            {/* Quick Suggestion Chips */}
            <div className="w-full max-w-md text-left">
              <span className="text-xs font-bold text-stone-600 block mb-2 flex items-center gap-1.5">
                <MessageCircleQuestion className="w-4 h-4 text-emerald-600" />
                {t.chat.quickPromptsTitle}
              </span>
              <div className="flex flex-col gap-2">
                {t.chat.quickPrompts.map((prompt, i) => (
                  <button
                    key={i}
                    onClick={() => handleSendMessage(prompt)}
                    className="text-left text-xs sm:text-sm p-3 rounded-2xl bg-white border border-stone-200 hover:border-emerald-500 hover:bg-emerald-50/50 text-stone-800 font-medium transition-all shadow-xs active:scale-99"
                  >
                    "{prompt}"
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex items-start gap-3 ${
                msg.role === 'user' ? 'justify-end' : 'justify-start'
              }`}
            >
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-2xl bg-emerald-700 text-white flex items-center justify-center shrink-0 mt-1 shadow-sm">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div
                className={`max-w-[85%] sm:max-w-[75%] rounded-3xl p-4 shadow-sm ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-emerald-600 to-kisan-green-800 text-white rounded-tr-xs'
                    : 'bg-white border border-stone-200/90 text-stone-900 rounded-tl-xs'
                }`}
              >
                {/* Safety Alert Box */}
                {msg.safetyAlert && (
                  <div className="mb-3 p-3 bg-red-50 border border-red-300 rounded-2xl text-red-900 text-xs font-semibold flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                    <span>{msg.safetyAlert}</span>
                  </div>
                )}

                {/* Weather Advisory Badge */}
                {msg.weatherAdvisory && (
                  <div className="mb-2 p-2 bg-amber-50 border border-amber-200 rounded-xl text-amber-900 text-[11px] font-semibold">
                    {msg.weatherAdvisory}
                  </div>
                )}

                {/* Message Body */}
                <div className="text-xs sm:text-sm whitespace-pre-line leading-relaxed font-normal">
                  {msg.content}
                </div>

                {/* Cited Sources Card */}
                {msg.citedSources && msg.citedSources.length > 0 && (
                  <SourceCard sources={msg.citedSources} language={language} />
                )}

                {/* 1-5 Star Inline Feedback Rating Widget for Assistant Messages */}
                {msg.role === 'assistant' && (
                  <div className="mt-3 pt-2.5 border-t border-stone-100 flex items-center justify-between gap-2 flex-wrap">
                    <span className="text-[11px] text-stone-500 font-medium">
                      {feedbackSubmitted[msg.id]
                        ? t.chat.feedbackThanks
                        : t.chat.feedbackPrompt}
                    </span>

                    <div className="flex items-center gap-1">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          onClick={() => handleRating(msg.id, star)}
                          disabled={feedbackSubmitted[msg.id]}
                          className={`p-1 rounded-md transition-colors ${
                            (feedbackRatings[msg.id] || 0) >= star
                              ? 'text-amber-500'
                              : 'text-stone-300 hover:text-amber-400'
                          }`}
                          aria-label={`${star} star`}
                        >
                          <Star
                            className={`w-4 h-4 ${
                              (feedbackRatings[msg.id] || 0) >= star
                                ? 'fill-amber-500'
                                : 'fill-none'
                            }`}
                          />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-2xl bg-stone-300 text-stone-700 flex items-center justify-center shrink-0 mt-1 shadow-sm">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))
        )}

        {isLoading && (
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-2xl bg-emerald-700 text-white flex items-center justify-center shrink-0">
              <Bot className="w-4 h-4" />
            </div>
            <div className="bg-white border border-stone-200 rounded-3xl p-3.5 shadow-xs flex items-center gap-2 text-xs font-semibold text-stone-500">
              <div className="flex gap-1">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-bounce" />
                <span
                  className="w-2 h-2 rounded-full bg-emerald-500 animate-bounce"
                  style={{ animationDelay: '0.2s' }}
                />
                <span
                  className="w-2 h-2 rounded-full bg-emerald-500 animate-bounce"
                  style={{ animationDelay: '0.4s' }}
                />
              </div>
              <span>{language === 'hi' ? 'उत्तर तैयार हो रहा है...' : 'Thinking...'}</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Box Bar */}
      <div className="pt-2">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSendMessage();
          }}
          className="flex items-center gap-2 bg-white border border-stone-300 focus-within:border-emerald-600 rounded-3xl p-1.5 shadow-md transition-all"
        >
          <input
            type="text"
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
            placeholder={t.chat.placeholder}
            disabled={isLoading}
            className="flex-1 px-4 py-2.5 text-xs sm:text-sm text-stone-900 bg-transparent focus:outline-none"
          />

          <button
            type="submit"
            disabled={!inputQuery.trim() || isLoading}
            className="w-11 h-11 rounded-2xl bg-emerald-600 hover:bg-emerald-700 disabled:bg-stone-200 text-white disabled:text-stone-400 flex items-center justify-center shrink-0 active:scale-95 transition-all shadow-sm"
            aria-label={t.chat.send}
          >
            <Send className="w-5 h-5 ml-0.5" />
          </button>
        </form>
      </div>
    </div>
  );
};
