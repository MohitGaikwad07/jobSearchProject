import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Clock,
  Code2,
  Mail,
  Plus,
  Send,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import ResumeDropzone from '../components/ResumeDropzone';
import EmptyState from '../components/EmptyState';

export default function Dashboard({ configStatus, onRefreshStatus }) {
  const { addToast } = useToast();
  const [stats, setStats] = useState(null);
  const [resumes, setResumes] = useState([]);
  const [gmailAccounts, setGmailAccounts] = useState([]);
  const [uploadingType, setUploadingType] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [s, r, g] = await Promise.all([
        api.getDashboardStats(),
        api.getResumes(),
        api.getGmailAccounts(),
      ]);
      setStats(s);
      setResumes(r);
      setGmailAccounts(g);
    } catch (err) {
      addToast(`Failed to load dashboard: ${err.message}`, 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleUpload = async (type, file) => {
    setUploadingType(type);
    try {
      await api.uploadResume(type, file);
      addToast(`${type === 'ai' ? 'AI / ML' : 'Software Developer'} resume uploaded and parsed.`, 'success');
      await loadData();
      onRefreshStatus?.();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setUploadingType(null);
    }
  };

  const handleConnectGmail = async () => {
    try {
      const { authorization_url } = await api.getGmailOAuthUrl();
      window.location.href = authorization_url;
    } catch (err) {
      addToast(err.message, 'warning', 6000);
    }
  };

  const aiResume = resumes.find((r) => r.resume_type === 'ai');
  const swResume = resumes.find((r) => r.resume_type === 'software');
  const gmailConnected = gmailAccounts.length > 0;
  const setupComplete = gmailConnected && aiResume && swResume;

  return (
    <div className="space-y-6">
      {/* Simple 2-step initial configuration banner */}
      {!setupComplete && (
        <div className="card p-6 bg-gradient-to-br from-brand-50/70 via-white to-slate-50 dark:from-brand-950/30 dark:via-slate-900 dark:to-slate-900 border-brand-200/70 dark:border-brand-800/40">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                Quick Setup — Just 2 Steps
              </h2>
              <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 mt-0.5">
                Connect your Gmail once and upload both resumes to unlock automated job applications.
              </p>
            </div>
            <Link to="/new" className="btn-secondary text-xs">
              Skip to New Application <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {/* Step 1: Connect Gmail */}
            <div className="card p-5 flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-2 mb-3">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                      <Mail className="w-4 h-4 text-brand-500" />
                      1. Connect Gmail
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                      Secure OAuth 2.0 (minimum send scope only)
                    </p>
                  </div>
                  {gmailConnected ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60">
                      <CheckCircle2 className="w-3 h-3" /> Ready
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60">
                      Pending
                    </span>
                  )}
                </div>

                {gmailConnected ? (
                  <p className="text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3 border border-slate-200/70 dark:border-slate-700/70">
                    Connected as <strong>{gmailAccounts[0].email_address}</strong>
                  </p>
                ) : (
                  <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
                    {configStatus?.gmail_oauth_configured
                      ? 'Click below to sign in with Google and authorize sending application emails.'
                      : 'Google OAuth credentials are not yet configured in .env. See Gmail Settings for setup instructions.'}
                  </p>
                )}
              </div>

              <div className="flex gap-2 mt-4">
                {configStatus?.gmail_oauth_configured && !gmailConnected ? (
                  <button onClick={handleConnectGmail} className="btn-primary w-full text-xs">
                    <Mail className="w-3.5 h-3.5" /> Connect Gmail
                  </button>
                ) : (
                  <Link to="/gmail" className="btn-secondary w-full text-xs">
                    {gmailConnected ? 'Manage Gmail Accounts' : 'Open Gmail Setup Guide'}
                  </Link>
                )}
              </div>
            </div>

            {/* Step 2a: AI Resume */}
            <ResumeDropzone
              title="2A. AI / ML Resume"
              subtitle="AI, ML, GenAI, LLM, RAG, NLP roles"
              resumeType="ai"
              resume={aiResume}
              onUpload={handleUpload}
              uploading={uploadingType === 'ai'}
              compact
            />

            {/* Step 2b: Software Resume */}
            <ResumeDropzone
              title="2B. Software Dev Resume"
              subtitle="Java, Python, Django, React, Full Stack"
              resumeType="software"
              resume={swResume}
              onUpload={handleUpload}
              uploading={uploadingType === 'software'}
              compact
            />
          </div>
        </div>
      )}

      {/* KPI Statistics */}
      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard label="Total Applications" value={stats?.total_applications} icon={Briefcase} accent="brand" />
        <StatCard label="Emails Sent" value={stats?.emails_sent} icon={Send} accent="emerald" />
        <StatCard label="Pending Approval" value={stats?.pending_approval} icon={Clock} accent="amber" />
        <StatCard label="Failed" value={stats?.failed_applications} icon={AlertCircle} accent="rose" />
        <StatCard label="AI Roles" value={stats?.ai_applications} icon={Sparkles} accent="violet" />
        <StatCard label="Software Roles" value={stats?.software_applications} icon={Code2} accent="sky" />
      </div>

      {/* Recent Applications Table */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Applications</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Latest processed openings and sending status</p>
          </div>
          <Link to="/applications" className="text-xs font-medium text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1">
            View all <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-slate-400">Loading applications...</div>
        ) : !stats?.recent_applications?.length ? (
          <EmptyState
            icon={Upload}
            title="No job applications yet"
            description="Paste a job description, upload screenshots, or drop a job URL on the New Application page."
            action={
              <Link to="/new" className="btn-primary text-xs">
                <Plus className="w-4 h-4" /> Analyze Your First Job
              </Link>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50/70 dark:bg-slate-800/40 text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3 font-medium">Company & Role</th>
                  <th className="px-5 py-3 font-medium">Track</th>
                  <th className="px-5 py-3 font-medium">Recipient</th>
                  <th className="px-5 py-3 font-medium">Match Scores</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium text-right">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {stats.recent_applications.map((app) => (
                  <tr
                    key={app.id}
                    className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="px-5 py-3.5">
                      <Link to={`/applications?id=${app.id}`} className="block group">
                        <p className="font-medium text-slate-900 dark:text-white group-hover:text-brand-600 dark:group-hover:text-brand-400">
                          {app.job_title || 'Untitled Role'}
                        </p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">{app.company_name || 'Unknown Company'}</p>
                      </Link>
                    </td>
                    <td className="px-5 py-3.5">
                      <span className={`text-xs font-medium px-2 py-0.5 rounded-md ${
                        app.role_category === 'ai'
                          ? 'bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300'
                          : 'bg-sky-50 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300'
                      }`}>
                        {app.role_category === 'ai' ? 'AI / ML' : 'Software'}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300">
                      {app.recipient_email || <span className="text-amber-500">Needs email</span>}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                      AI {app.ai_resume_score ?? 0}% · SW {app.software_resume_score ?? 0}%
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={app.application_status} />
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-400 text-right whitespace-nowrap">
                      {new Date(app.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
