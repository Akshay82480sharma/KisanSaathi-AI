import React from 'react';
import { Phone } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export const Emergency: React.FC = () => {
  const { t } = useLanguage();
  const e = t.emergency;
  return (
    <section role="alert" id="emergency" className="rounded-xl bg-danger p-5 text-white">
      <h2 className="text-2xl">{e.title}</h2>
      <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
        <a href={`tel:${e.ambulanceNumber}`} className="btn min-h-[60px] bg-white text-lg text-danger">
          <Phone className="h-5 w-5 shrink-0" aria-hidden="true" />
          {e.call108}
        </a>
        <a href={`tel:${e.kccNumber}`} className="btn min-h-[60px] border border-white/60">
          {e.callKcc}
        </a>
      </div>
      <p className="mt-4 font-medium">{e.warningText}</p>
      <ol className="mt-2 list-decimal space-y-1.5 pl-6">
        <li>{e.firstAidStep1}</li>
        <li>{e.firstAidStep2}</li>
        <li>{e.firstAidStep3}</li>
      </ol>
    </section>
  );
};
