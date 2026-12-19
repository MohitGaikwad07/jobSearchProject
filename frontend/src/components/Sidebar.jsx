import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Briefcase,
  FileText,
  LayoutDashboard,
  Mail,
  Moon,
  PlusCircle,
  Sparkles,
  Sun,
  User,
  X,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/new', label: 'New Application', icon: PlusCircle },
  { to: '/applications', label: 'All Applications', icon: Briefcase },
  { to: '/resumes', label: 'Resume Manager', icon: FileText },
  { to: '/gmail', label: 'Gmail Settings', icon: Mail },
  { to: '/profile', label: 'Profile Settings', icon: User },
];

export default function Sidebar({ open, onClose, configStatus }) {
  const { theme, toggleTheme } = useTheme();
  const gmailOk = (configStatus?.gmail_connected_count || 0) > 0;
  const resumesOk = configStatus?.resumes_uploaded?.ai && configStatus?.resumes_uploaded?.software;

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-white dark:bg-slate-900 border-r border-slate-200/80 dark:border-slate-800 flex flex-col transition-transform duration-200 lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand */}
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-100 dark:border-slate-800/80">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-500 to-indigo-700 flex items-center justify-center shadow-sm">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white leading-none">
                JobPilot AI
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                Multi-Agent Career Copilot
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-brand-50 dark:bg-brand-500/15 text-brand-700 dark:text-brand-300'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/80 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-slate-100'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
              {to === '/gmail' && (
                <span
                  className={`ml-auto w-2 h-2 rounded-full ${
                    gmailOk ? 'bg-emerald-500' : 'bg-amber-400'
                  }`}
                  title={gmailOk ? 'Gmail connected' : 'Connect Gmail'}
                />
              )}
              {to === '/resumes' && (
                <span
                  className={`ml-auto w-2 h-2 rounded-full ${
                    resumesOk ? 'bg-emerald-500' : 'bg-amber-400'
                  }`}
                  title={resumesOk ? 'Both resumes uploaded' : 'Upload resumes'}
                />
              )}
            </NavLink>
          ))}
        </nav>

        {/* Bottom Readiness & Theme Toggle */}
        <div className="p-3 border-t border-slate-100 dark:border-slate-800/80 space-y-2">
          <div className="px-3 py-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200/60 dark:border-slate-800">
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
              System Status
            </p>
            <div className="space-y-1 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-600 dark:text-slate-300">Gmail</span>
                <span className={gmailOk ? 'text-emerald-600 dark:text-emerald-400 font-medium' : 'text-amber-600 dark:text-amber-400 font-medium'}>
                  {gmailOk ? 'Connected' : 'Setup Needed'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-600 dark:text-slate-300">Resumes</span>
                <span className={resumesOk ? 'text-emerald-600 dark:text-emerald-400 font-medium' : 'text-amber-600 dark:text-amber-400 font-medium'}>
                  {(configStatus?.resumes_uploaded?.ai ? 1 : 0) + (configStatus?.resumes_uploaded?.software ? 1 : 0)}/2 Ready
                </span>
              </div>
            </div>
          </div>

          <button
            onClick={toggleTheme}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <span className="flex items-center gap-2.5">
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              {theme === 'dark' ? 'Light Mode' : 'Dark Mode'}
            </span>
            <span className="text-[11px] font-mono text-slate-400">
              {theme === 'dark' ? 'ON' : 'OFF'}
            </span>
          </button>
        </div>
      </aside>
    </>
  );
}
