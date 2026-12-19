import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileText,
  Globe,
  Loader2,
  Mail,
  Paperclip,
  RefreshCw,
  Send,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import StatusBadge from './StatusBadge';
import AgentTimeline from './AgentTimeline';
import ConfirmDialog from './ConfirmDialog';

export default function EmailPreviewPanel({
  application,
  resumes = [],
  gmailAccounts = [],
  onUpdated,
  onCancelled,
  warnings = [],
}) {
  const { addToast } = useToast();
  const draft = application?.latest_draft;

  const [editing, setEditing] = useState(false);
  const [viewMode, setViewMode] = useState('html'); // html | text
  const [subject, setSubject] = useState(draft?.subject || '');
  const [bodyText, setBodyText] = useState(draft?.body_text || '');
  const [recipientEmail, setRecipientEmail] = useState(application?.recipient_email || '');
  const [senderEmail, setSenderEmail] = useState(
    application?.sender_email || gmailAccounts.find((g) => g.is_default)?.email_address || gmailAccounts[0]?.email_address || ''
  );
  const [saving, setSaving] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [sending, setSending] = useState(false);
  const [confirmSendOpen, setConfirmSendOpen] = useState(false);
  const [allowDup, setAllowDup] = useState(false);

  useEffect(() => {
    setSubject(application?.latest_draft?.subject || '');
    setBodyText(application?.latest_draft?.body_text || '');
    setRecipientEmail(application?.recipient_email || '');
    if (application?.sender_email) {
      setSenderEmail(application.sender_email);
    } else if (gmailAccounts.length) {
      const def = gmailAccounts.find((g) => g.is_default) || gmailAccounts[0];
      setSenderEmail(def.email_address);
    }
  }, [application, gmailAccounts]);

  if (!application) return null;

  const isSent = application.application_status === 'Sent';
  const quality = draft?.quality_checks || {};
  const verification = application.recipient_verification || {};
  const candidates = application.recipient_candidates || [];
  const aiScore = application.ai_resume_score ?? 0;
  const swScore = application.software_resume_score ?? 0;

  const handleSaveDraft = async () => {
    setSaving(true);
    try {
      const updated = await api.updateDraft(application.id, {
        subject,
        body_text: bodyText,
        recipient_email: recipientEmail,
        sender_email: senderEmail,
      });
      onUpdated?.(updated);
      setEditing(false);
      addToast('Draft and recipient saved.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleSwitchResume = async (resumeId) => {
    if (Number(resumeId) === Number(application.selected_resume_id)) return;
    setSwitching(true);
    try {
      const updated = await api.switchResume(application.id, Number(resumeId), true);
      onUpdated?.(updated);
      addToast('Switched resume and regenerated personalized email.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSwitching(false);
    }
  };

  const handleRegenerate = async () => {
    setRegenerating(true);
    try {
      const updated = await api.regenerateEmail(application.id);
      onUpdated?.(updated);
      addToast('Email regenerated with quality checks.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setRegenerating(false);
    }
  };

  const handleCancel = async () => {
    try {
      const updated = await api.cancelApplication(application.id);
      onUpdated?.(updated);
      onCancelled?.(updated);
      addToast('Application cancelled.', 'info');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleApproveAndSend = async () => {
    setSending(true);
    try {
      const senderAcc = gmailAccounts.find((g) => g.email_address === senderEmail);
      const res = await api.approveAndSend(application.id, {
        explicit_approval: true,
        sender_account_id: senderAcc?.id,
        sender_email: senderEmail || undefined,
        recipient_email: recipientEmail,
        subject,
        body_text: bodyText,
        resume_id: application.selected_resume_id,
        allow_duplicate: allowDup,
      });
      onUpdated?.(res.application);
      setConfirmSendOpen(false);
      addToast(`Email sent to ${res.recipient_email} (Message ID: ${res.gmail_message_id})`, 'success', 6000);
    } catch (err) {
      addToast(err.message, 'error', 6500);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Warnings / Portal-Only / Duplicate Banners */}
      {warnings.map((w, idx) => (
        <div
          key={idx}
          className="flex items-start gap-2.5 p-3.5 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-800/60 text-xs sm:text-sm text-amber-800 dark:text-amber-200"
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-500" />
          <span>{w}</span>
        </div>
      ))}

      {application.portal_only && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-sky-50 dark:bg-sky-500/10 border border-sky-200 dark:border-sky-800/60 text-sm text-sky-900 dark:text-sky-200">
          <Globe className="w-5 h-5 shrink-0 mt-0.5 text-sky-500" />
          <div>
            <p className="font-semibold">Online Portal Application Detected</p>
            <p className="text-xs mt-0.5 opacity-90">
              This posting asks candidates to apply through an online portal rather than email. Review carefully before sending an email.
            </p>
            {application.job_url && (
              <a
                href={application.job_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-medium underline mt-1.5"
              >
                Open Application Portal <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        </div>
      )}

      {application.duplicate_warning && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-800/60 text-sm text-rose-900 dark:text-rose-200">
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5 text-rose-500" />
          <div>
            <p className="font-semibold">Duplicate Application Warning</p>
            <p className="text-xs mt-0.5">
              You already have an application (#{application.duplicate_warning.existing_application_id}) for{' '}
              <strong>{application.duplicate_warning.company_name}</strong> —{' '}
              <strong>{application.duplicate_warning.job_title}</strong> ({application.duplicate_warning.status}).
            </p>
          </div>
        </div>
      )}

      {isSent && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-800/60 text-sm text-emerald-900 dark:text-emerald-200">
          <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5 text-emerald-500" />
          <div>
            <p className="font-semibold">Application Email Sent Successfully</p>
            <p className="text-xs mt-0.5">
              Sent to <strong>{application.recipient_email}</strong> from{' '}
              <strong>{application.sender_email}</strong>
              {draft?.gmail_message_id ? ` · Gmail ID: ${draft.gmail_message_id}` : ''}
            </p>
          </div>
        </div>
      )}

      {/* Top Metadata Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Job Summary */}
        <div className="card p-5 lg:col-span-2 space-y-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                  {application.job_title || 'Untitled Position'}
                </h2>
                <StatusBadge status={application.application_status} />
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-300 mt-0.5">
                {application.company_name || 'Company not identified'}
                {application.job_location ? ` · ${application.job_location}` : ''}
                {application.employment_type ? ` · ${application.employment_type}` : ''}
              </p>
            </div>
            {application.company_website && (
              <a
                href={application.company_website.startsWith('http') ? application.company_website : `https://${application.company_website}`}
                target="_blank"
                rel="noreferrer"
                className="btn-secondary py-1.5 px-3 text-xs shrink-0"
              >
                Website <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>

          {application.required_skills?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {application.required_skills.map((sk) => (
                <span
                  key={sk}
                  className="px-2 py-0.5 rounded-md text-xs bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                >
                  {sk}
                </span>
              ))}
            </div>
          )}

          {/* Recipient & Sender Controls */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
            <div>
              <label className="label flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5" />
                Recipient Email (Verified HR/Careers)
              </label>
              <input
                type="email"
                className="input"
                value={recipientEmail}
                onChange={(e) => setRecipientEmail(e.target.value)}
                disabled={isSent}
                placeholder="hr@company.com"
              />
              {candidates.length > 1 && !isSent && (
                <div className="flex flex-wrap gap-1.5 mt-1.5">
                  {candidates.slice(0, 4).map((c) => (
                    <button
                      key={c.email}
                      type="button"
                      onClick={() => setRecipientEmail(c.email)}
                      className={`text-[11px] px-2 py-0.5 rounded border transition-colors ${
                        recipientEmail === c.email
                          ? 'bg-brand-50 border-brand-300 text-brand-700 dark:bg-brand-500/20 dark:border-brand-700 dark:text-brand-300'
                          : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:border-brand-400'
                      }`}
                    >
                      {c.email} ({c.category})
                    </button>
                  ))}
                </div>
              )}
              {verification.summary && (
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1.5 leading-snug">
                  <ShieldCheck className="w-3 h-3 inline mr-1 text-emerald-500" />
                  {verification.summary}
                </p>
              )}
            </div>

            <div>
              <label className="label">Sender Gmail Account</label>
              {gmailAccounts.length > 0 ? (
                <select
                  className="input"
                  value={senderEmail}
                  onChange={(e) => setSenderEmail(e.target.value)}
                  disabled={isSent}
                >
                  {gmailAccounts.map((acc) => (
                    <option key={acc.id} value={acc.email_address}>
                      {acc.email_address} {acc.is_default ? '(Default)' : ''}
                    </option>
                  ))}
                </select>
              ) : (
                <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-800/60 text-xs text-amber-800 dark:text-amber-200">
                  No Gmail account connected yet. Connect one in Gmail Settings to send.
                </div>
              )}
              {application.uncertain_fields?.length > 0 && (
                <p className="text-[11px] text-amber-600 dark:text-amber-400 mt-1.5">
                  Uncertain fields: {application.uncertain_fields.join(', ')}
                </p>
              )}
            </div>
          </div>
        </div>

        {/* Resume Match Comparison Card */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <FileText className="w-4 h-4 text-brand-500" />
              Resume Selection
            </h3>
            {application.needs_resume_confirmation && (
              <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-800/60">
                Close Score
              </span>
            )}
          </div>

          <div className="space-y-3">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-medium text-slate-700 dark:text-slate-300">AI / ML Resume</span>
                <span className="font-semibold text-violet-600 dark:text-violet-400">{aiScore}%</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-violet-500 transition-all duration-500"
                  style={{ width: `${Math.min(100, Math.max(0, aiScore))}%` }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-medium text-slate-700 dark:text-slate-300">Software Dev Resume</span>
                <span className="font-semibold text-sky-600 dark:text-sky-400">{swScore}%</span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-sky-500 transition-all duration-500"
                  style={{ width: `${Math.min(100, Math.max(0, swScore))}%` }}
                />
              </div>
            </div>
          </div>

          <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
            {application.selection_reason}
          </p>

          <div>
            <label className="label">Selected Attachment (switch anytime)</label>
            <select
              className="input text-xs py-2"
              value={application.selected_resume_id || ''}
              onChange={(e) => handleSwitchResume(e.target.value)}
              disabled={switching || isSent || !resumes.length}
            >
              {!resumes.length && <option value="">No resumes uploaded</option>}
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label} — {r.filename}
                </option>
              ))}
            </select>
            {switching && (
              <p className="text-[11px] text-brand-600 dark:text-brand-400 mt-1 flex items-center gap-1">
                <Loader2 className="w-3 h-3 animate-spin" /> Rewriting email for switched resume...
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Email Preview & Editor Card */}
      <div className="card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 bg-slate-50/70 dark:bg-slate-800/40">
          <div className="flex items-center gap-3">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Email Preview</h3>
            {quality.score !== undefined && (
              <span
                className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                  quality.passed
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-800/60'
                    : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-800/60'
                }`}
              >
                Quality {quality.score}% · {quality.word_count || 0} words
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!editing && (
              <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 bg-white dark:bg-slate-900">
                <button
                  onClick={() => setViewMode('html')}
                  className={`px-2.5 py-1 rounded-md text-xs font-medium ${
                    viewMode === 'html' ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white' : 'text-slate-500'
                  }`}
                >
                  HTML
                </button>
                <button
                  onClick={() => setViewMode('text')}
                  className={`px-2.5 py-1 rounded-md text-xs font-medium ${
                    viewMode === 'text' ? 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-white' : 'text-slate-500'
                  }`}
                >
                  Plain Text
                </button>
              </div>
            )}

            {!isSent && (
              <>
                <button
                  onClick={handleRegenerate}
                  disabled={regenerating}
                  className="btn-secondary py-1.5 px-3 text-xs"
                >
                  {regenerating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                  Regenerate
                </button>
                <button
                  onClick={() => setEditing((v) => !v)}
                  className="btn-secondary py-1.5 px-3 text-xs"
                >
                  {editing ? 'Preview Mode' : 'Edit Email'}
                </button>
              </>
            )}
          </div>
        </div>

        <div className="p-5 space-y-4">
          {editing ? (
            <>
              <div>
                <label className="label">Email Subject</label>
                <input
                  className="input font-medium"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                />
              </div>
              <div>
                <label className="label">Email Body (signature & clickable links auto-enforced)</label>
                <textarea
                  rows={12}
                  className="input font-sans leading-relaxed"
                  value={bodyText}
                  onChange={(e) => setBodyText(e.target.value)}
                />
              </div>
              <div className="flex justify-end gap-2">
                <button onClick={() => setEditing(false)} className="btn-secondary text-xs">
                  Cancel
                </button>
                <button onClick={handleSaveDraft} disabled={saving} className="btn-primary text-xs">
                  {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
                  Save Changes
                </button>
              </div>
            </>
          ) : (
            <>
              <div className="text-sm space-y-1.5 pb-3 border-b border-slate-100 dark:border-slate-800">
                <p>
                  <span className="text-slate-400 mr-2">Subject:</span>
                  <span className="font-semibold text-slate-900 dark:text-white">{subject}</span>
                </p>
                <p className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <Paperclip className="w-3.5 h-3.5" />
                  Attachment:{' '}
                  <span className="font-medium text-slate-700 dark:text-slate-200">
                    {application.selected_resume_filename || 'No resume attached — upload in Resume Manager'}
                  </span>
                </p>
              </div>

              {viewMode === 'html' && draft?.body_html ? (
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 p-2 overflow-hidden">
                  <iframe
                    title="Email HTML Preview"
                    srcDoc={draft.body_html}
                    sandbox="allow-popups allow-popups-to-escape-sandbox"
                    className="w-full h-[380px] bg-white rounded-lg border-0"
                  />
                </div>
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-sm text-slate-700 dark:text-slate-200 leading-relaxed bg-slate-50 dark:bg-slate-950 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
                  {bodyText}
                </pre>
              )}
            </>
          )}

          {/* Quality Check Badges */}
          {quality.checks && (
            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              {Object.entries(quality.checks).map(([key, ok]) => (
                <span
                  key={key}
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] ${
                    ok
                      ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300'
                      : 'bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300'
                  }`}
                >
                  {ok ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                  {key.replace(/_/g, ' ')}
                </span>
              ))}
            </div>
          )}

          {/* Action Bar */}
          {!isSent && application.application_status !== 'Cancelled' && (
            <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-slate-100 dark:border-slate-800">
              <button onClick={handleCancel} className="btn-secondary text-rose-600 dark:text-rose-400">
                Cancel Application
              </button>

              <div className="flex flex-wrap items-center gap-2.5">
                {!editing && (
                  <button onClick={handleSaveDraft} disabled={saving} className="btn-secondary">
                    {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                    Save Recipient / Draft
                  </button>
                )}
                <button
                  onClick={() => {
                    if (!recipientEmail || !recipientEmail.includes('@')) {
                      addToast('Please enter a verified recipient email address before sending.', 'warning');
                      return;
                    }
                    if (!gmailAccounts.length) {
                      addToast('Connect your Gmail account in Gmail Settings before sending.', 'warning');
                      return;
                    }
                    if (!application.selected_resume_id) {
                      addToast('Upload a resume in Resume Manager before sending.', 'warning');
                      return;
                    }
                    setConfirmSendOpen(true);
                  }}
                  disabled={sending}
                  className="btn-primary"
                >
                  <Send className="w-4 h-4" />
                  Approve & Send Email
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      <AgentTimeline trace={application.agent_trace} />

      <ConfirmDialog
        open={confirmSendOpen}
        title="Approve & Send via Gmail"
        message={
          `Send "${subject}" to ${recipientEmail} from ${senderEmail} with attachment "${application.selected_resume_filename || 'resume.pdf'}"?` +
          (application.duplicate_warning?.already_sent ? ' WARNING: A duplicate application was already sent.' : '')
        }
        confirmLabel="Yes, Send Now"
        loading={sending}
        onConfirm={handleApproveAndSend}
        onCancel={() => setConfirmSendOpen(false)}
      />
    </div>
  );
}
