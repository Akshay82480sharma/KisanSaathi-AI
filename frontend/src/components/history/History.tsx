import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, X } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useFarmer } from '../../context/FarmerContext';
import { getHistory } from '../../services/api';
import { ConversationSummary } from '../../types/api';
import { formatDate } from '../../utils/formatters';

export const History: React.FC<{ onClose: () => void }> = ({ onClose }) => {
  const { language, tr } = useLanguage();
  const { farmerId } = useFarmer();
  const dialog = useRef<HTMLDialogElement | null>(null);
  const [list, setList] = useState<ConversationSummary[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState<ConversationSummary | null>(null);

  useEffect(() => {
    const box = dialog.current;
    if (box && !box.open) box.showModal();
    getHistory(farmerId, 20, 0).then((data) => setList(data.conversations || [])).catch(() => setFailed(true));
  }, [farmerId]);

  return (
    <dialog ref={dialog} onClose={onClose} onClick={(e) => { if (e.target === dialog.current) dialog.current?.close(); }} aria-labelledby="history-title" className="m-0 ml-auto h-dvh max-h-none w-full max-w-md bg-page p-0 text-ink backdrop:bg-black/50">
      <div className="flex min-h-full flex-col">
        <div className="sticky top-0 flex h-16 items-center gap-2 border-b border-line bg-white px-3">
          {open && <button type="button" onClick={() => setOpen(null)} aria-label={tr('वापस', 'Back')} className="grid h-12 w-12 place-items-center rounded-lg hover:bg-leaf-soft"><ArrowLeft className="h-5 w-5" aria-hidden="true" /></button>}
          <h2 id="history-title" className="flex-1 px-1 text-xl">{tr('पुराने सवाल', 'Past questions')}</h2>
          <button type="button" onClick={() => dialog.current?.close()} aria-label={tr('बंद करें', 'Close')} className="grid h-12 w-12 place-items-center rounded-lg hover:bg-leaf-soft"><X className="h-5 w-5" aria-hidden="true" /></button>
        </div>
        <div className="flex-1 p-4">
          {failed && <p role="alert">{tr('पुराने सवाल नहीं आ सके।', 'Past questions did not load.')}</p>}
          {!failed && !list && <p className="text-muted">{tr('ला रहे हैं…', 'Loading…')}</p>}
          {list?.length === 0 && <p className="text-muted">{tr('आपने अभी कोई सवाल नहीं पूछा।', 'You have not asked anything yet.')}</p>}
          {!open && list && list.length > 0 && (
            <ul className="panel divide-y divide-line overflow-hidden">
              {list.map((item) => (
                <li key={item.id}>
                  <button type="button" onClick={() => setOpen(item)} className="w-full px-4 py-3 text-left hover:bg-leaf-soft">
                    <span className="line-clamp-2 font-medium">{item.title}</span>
                    <span className="note">{formatDate(item.created_at, language)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {open && (
            <ol className="space-y-4">
              {open.messages.map((message) => (
                <li key={message.id} className={message.role === 'user' ? 'text-lg font-semibold' : 'panel whitespace-pre-line p-4'}>{message.content}</li>
              ))}
            </ol>
          )}
        </div>
        <p className="note border-t border-line p-4">{tr('ये सवाल सिर्फ़ इसी फ़ोन पर दिखते हैं।', 'These questions show only on this device.')}</p>
      </div>
    </dialog>
  );
};
