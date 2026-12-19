import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  FileText,
  Image as ImageIcon,
  Link as LinkIcon,
  Loader2,
  RotateCcw,
  Sparkles,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import EmailPreviewPanel from '../components/EmailPreviewPanel';

const PIPELINE_STEPS = [
  'Agent 1: Processing pasted text, screenshots & URLs...',
  'Agent 2: Extracting structured company & job requirements...',
  'Agent 3: Analyzing both resumes & computing match scores...',
  'Agent 4: Researching & verifying HR / recruitment email...',
  'Agent 5: Writing personalized email & running quality checks...',
];

export default function NewApplication({ onRefreshStatus }) {
  const { addToast } = useToast();
  const fileInputRef = useRef(null);

  const [pastedText, setPastedText] = useState('');
  const [urlsText, setUrlsText] = useState('');
  const [screenshots, setScreenshots] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [activeStepIdx, setActiveStepIdx] = useState(0);

  const [resultApp, setResultApp] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [gmailAccounts, setGmailAccounts] = useState([]);

  const loadRefs = useCallback(async () => {
    try {
      const [r, g] = await Promise.all([api.getResumes(), api.getGmailAccounts()]);
      setResumes(r);
      setGmailAccounts(g);
    } catch {
      // handled silently on initial load
    }
  }, []);

  useEffect(() => {
    loadRefs();
  }, [loadRefs]);

  useEffect(() => {
    if (!analyzing) return;
    setActiveStepIdx(0);
    const interval = setInterval(() => {
      setActiveStepIdx((i) => (i < PIPELINE_STEPS.length - 1 ? i + 1 : i));
    }, 1800);
    return () => clearInterval(interval);
  }, [analyzing]);

  const handleAddScreenshots = (files) => {
    const allowed = ['image/png', 'image/jpeg', 'image/jpg', 'image/webp'];
    const valid = Array.from(files || []).filter((f) => {
      if (!allowed.includes(f.type) && !/\.(png|jpe?g|webp)$/i.test(f.name)) {
        addToast(`Unsupported image skipped: ${f.name}`, 'warning');
        return false;
      }
      return true;
    });
    setScreenshots((prev) => [...prev, ...valid].slice(0, 8));
  };

  const removeScreenshot = (idx) => {
    setScreenshots((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleAnalyze = async (e) => {
    e?.preventDefault();
    if (!pastedText.trim() && !urlsText.trim() && !screenshots.length) {
      addToast('Add job text, at least one screenshot, or a job URL to analyze.', 'warning');
      return;
    }
    setAnalyzing(true);
    setWarnings([]);
    try {
      const res = await api.analyzeApplication({
        pastedText,
        urlsText,
        screenshots,
      });
      setResultApp(res.application);
      setWarnings(res.warnings || []);
      addToast('Analysis complete! Review your personalized email draft below.', 'success');
      onRefreshStatus?.();
    } catch (err) {
      addToast(err.message, 'error', 7000);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleReset = () => {
    setResultApp(null);
    setWarnings([]);
    setPastedText('');
    setUrlsText('');
    setScreenshots([]);
  };

  if (resultApp) {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Review & Approve Application
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Nothing is ever sent until you click Approve & Send Email and confirm.
            </p>
          </div>
          <button onClick={handleReset} className="btn-secondary text-xs">
            <RotateCcw className="w-3.5 h-3.5" /> Analyze Another Job
          </button>
        </div>

        <EmailPreviewPanel
          application={resultApp}
          resumes={resumes}
          gmailAccounts={gmailAccounts}
          warnings={warnings}
          onUpdated={(updated) => setResultApp(updated)}
          onCancelled={() => handleReset()}
        />
      </div>
    );
  }

  return (
    <form onSubmit={handleAnalyze} className="space-y-6">
      <div className="card p-5 bg-gradient-to-r from-brand-50/70 via-white to-violet-50/50 dark:from-brand-950/30 dark:via-slate-900 dark:to-violet-950/20 border-brand-200/60 dark:border-brand-800/40 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            Provide Job Information in Any Way — Or Combine All Three
          </h2>
          <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
            Paste messy text from LinkedIn/Naukri/ChatGPT, upload multiple screenshots, or add career page URLs. Our 5-agent LangGraph pipeline extracts, scores both resumes, verifies HR email, and drafts your email.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {resumes.length > 0 ? (
            resumes.map((r) => (
              <span
                key={r.id}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-500/15 border border-emerald-200 dark:border-emerald-800/60 text-emerald-700 dark:text-emerald-300 font-medium"
                title={r.filename}
              >
                ✓ {r.resume_type === 'ai' ? 'AI Resume' : 'Software Resume'}: {r.filename}
              </span>
            ))
          ) : (
            <span className="px-2.5 py-1 rounded-md bg-amber-50 dark:bg-amber-500/15 border border-amber-200 dark:border-amber-800/60 text-amber-700 dark:text-amber-300">
              No resumes uploaded yet (0/2)
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* A. Paste Text */}
        <div className="card p-5 lg:col-span-2 flex flex-col">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-8 h-8 rounded-lg bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-300 flex items-center justify-center">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">A. Paste Job Text</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                LinkedIn, Naukri, Indeed, ChatGPT, Claude, emails, or unstructured posts
              </p>
            </div>
          </div>

          <textarea
            rows={12}
            className="input flex-1 resize-y leading-relaxed"
            placeholder={
              'Paste the entire job post here — no formatting needed.\n\nExample:\nCompany: Acme AI Labs\nRole: Generative AI Engineer\nSkills: Python, LangChain, RAG, LLMs, FastAPI\nSend resumes to: careers@acmeai.com\nLocation: Bengaluru (Hybrid)'
            }
            value={pastedText}
            onChange={(e) => setPastedText(e.target.value)}
            disabled={analyzing}
          />
          <p className="text-[11px] text-slate-400 mt-2">
            Untrusted text is isolated automatically with prompt-injection defenses.
          </p>
        </div>

        {/* B. Screenshots + C. URLs */}
        <div className="space-y-5">
          {/* B. Upload Screenshots */}
          <div className="card p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-8 h-8 rounded-lg bg-violet-50 dark:bg-violet-500/15 text-violet-600 dark:text-violet-300 flex items-center justify-center">
                <ImageIcon className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">B. Upload Screenshots</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">PNG, JPG, JPEG, WEBP (up to 8)</p>
              </div>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
              multiple
              className="hidden"
              onChange={(e) => {
                handleAddScreenshots(e.target.files);
                e.target.value = '';
              }}
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={analyzing}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleAddScreenshots(e.dataTransfer.files);
              }}
              className="w-full py-6 px-3 rounded-xl border-2 border-dashed border-slate-200 dark:border-slate-700 hover:border-brand-400 dark:hover:border-brand-500 bg-slate-50/50 dark:bg-slate-800/30 flex flex-col items-center gap-1.5 text-center transition-colors"
            >
              <Upload className="w-5 h-5 text-slate-400" />
              <span className="text-xs font-medium text-slate-700 dark:text-slate-200">
                Drop screenshots or click to browse
              </span>
              <span className="text-[11px] text-slate-400">Multiple screenshots are combined</span>
            </button>

            {screenshots.length > 0 && (
              <div className="mt-3 grid grid-cols-2 gap-2">
                {screenshots.map((file, idx) => (
                  <div
                    key={`${file.name}-${idx}`}
                    className="relative group rounded-lg border border-slate-200 dark:border-slate-700 overflow-hidden bg-slate-100 dark:bg-slate-800 p-2 flex items-center gap-2"
                  >
                    <ImageIcon className="w-4 h-4 text-violet-500 shrink-0" />
                    <span className="text-[11px] truncate text-slate-700 dark:text-slate-200 flex-1">
                      {file.name}
                    </span>
                    <button
                      type="button"
                      onClick={() => removeScreenshot(idx)}
                      className="text-slate-400 hover:text-rose-500"
                      aria-label="Remove screenshot"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* C. Paste Job URL */}
          <div className="card p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-8 h-8 rounded-lg bg-sky-50 dark:bg-sky-500/15 text-sky-600 dark:text-sky-300 flex items-center justify-center">
                <LinkIcon className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">C. Paste Job URL(s)</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">One public URL per line</p>
              </div>
            </div>

            <textarea
              rows={4}
              className="input text-xs font-mono leading-relaxed"
              placeholder={'https://company.com/careers/ai-engineer\nhttps://company.com/contact'}
              value={urlsText}
              onChange={(e) => setUrlsText(e.target.value)}
              disabled={analyzing}
            />
            <p className="text-[11px] text-slate-400 mt-2">
              Uses Playwright & BeautifulSoup on public pages only. Never bypasses logins or CAPTCHAs.
            </p>
          </div>
        </div>
      </div>

      {/* Analyzing Live Progress Banner */}
      {analyzing && (
        <div className="card p-5 border-brand-200 dark:border-brand-800/60 bg-brand-50/40 dark:bg-brand-950/20">
          <div className="flex items-center gap-3 mb-3">
            <Loader2 className="w-5 h-5 text-brand-600 dark:text-brand-400 animate-spin" />
            <p className="text-sm font-semibold text-slate-900 dark:text-white">
              Running LangGraph Multi-Agent Pipeline...
            </p>
          </div>
          <div className="space-y-1.5 pl-8">
            {PIPELINE_STEPS.map((label, idx) => (
              <p
                key={label}
                className={`text-xs transition-opacity ${
                  idx === activeStepIdx
                    ? 'text-brand-700 dark:text-brand-300 font-medium animate-pulse-subtle'
                    : idx < activeStepIdx
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-slate-400'
                }`}
              >
                {idx < activeStepIdx ? '✓ ' : idx === activeStepIdx ? '→ ' : '○ '}
                {label}
              </p>
            ))}
          </div>
        </div>
      )}

      {/* Primary Action */}
      <div className="flex items-center justify-end gap-3">
        <button
          type="button"
          onClick={handleReset}
          disabled={analyzing}
          className="btn-secondary"
        >
          Clear Inputs
        </button>
        <button type="submit" disabled={analyzing} className="btn-primary px-6 py-3 text-sm">
          {analyzing ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Analyzing with AI Agents...
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              Analyze Job with AI
            </>
          )}
        </button>
      </div>
    </form>
  );
}
