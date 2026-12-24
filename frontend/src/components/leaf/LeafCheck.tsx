import React, { useEffect, useRef, useState } from 'react';
import { Camera, ImagePlus, Loader2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { postCropDisease } from '../../services/api';
import { CropDiseaseResponse } from '../../types/api';

const CROPS: [string, string][] = [['गेहूं', 'Wheat'], ['धान', 'Rice'], ['सरसों', 'Mustard'], ['टमाटर', 'Tomato'], ['कपास', 'Cotton']];
const SEVERITY: Record<string, [string, string]> = { None: ['कोई नहीं', 'None'], Low: ['कम', 'Low'], Moderate: ['मध्यम', 'Medium'], High: ['ज़्यादा', 'High'], Severe: ['बहुत ज़्यादा', 'Severe'], Unknown: ['पता नहीं', 'Not known'] };
const MAX_BYTES = 10 * 1024 * 1024;

export const LeafCheck: React.FC = () => {
  const { tr } = useLanguage();
  const [photo, setPhoto] = useState<{ file: File; url: string } | null>(null);
  const [crop, setCrop] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CropDiseaseResponse | null>(null);
  const camera = useRef<HTMLInputElement | null>(null);
  const gallery = useRef<HTMLInputElement | null>(null);

  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo.url); }, [photo]);

  const pick = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setResult(null);
    setError(null);
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) return setError(tr('कृपया JPG, PNG या WebP फोटो चुनें।', 'Please choose a JPG, PNG or WebP photo.'));
    if (file.size > MAX_BYTES) return setError(tr('फोटो 10 MB से छोटी होनी चाहिए।', 'The photo must be under 10 MB.'));
    setPhoto({ file, url: URL.createObjectURL(file) });
  };

  const check = async () => {
    if (!photo) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await postCropDisease(photo.file, crop || undefined));
    } catch {
      setError(tr('जांच नहीं हो सकी। दोबारा कोशिश करें।', 'The check did not work. Try again.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl">
      <h1 className="text-[1.75rem] sm:text-4xl">{tr('पत्ती में क्या रोग है?', 'What is wrong with this leaf?')}</h1>
      <p className="mt-1.5 text-muted">{tr('दिन की रोशनी में, एक पत्ती की पास से साफ़ फोटो लें।', 'Take a clear photo of one leaf, close up, in daylight.')}</p>

      <div className="panel mt-6 p-4 sm:p-5">
        {photo && <img src={photo.url} alt={tr('चुनी गई पत्ती की फोटो', 'The leaf photo you chose')} className="mb-4 max-h-80 w-full rounded-lg bg-page object-contain" />}
        <div className="grid gap-3 sm:grid-cols-2">
          <button type="button" className={`btn min-h-[60px] text-lg ${photo ? 'btn-line' : 'btn-main'}`} onClick={() => camera.current?.click()}>
            <Camera className="h-6 w-6" aria-hidden="true" />
            {photo ? tr('दूसरी फोटो लें', 'Take another photo') : tr('फोटो लें', 'Take a photo')}
          </button>
          <button type="button" className="btn btn-line min-h-[60px] text-lg" onClick={() => gallery.current?.click()}>
            <ImagePlus className="h-6 w-6" aria-hidden="true" />
            {tr('गैलरी से चुनें', 'Choose from gallery')}
          </button>
        </div>
        <input ref={camera} type="file" accept="image/*" capture="environment" onChange={pick} hidden />
        <input ref={gallery} type="file" accept="image/jpeg,image/png,image/webp" onChange={pick} hidden />

        <fieldset className="mt-5">
          <legend className="field-label">{tr('कौन सी फसल है? (ज़रूरी नहीं)', 'Which crop is it? (optional)')}</legend>
          <div className="flex flex-wrap gap-2">
            {CROPS.map(([hi, en]) => (
              <button key={en} type="button" aria-pressed={crop === en} onClick={() => setCrop(crop === en ? '' : en)} className={`min-h-[48px] rounded-lg border px-4 font-medium ${crop === en ? 'border-leaf bg-leaf text-white' : 'border-line hover:border-leaf'}`}>
                {tr(hi, en)}
              </button>
            ))}
          </div>
        </fieldset>

        {photo && (
          <button type="button" id="check-leaf" className="btn btn-main mt-5 min-h-[56px] w-full text-lg" onClick={check} disabled={busy}>
            {busy && <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />}
            {busy ? tr('फोटो देख रहे हैं…', 'Looking at the photo…') : tr('रोग की जांच करें', 'Check this leaf')}
          </button>
        )}
      </div>

      {error && <p role="alert" className="mt-4 rounded-lg border border-danger bg-danger-soft px-4 py-3">{error}</p>}
      {result && <div className="mt-5" aria-live="polite">{result.is_mock ? <NotExamined /> : <Result result={result} />}</div>}
    </div>
  );
};

/** Without its image service the server returns a stock answer. A farmer must never see that as a diagnosis. */
const NotExamined: React.FC = () => {
  const { tr } = useLanguage();
  return (
    <div role="alert" id="not-examined" className="rounded-xl border border-mustard bg-mustard-soft p-5">
      <h2 className="text-xl">{tr('फोटो की जांच नहीं हुई', 'The photo was not checked')}</h2>
      <p className="mt-1">{tr('फोटो जांचने की सेवा इस सर्वर पर चालू नहीं है। अभी कोई दवा न डालें। पत्ती अपने कृषि विज्ञान केंद्र में दिखाएं या किसान कॉल सेंटर पर पूछें।', 'Photo checking is not working on this server. Do not spray anything yet. Show the leaf at your local KVK, or call the Kisan Call Centre.')}</p>
      <a href="tel:18001801551" className="btn btn-line mt-4">1800-180-1551</a>
    </div>
  );
};

const Result: React.FC<{ result: CropDiseaseResponse }> = ({ result }) => {
  const { tr } = useLanguage();
  const percent = Math.round(result.confidence * 100);
  const unsure = result.confidence < 0.7;
  return (
    <section className="panel p-5 sm:p-6">
      <p className="text-muted">{result.crop}</p>
      <h2 className="text-3xl">{result.disease}</h2>
      <p className="mt-1">
        {tr('असर', 'Severity')}: <strong>{tr(...(SEVERITY[result.severity] ?? [result.severity, result.severity]))}</strong>
        <span className="text-muted">. {tr('भरोसा', 'Confidence')} {percent}%</span>
      </p>
      {unsure && <p className="mt-3 rounded-lg bg-mustard-soft px-4 py-3 font-medium">{tr('यह पक्का नहीं है। दवा डालने से पहले किसी जानकार को पत्ती दिखाएं।', 'This is not certain. Show the leaf to an expert before using any chemical.')}</p>}
      <dl lang="hi" className="mt-5 space-y-4">
        <Part title={tr('पहले यह करें, बिना रसायन', 'First, without chemicals')} text={result.organic_control} />
        <Part title={tr('ज़रूरत हो तो दवा', 'If needed, a chemical')} text={result.chemical_control} />
        <Part title={tr('सुरक्षा', 'Stay safe')} text={result.safety_warning} />
      </dl>
      <p className="note mt-4">{tr('आधार', 'Based on')}: {result.cited_guideline}. {tr('यह AI का अनुमान है और गलत हो सकता है।', 'This is an AI estimate and can be wrong.')}</p>
    </section>
  );
};

const Part: React.FC<{ title: string; text: string }> = ({ title, text }) => (
  <div>
    <dt className="font-semibold">{title}</dt>
    <dd>{text}</dd>
  </div>
);
