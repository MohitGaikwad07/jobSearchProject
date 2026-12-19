import React, { useCallback, useEffect, useState } from 'react';
import { FileText } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import ResumeDropzone from '../components/ResumeDropzone';
import ConfirmDialog from '../components/ConfirmDialog';

export default function ResumeManager({ onRefreshStatus }) {
  const { addToast } = useToast();
  const [resumes, setResumes] = useState([]);
  const [uploadingType, setUploadingType] = useState(null);
  const [previewResume, setPreviewResume] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadResumes = useCallback(async () => {
    try {
      const data = await api.getResumes();
      setResumes(data);
    } catch (err) {
      addToast(err.message, 'error');
    }
  }, [addToast]);

  useEffect(() => {
    loadResumes();
  }, [loadResumes]);

  const handleUpload = async (type, file) => {
    setUploadingType(type);
    try {
      await api.uploadResume(type, file);
      addToast(`${type === 'ai' ? 'AI / ML' : 'Software Developer'} resume parsed and saved securely.`, 'success');
      await loadResumes();
      onRefreshStatus?.();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setUploadingType(null);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteResume(deleteTarget.id);
      addToast(`Deleted ${deleteTarget.filename}.`, 'info');
      setDeleteTarget(null);
      if (previewResume?.id === deleteTarget.id) setPreviewResume(null);
      await loadResumes();
      onRefreshStatus?.();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const aiResume = resumes.find((r) => r.resume_type === 'ai');
  const swResume = resumes.find((r) => r.resume_type === 'software');

  return (
    <div className="space-y-6">
      <div className="card p-5 bg-slate-50/60 dark:bg-slate-900/60">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Upload Once, Reuse Everywhere</h2>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          JobPilot AI uses PyMuPDF to extract your actual skills, education, and projects. Your resumes are the primary source of truth — AI never fabricates experience.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <ResumeDropzone
          title="AI / Machine Learning Resume"
          subtitle="Best for AI Engineer, ML, GenAI, LLM, RAG, NLP, Data Scientist, and AI Agent roles."
          resumeType="ai"
          resume={aiResume}
          onUpload={handleUpload}
          onDelete={(r) => setDeleteTarget(r)}
          uploading={uploadingType === 'ai'}
        />
        <ResumeDropzone
          title="Software Developer Resume"
          subtitle="Best for Software Developer, Java, Python, Django, Frontend, Backend, and Full Stack roles."
          resumeType="software"
          resume={swResume}
          onUpload={handleUpload}
          onDelete={(r) => setDeleteTarget(r)}
          uploading={uploadingType === 'software'}
        />
      </div>

      {/* Extracted Content Viewer */}
      {resumes.length > 0 && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <FileText className="w-4 h-4 text-brand-500" />
              Extracted Resume Content Preview
            </h3>
            <div className="flex gap-2">
              {resumes.map((r) => (
                <button
                  key={r.id}
                  onClick={() => setPreviewResume(r)}
                  className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                    (previewResume?.id || resumes[0].id) === r.id
                      ? 'bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  {r.label}
                </button>
              ))}
            </div>
          </div>

          {(() => {
            const active = previewResume || resumes[0];
            return (
              <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-5">
                <div className="space-y-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                      Detected Skills ({active.parsed_metadata?.skills?.length || 0})
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {(active.parsed_metadata?.skills || []).map((sk) => (
                        <span
                          key={sk}
                          className="px-2 py-0.5 rounded-md text-xs bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                        >
                          {sk}
                        </span>
                      ))}
                    </div>
                  </div>
                  {active.parsed_metadata?.projects?.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                        Detected Projects
                      </p>
                      <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300 list-disc pl-4">
                        {active.parsed_metadata.projects.map((p, i) => (
                          <li key={i}>{p}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
                <div className="lg:col-span-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                    Raw Extracted Text
                  </p>
                  <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap font-mono text-xs text-slate-700 dark:text-slate-300 bg-slate-50 dark:bg-slate-950 p-4 rounded-xl border border-slate-200 dark:border-slate-800 leading-relaxed">
                    {active.extracted_text || 'No selectable text was found in this PDF.'}
                  </pre>
                </div>
              </div>
            );
          })()}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Resume"
        message={`Are you sure you want to delete "${deleteTarget?.filename}"? Future applications will not be able to attach it until you upload a replacement.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
