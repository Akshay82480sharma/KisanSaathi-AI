import React, { useState, useRef } from 'react';
import {
  Camera,
  Upload,
  Sparkles,
  AlertTriangle,
  ShieldCheck,
  Leaf,
  FlaskConical,
  X,
  CheckCircle2,
  FileCheck2,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { postCropDisease } from '../../services/api';
import { CropDiseaseResponse } from '../../types/api';

export const CropDiseaseUploader: React.FC = () => {
  const { language, t } = useLanguage();

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [cropHint, setCropHint] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [assessment, setAssessment] = useState<CropDiseaseResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState<boolean>(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileSelect = (file: File) => {
    setErrorMessage(null);
    setAssessment(null);

    // Validate image format
    if (!file.type.startsWith('image/')) {
      setErrorMessage(
        language === 'hi'
          ? 'कृपया केवल वैध फोटो (JPEG, PNG) अपलोड करें।'
          : 'Please upload a valid image file (JPEG, PNG).'
      );
      return;
    }

    // Validate size (< 10MB)
    if (file.size > 10 * 1024 * 1024) {
      setErrorMessage(
        language === 'hi'
          ? 'फोटो का आकार 10MB से कम होना चाहिए।'
          : 'Image size must be less than 10MB.'
      );
      return;
    }

    setSelectedFile(file);
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
  };

  const handleClearImage = () => {
    setSelectedFile(null);
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      setPreviewUrl(null);
    }
    setAssessment(null);
    setErrorMessage(null);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleDiagnose = async () => {
    if (!selectedFile) return;

    setIsLoading(true);
    setErrorMessage(null);

    try {
      const result = await postCropDisease(selectedFile, cropHint || undefined);
      setAssessment(result);
    } catch (err: any) {
      console.error('Crop diagnosis failed:', err);
      setErrorMessage(
        err.message ||
          (language === 'hi'
            ? 'निदान करने में त्रुटि हुई। कृपया स्पष्ट फोटो पुनः अपलोड करें।'
            : 'Diagnosis failed. Please re-upload a clear leaf photograph.')
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto px-4 py-4 space-y-6">
      {/* Title & Guidance */}
      <div className="text-center">
        <h2 className="text-xl sm:text-2xl font-black text-stone-900 tracking-tight flex items-center justify-center gap-2">
          <Leaf className="w-6 h-6 text-emerald-600" />
          <span>{t.cropDoctor.title}</span>
        </h2>
        <p className="text-xs sm:text-sm text-stone-600 mt-1 max-w-md mx-auto">
          {t.cropDoctor.subtitle}
        </p>
      </div>

      {/* Crop Hint Selector Pills */}
      <div className="bg-white border border-stone-200/90 rounded-3xl p-4 shadow-xs">
        <label className="block text-xs font-bold text-stone-700 mb-2">
          {t.cropDoctor.cropHintLabel}
        </label>
        <div className="flex flex-wrap gap-2">
          {t.cropDoctor.cropHints.map((hint) => {
            const isSelected = cropHint === hint;
            return (
              <button
                key={hint}
                type="button"
                onClick={() => setCropHint(isSelected ? '' : hint)}
                className={`text-xs px-3 py-2 rounded-2xl font-bold transition-all active:scale-95 touch-target-accessible ${
                  isSelected
                    ? 'bg-emerald-600 text-white shadow-xs'
                    : 'bg-stone-100 hover:bg-stone-200 text-stone-700'
                }`}
              >
                {hint}
              </button>
            );
          })}
        </div>
      </div>

      {/* Upload & Drag-and-Drop Area */}
      {!previewUrl ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={handleDrop}
          className={`border-3 border-dashed rounded-3xl p-8 text-center transition-all ${
            isDragOver
              ? 'border-emerald-500 bg-emerald-50/50 scale-101'
              : 'border-stone-300 hover:border-emerald-400 bg-white'
          } shadow-sm`}
        >
          <div className="flex flex-col items-center justify-center">
            <div className="w-16 h-16 rounded-3xl bg-emerald-100 text-emerald-700 flex items-center justify-center mb-4">
              <Upload className="w-8 h-8" />
            </div>

            <p className="text-sm font-bold text-stone-800 mb-1">
              {t.cropDoctor.dragDrop}
            </p>
            <p className="text-xs text-stone-500 mb-6">
              PNG, JPG, WebP (अधिकतम 10MB)
            </p>

            {/* Hidden Inputs */}
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  handleFileSelect(e.target.files[0]);
                }
              }}
            />
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  handleFileSelect(e.target.files[0]);
                }
              }}
            />

            {/* Action Buttons: Camera & Gallery */}
            <div className="flex flex-wrap items-center justify-center gap-3 w-full">
              <button
                type="button"
                onClick={() => cameraInputRef.current?.click()}
                className="flex items-center gap-2 px-5 py-3 rounded-2xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs sm:text-sm shadow-md active:scale-95 transition-all touch-target-accessible"
              >
                <Camera className="w-5 h-5" />
                <span>{t.cropDoctor.takePhoto}</span>
              </button>

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex items-center gap-2 px-5 py-3 rounded-2xl bg-stone-100 hover:bg-stone-200 text-stone-800 font-bold text-xs sm:text-sm border border-stone-200 active:scale-95 transition-all touch-target-accessible"
              >
                <Upload className="w-5 h-5 text-stone-600" />
                <span>{t.cropDoctor.selectFromGallery}</span>
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* Image Preview & Action Container */
        <div className="bg-white border border-stone-200 rounded-3xl p-4 shadow-sm space-y-4">
          <div className="relative rounded-2xl overflow-hidden max-h-72 bg-stone-900 flex items-center justify-center">
            <img
              src={previewUrl}
              alt="Crop Leaf Preview"
              className="object-contain max-h-72 w-full"
            />
            <button
              onClick={handleClearImage}
              disabled={isLoading}
              className="absolute top-3 right-3 p-2 rounded-full bg-black/60 hover:bg-black/80 text-white transition-colors"
              aria-label="Remove image"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="flex items-center justify-between text-xs font-semibold text-stone-600 px-1">
            <span>{selectedFile?.name}</span>
            <span>
              {selectedFile ? `${(selectedFile.size / 1024).toFixed(0)} KB` : ''}
            </span>
          </div>

          <button
            onClick={handleDiagnose}
            disabled={isLoading}
            className="w-full py-3.5 px-4 rounded-2xl bg-gradient-to-r from-emerald-600 to-kisan-green-800 hover:brightness-105 text-white font-black text-sm sm:text-base shadow-lg shadow-emerald-700/20 flex items-center justify-center gap-2 active:scale-98 transition-all disabled:opacity-50 touch-target-accessible"
          >
            {isLoading ? (
              <>
                <Sparkles className="w-5 h-5 animate-spin" />
                <span>{t.cropDoctor.analyzing}</span>
              </>
            ) : (
              <>
                <ShieldCheck className="w-5 h-5" />
                <span>{t.cropDoctor.diagnoseButton}</span>
              </>
            )}
          </button>
        </div>
      )}

      {/* Error Message Alert */}
      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-2xl text-red-900 text-xs sm:text-sm flex items-start gap-2 animate-fadeIn">
          <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Structured Diagnostic Cards */}
      {assessment && (
        <div className="bg-white border-2 border-emerald-500/80 rounded-3xl p-5 sm:p-6 shadow-xl space-y-5 animate-fadeIn">
          {/* Header & Severity Badge */}
          <div className="flex items-start justify-between gap-3 border-b border-stone-100 pb-4">
            <div>
              <span className="text-xs font-bold text-emerald-800 uppercase tracking-wider block">
                {assessment.crop} • {assessment.pathogen_type || 'Disease'}
              </span>
              <h3 className="text-lg sm:text-xl font-black text-stone-900 mt-0.5">
                {assessment.disease}
              </h3>
              <p className="text-xs text-stone-500 italic mt-0.5">
                {assessment.pathogen}
              </p>
            </div>

            <div className="flex flex-col items-end gap-1.5">
              <span
                className={`px-3 py-1 rounded-full text-xs font-extrabold uppercase tracking-wide ${
                  assessment.severity === 'Low' || assessment.severity === 'None'
                    ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                    : assessment.severity === 'Moderate'
                    ? 'bg-amber-100 text-amber-800 border border-amber-300'
                    : 'bg-rose-100 text-rose-800 border border-rose-300'
                }`}
              >
                {t.cropDoctor.severity}: {assessment.severity}
              </span>
              <span className="text-[11px] font-bold text-stone-500">
                {t.cropDoctor.confidence}: {Math.round((assessment.confidence || 0.95) * 100)}%
              </span>
            </div>
          </div>

          {/* Organic / Biological Control Recommendation */}
          <div className="bg-emerald-50/70 border border-emerald-200 rounded-2xl p-4 text-xs sm:text-sm">
            <h4 className="font-extrabold text-emerald-900 flex items-center gap-1.5 mb-1.5 text-xs sm:text-sm">
              <Leaf className="w-4 h-4 text-emerald-700" />
              <span>{t.cropDoctor.organicControl}</span>
            </h4>
            <p className="text-emerald-950 leading-relaxed font-normal">
              {assessment.organic_control}
            </p>
          </div>

          {/* Chemical Control (CIBRC Approved) */}
          <div className="bg-amber-50/80 border border-amber-200 rounded-2xl p-4 text-xs sm:text-sm">
            <h4 className="font-extrabold text-amber-900 flex items-center gap-1.5 mb-1.5 text-xs sm:text-sm">
              <FlaskConical className="w-4 h-4 text-amber-700" />
              <span>{t.cropDoctor.chemicalControl}</span>
            </h4>
            <p className="text-amber-950 leading-relaxed font-normal">
              {assessment.chemical_control}
            </p>
          </div>

          {/* Safety & PPE Warnings */}
          <div className="bg-rose-50 border border-rose-200 rounded-2xl p-4 text-xs sm:text-sm">
            <h4 className="font-extrabold text-rose-900 flex items-center gap-1.5 mb-1.5 text-xs sm:text-sm">
              <AlertTriangle className="w-4 h-4 text-rose-700" />
              <span>{t.cropDoctor.safetyWarning}</span>
            </h4>
            <p className="text-rose-950 leading-relaxed font-normal mb-2">
              {assessment.safety_warning}
            </p>
            <div className="text-[11px] text-rose-800 font-semibold bg-rose-100/70 p-2 rounded-xl border border-rose-200 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{t.cropDoctor.ppeAlert}</span>
            </div>
          </div>

          {/* Cited ICAR Research Manual Guideline */}
          {assessment.cited_guideline && (
            <div className="pt-2 text-xs text-stone-600 flex items-start gap-2 border-t border-stone-100">
              <FileCheck2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold text-stone-800 block">
                  {t.cropDoctor.citedManual}:
                </span>
                <span className="text-stone-700">{assessment.cited_guideline}</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
