import React from 'react';

export default function StatCard({ label, value, icon: Icon, accent = 'brand', helper }) {
  const accents = {
    brand: 'bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300',
    emerald: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-300',
    amber: 'bg-amber-50 text-amber-600 dark:bg-amber-500/15 dark:text-amber-300',
    rose: 'bg-rose-50 text-rose-600 dark:bg-rose-500/15 dark:text-rose-300',
    violet: 'bg-violet-50 text-violet-600 dark:bg-violet-500/15 dark:text-violet-300',
    sky: 'bg-sky-50 text-sky-600 dark:bg-sky-500/15 dark:text-sky-300',
  };

  return (
    <div className="card p-5 flex items-start justify-between gap-4 hover:border-slate-300 dark:hover:border-slate-700 transition-colors">
      <div>
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</p>
        <p className="text-2xl font-semibold text-slate-900 dark:text-white mt-1.5 tracking-tight">
          {value ?? 0}
        </p>
        {helper && <p className="text-[11px] text-slate-400 dark:text-slate-500 mt-1">{helper}</p>}
      </div>
      {Icon && (
        <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${accents[accent] || accents.brand}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
