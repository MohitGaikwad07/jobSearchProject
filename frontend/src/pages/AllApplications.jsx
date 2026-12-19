import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Briefcase,
  CalendarClock,
  Eye,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import EmailPreviewPanel from '../components/EmailPreviewPanel';
import ConfirmDialog from '../components/ConfirmDialog';

const STATUS_OPTIONS = ['all', 'Pending Approval', 'Sent', 'Draft', 'Failed', 'Follow-up Due', 'Replied', 'Cancelled'];

export default function AllApplications() {
  const { addToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const [applications, setApplications] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [gmailAccounts, setGmailAccounts] = useState([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const [selectedApp, setSelectedApp] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [apps, r, g] = await Promise.all([
        api.listApplications({ search, roleCategory: roleFilter, status: statusFilter }),
        api.getResumes(),
        api.getGmailAccounts(),
      ]);
      setApplications(apps);
      setResumes(r);
      setGmailAccounts(g);

      const openId = searchParams.get('id');
      if (openId) {
        const match = apps.find((a) => String(a.id) === String(openId));
        if (match) setSelectedApp(match);
      }
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [search, roleFilter, statusFilter, addToast, searchParams]);

  useEffect(() => {
    const timer = setTimeout(loadData, 200);
    return () => clearTimeout(timer);
  }, [loadData]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteApplication(deleteTarget.id);
      addToast('Application deleted.', 'info');
      setDeleteTarget(null);
      if (selectedApp?.id === deleteTarget.id) setSelectedApp(null);
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleSuggestFollowUp = async (appId) => {
    try {
      await api.suggestFollowUp(appId);
      addToast('Follow-up draft prepared for review.', 'success');
      const refreshed = await api.getApplication(appId);
      setSelectedApp(refreshed);
      loadData();
    } catch (err) {
      addToast(err.message, 'warning');
    }
  };

  const closeModal = () => {
    setSelectedApp(null);
    if (searchParams.get('id')) {
      searchParams.delete('id');
      setSearchParams(searchParams);
    }
  };

  return (
    <div className="space-y-5">
      {/* Filters Bar */}
      <div className="card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            className="input pl-9 py-2"
            placeholder="Search by company, job title, or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <select
          className="input w-auto py-2"
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
        >
          <option value="all">All Tracks</option>
          <option value="ai">AI / ML Roles</option>
          <option value="software">Software Developer</option>
        </select>

        <select
          className="input w-auto py-2"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          {STATUS_OPTIONS.map((st) => (
            <option key={st} value={st}>
              {st === 'all' ? 'All Statuses' : st}
            </option>
          ))}
        </select>
      </div>

      {/* Applications Table */}
      <div className="card overflow-hidden">
        {loading ? (
          <div className="p-10 text-center text-sm text-slate-400">Loading applications...</div>
        ) : !applications.length ? (
          <EmptyState
            icon={Briefcase}
            title="No matching applications"
            description="Adjust your filters or analyze a new job opening to get started."
            action={
              <Link to="/new" className="btn-primary text-xs">
                <Plus className="w-4 h-4" /> New Application
              </Link>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50/70 dark:bg-slate-800/40 text-xs text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3 font-medium">Company & Role</th>
                  <th className="px-5 py-3 font-medium">Resume</th>
                  <th className="px-5 py-3 font-medium">Recipient</th>
                  <th className="px-5 py-3 font-medium">Scores</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Date</th>
                  <th className="px-5 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {applications.map((app) => (
                  <tr
                    key={app.id}
                    className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-slate-900 dark:text-white flex items-center gap-2">
                        {app.job_title || 'Untitled Position'}
                        {app.duplicate_warning && (
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-800">
                            Duplicate
                          </span>
                        )}
                      </p>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        {app.company_name || 'Unknown Company'}
                      </p>
                    </td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`text-xs font-medium px-2 py-0.5 rounded-md whitespace-nowrap ${
                          app.role_category === 'ai'
                            ? 'bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300'
                            : 'bg-sky-50 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300'
                        }`}
                      >
                        {app.role_category === 'ai' ? 'AI Resume' : 'Software Resume'}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300">
                      {app.recipient_email || <span className="text-amber-500">Missing</span>}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                      AI {app.ai_resume_score ?? 0}% · SW {app.software_resume_score ?? 0}%
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={app.application_status} />
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-400 whitespace-nowrap">
                      {new Date(app.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => setSelectedApp(app)}
                          className="p-1.5 rounded-lg text-slate-500 hover:text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-500/10"
                          title="View / Edit / Send"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        {app.application_status === 'Sent' && (
                          <button
                            onClick={() => handleSuggestFollowUp(app.id)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-violet-600 hover:bg-violet-50 dark:hover:bg-violet-500/10"
                            title="Draft follow-up email"
                          >
                            <CalendarClock className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          onClick={() => setDeleteTarget(app)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/10"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Detail / Review Modal */}
      {selectedApp && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm overflow-y-auto p-4 sm:p-6">
          <div className="max-w-5xl mx-auto bg-slate-50 dark:bg-slate-950 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-elevated overflow-hidden">
            <div className="sticky top-0 z-10 px-6 py-4 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Application #{selectedApp.id} — {selectedApp.company_name || 'Company'}
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {selectedApp.job_title || 'Role'} · Created {new Date(selectedApp.created_at).toLocaleString()}
                </p>
              </div>
              <button
                onClick={closeModal}
                className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                aria-label="Close modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 space-y-5">
              <EmailPreviewPanel
                application={selectedApp}
                resumes={resumes}
                gmailAccounts={gmailAccounts}
                onUpdated={(updated) => {
                  setSelectedApp(updated);
                  loadData();
                }}
                onCancelled={() => {
                  closeModal();
                  loadData();
                }}
              />

              {selectedApp.follow_ups?.length > 0 && (
                <div className="card p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Follow-up Drafts & History
                  </h3>
                  {selectedApp.follow_ups.map((f) => (
                    <div
                      key={f.id}
                      className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1.5"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-slate-800 dark:text-slate-200">
                          Attempt #{f.attempt_number}: {f.subject}
                        </span>
                        <span className="px-2 py-0.5 rounded bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300">
                          {f.status}
                        </span>
                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-xs text-slate-600 dark:text-slate-400">
                        {f.body_text}
                      </pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Application"
        message={`Delete the application record for "${deleteTarget?.job_title || 'Untitled'}" at "${deleteTarget?.company_name || 'Unknown'}"?`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
