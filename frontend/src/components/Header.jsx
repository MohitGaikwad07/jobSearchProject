import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, Plus, Sparkles } from 'lucide-react';

const TITLES = {
  '/': { title: 'Dashboard', subtitle: 'Track your AI-assisted job applications at a glance' },
  '/new': { title: 'New Application', subtitle: 'Submit text, screenshots, or URLs — AI handles the rest' },
  '/applications': { title: 'All Applications', subtitle: 'Search, filter, review drafts, and manage follow-ups' },
  '/resumes': { title: 'Resume Manager', subtitle: 'Upload your AI / ML and Software Developer PDF resumes once' },
  '/gmail': { title: 'Gmail Settings', subtitle: 'Connect one or more Gmail accounts with OAuth 2.0' },
  '/profile': { title: 'Profile Settings', subtitle: 'Manage your education, links, and mandatory email signature' },
};

export default function Header({ onOpenSidebar, configStatus }) {
  const location = useLocation();
  const meta = TITLES[location.pathname] || TITLES['/'];
  const llmList = configStatus?.llm_providers_configured || [];

  return (
    <header className="sticky top-0 z-20 h-16 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md border-b border-slate-200/80 dark:border-slate-800 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenSidebar}
          className="lg:hidden p-2 -ml-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
          aria-label="Open menu"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="min-w-0">
          <h1 className="text-base sm:text-lg font-semibold text-slate-900 dark:text-white truncate leading-tight">
            {meta.title}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 truncate hidden sm:block">
            {meta.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3 shrink-0">
        {llmList.length > 0 ? (
          <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-200/70 dark:border-emerald-800/60">
            <Sparkles className="w-3 h-3" />
            AI Ready ({llmList[0]})
          </span>
        ) : (
          <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 dark:bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-200/70 dark:border-amber-800/60">
            Structured Mode (No LLM Key)
          </span>
        )}
        {location.pathname !== '/new' && (
          <Link to="/new" className="btn-primary py-2 px-3.5 text-xs sm:text-sm">
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">New Application</span>
            <span className="sm:hidden">New</span>
          </Link>
        )}
      </div>
    </header>
  );
}
