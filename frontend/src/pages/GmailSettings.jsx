import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, ExternalLink, Mail, ShieldCheck, Star, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';
import ConfirmDialog from '../components/ConfirmDialog';

export default function GmailSettings({ onRefreshStatus }) {
  const { addToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [disconnectTarget, setDisconnectTarget] = useState(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getGmailStatus();
      setStatus(data);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    const connected = searchParams.get('connected');
    const error = searchParams.get('error');
    if (connected) {
      addToast(`Connected Gmail account: ${connected}`, 'success');
      setSearchParams({});
      loadStatus();
      onRefreshStatus?.();
    } else if (error) {
      addToast(`Gmail connection error: ${error}`, 'error', 7000);
      setSearchParams({});
    }
  }, [searchParams, setSearchParams, addToast, loadStatus, onRefreshStatus]);

  const handleConnect = async () => {
    try {
      const { authorization_url } = await api.getGmailOAuthUrl();
      window.location.href = authorization_url;
    } catch (err) {
      addToast(err.message, 'warning', 7000);
    }
  };

  const handleSetDefault = async (id) => {
    try {
      await api.setDefaultGmail(id);
      addToast('Updated default sender Gmail account.', 'success');
      loadStatus();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleDisconnect = async () => {
    if (!disconnectTarget) return;
    try {
      await api.disconnectGmail(disconnectTarget.id);
      addToast(`Disconnected ${disconnectTarget.email_address}.`, 'info');
      setDisconnectTarget(null);
      loadStatus();
      onRefreshStatus?.();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      {/* OAuth Status & Connect Card */}
      <div className="card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <Mail className="w-5 h-5 text-brand-500" />
              Connected Gmail Accounts
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
              Uses official Google OAuth 2.0 with minimum required permission (<code className="text-xs">gmail.send</code>). Passwords are never requested or stored.
            </p>
          </div>
          <button
            onClick={handleConnect}
            className="btn-primary"
            disabled={!status?.oauth_configured}
          >
            <Mail className="w-4 h-4" />
            Connect Gmail Account
          </button>
        </div>

        {!status?.oauth_configured && !loading && (
          <div className="mt-5 flex items-start gap-3 p-4 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-800/60 text-sm text-amber-900 dark:text-amber-200">
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5 text-amber-500" />
            <div className="space-y-1">
              <p className="font-semibold">Google OAuth Credentials Not Configured</p>
              <p className="text-xs leading-relaxed">
                Add <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> to your <code>.env</code> file and restart the backend to enable live Gmail OAuth 2.0 sending.
              </p>
            </div>
          </div>
        )}

        <div className="mt-6 space-y-3">
          {loading ? (
            <p className="text-sm text-slate-400">Loading connected accounts...</p>
          ) : !status?.accounts?.length ? (
            <div className="p-6 rounded-xl border border-dashed border-slate-200 dark:border-slate-700 text-center text-sm text-slate-500 dark:text-slate-400">
              No Gmail accounts connected yet. You can connect multiple Gmail accounts and choose your sender per application.
            </div>
          ) : (
            status.accounts.map((acc) => (
              <div
                key={acc.id}
                className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-10 h-10 rounded-full bg-brand-100 dark:bg-brand-500/20 text-brand-700 dark:text-brand-300 flex items-center justify-center font-semibold text-sm shrink-0">
                    {acc.email_address[0]?.toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                        {acc.email_address}
                      </p>
                      {acc.is_default && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300 border border-brand-200 dark:border-brand-800/60">
                          Default Sender
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-emerald-600 dark:text-emerald-400 flex items-center gap-1 mt-0.5">
                      <CheckCircle2 className="w-3 h-3" /> {acc.connection_status} · Encrypted refresh token stored
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {!acc.is_default && (
                    <button onClick={() => handleSetDefault(acc.id)} className="btn-secondary py-1.5 px-3 text-xs">
                      <Star className="w-3.5 h-3.5" /> Set Default
                    </button>
                  )}
                  <button
                    onClick={() => setDisconnectTarget(acc)}
                    className="btn-secondary py-1.5 px-3 text-xs text-rose-600 dark:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Disconnect
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Security & Google Cloud Setup Guide */}
      <div className="card p-6 space-y-4">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-500" />
          Google Cloud Console Setup Checklist
        </h3>
        <ol className="space-y-2.5 text-xs sm:text-sm text-slate-600 dark:text-slate-300 list-decimal pl-5 leading-relaxed">
          <li>Open <strong>Google Cloud Console</strong> and create a new project (e.g., <em>JobPilot AI</em>).</li>
          <li>Navigate to <strong>APIs & Services → Library</strong> and enable the <strong>Gmail API</strong>.</li>
          <li>Open <strong>OAuth consent screen</strong>, choose <em>External</em>, add your email as a Test User, and add scope <code>gmail.send</code>.</li>
          <li>Go to <strong>Credentials → Create Credentials → OAuth client ID → Web application</strong>.</li>
          <li>
            Add Authorized Redirect URI:{' '}
            <code className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-xs">
              {status?.redirect_uri || 'http://localhost:8000/api/gmail/oauth/callback'}
            </code>
          </li>
          <li>Copy the Client ID & Secret into <code>.env</code> as <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code>, then restart the backend.</li>
        </ol>
        <a
          href="https://console.cloud.google.com/apis/dashboard"
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 dark:text-brand-400 hover:underline"
        >
          Open Google Cloud Console <ExternalLink className="w-3.5 h-3.5" />
        </a>
      </div>

      <ConfirmDialog
        open={Boolean(disconnectTarget)}
        title="Disconnect Gmail Account"
        message={`Disconnect ${disconnectTarget?.email_address} and revoke its stored refresh token?`}
        confirmLabel="Disconnect"
        variant="danger"
        onConfirm={handleDisconnect}
        onCancel={() => setDisconnectTarget(null)}
      />
    </div>
  );
}
