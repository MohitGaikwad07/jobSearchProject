import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';

export default function AgentTimeline({ trace = [] }) {
  if (!trace.length) return null;
  return (
    <div className="card p-5">
      <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
        Multi-Agent Execution Trace (LangGraph)
      </h3>
      <ol className="relative border-l border-slate-200 dark:border-slate-700 ml-2.5 space-y-4">
        {trace.map((step, idx) => {
          const isWarn = step.status === 'warning';
          return (
            <li key={idx} className="ml-5">
              <span
                className={`absolute -left-2.5 flex items-center justify-center w-5 h-5 rounded-full ring-4 ring-white dark:ring-slate-900 ${
                  isWarn ? 'bg-amber-100 text-amber-600 dark:bg-amber-500/20 dark:text-amber-300' : 'bg-emerald-100 text-emerald-600 dark:bg-emerald-500/20 dark:text-emerald-300'
                }`}
              >
                {isWarn ? <AlertTriangle className="w-3 h-3" /> : <CheckCircle2 className="w-3 h-3" />}
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-xs font-semibold text-slate-900 dark:text-white">
                  Agent {idx + 1}: {step.agent}
                </p>
                {step.provider && (
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400">
                    {step.provider}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">{step.summary}</p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
