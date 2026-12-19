import React, { useRef, useState } from 'react';
import { CheckCircle2, Download, FileText, Trash2, UploadCloud, Loader2 } from 'lucide-react';
import { api } from '../api/client';

function formatBytes(bytes) {
  if (!bytes) return '0 KB';
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ResumeDropzone({
  title,
  subtitle,
  resumeType,
  resume,
  onUpload,
  onDelete,
  uploading,
  compact = false,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFile = (file) => {
    if (!file) return;
    onUpload(resumeType, file);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        const file = e.dataTransfer.files?.[0];
        handleFile(file);
      }}
      className={`card p-5 transition-all ${
        dragging ? 'border-brand-500 ring-2 ring-brand-500/20' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-3 mb-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <FileText className={`w-4 h-4 ${resumeType === 'ai' ? 'text-violet-500' : 'text-sky-500'}`} />
            {title}
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{subtitle}</p>
        </div>
        {resume ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60">
            <CheckCircle2 className="w-3 h-3" /> Uploaded
          </span>
        ) : (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60">
            Missing
          </span>
        )}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0]);
          e.target.value = '';
        }}
      />

      {resume ? (
        <div className="space-y-3">
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200/70 dark:border-slate-700/70">
            <p className="text-sm font-medium text-slate-900 dark:text-white truncate">{resume.filename}</p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              {formatBytes(resume.file_size_bytes)} · {resume.page_count} page{resume.page_count > 1 ? 's' : ''} ·{' '}
              {resume.parsed_metadata?.word_count || 0} words extracted
            </p>
            {!compact && resume.parsed_metadata?.skills?.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2.5">
                {resume.parsed_metadata.skills.slice(0, 10).map((sk) => (
                  <span
                    key={sk}
                    className="px-2 py-0.5 rounded-md text-[11px] bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
                  >
                    {sk}
                  </span>
                ))}
                {resume.parsed_metadata.skills.length > 10 && (
                  <span className="text-[11px] text-slate-400 self-center">
                    +{resume.parsed_metadata.skills.length - 10} more
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => inputRef.current?.click()}
              disabled={uploading}
              className="btn-secondary py-1.5 px-3 text-xs"
            >
              {uploading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <UploadCloud className="w-3.5 h-3.5" />}
              Replace PDF
            </button>
            <a
              href={api.getResumeDownloadUrl(resume.id)}
              className="btn-secondary py-1.5 px-3 text-xs"
              target="_blank"
              rel="noreferrer"
            >
              <Download className="w-3.5 h-3.5" />
              Download
            </a>
            {onDelete && (
              <button
                onClick={() => onDelete(resume)}
                className="ml-auto p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                title="Delete resume"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      ) : (
        <button
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="w-full py-7 px-4 rounded-xl border-2 border-dashed border-slate-200 dark:border-slate-700 hover:border-brand-400 dark:hover:border-brand-500 bg-slate-50/60 dark:bg-slate-800/30 flex flex-col items-center justify-center gap-2 text-center transition-colors"
        >
          {uploading ? (
            <Loader2 className="w-6 h-6 text-brand-500 animate-spin" />
          ) : (
            <UploadCloud className="w-6 h-6 text-slate-400" />
          )}
          <span className="text-sm font-medium text-slate-700 dark:text-slate-200">
            {uploading ? 'Parsing PDF...' : 'Click to upload or drag & drop PDF'}
          </span>
          <span className="text-xs text-slate-400">PDF only · Max 10 MB</span>
        </button>
      )}
    </div>
  );
}
