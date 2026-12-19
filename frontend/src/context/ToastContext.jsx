import React, { createContext, useCallback, useContext, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

const ToastContext = createContext({ addToast: () => {} });

const STYLES = {
  success: {
    icon: CheckCircle2,
    classes: 'border-emerald-200 dark:border-emerald-800/70 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100',
    iconClass: 'text-emerald-500',
  },
  error: {
    icon: XCircle,
    classes: 'border-rose-200 dark:border-rose-800/70 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100',
    iconClass: 'text-rose-500',
  },
  warning: {
    icon: AlertTriangle,
    classes: 'border-amber-200 dark:border-amber-800/70 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100',
    iconClass: 'text-amber-500',
  },
  info: {
    icon: Info,
    classes: 'border-brand-200 dark:border-brand-800/70 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100',
    iconClass: 'text-brand-500',
  },
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback((message, type = 'info', duration = 4500) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    if (duration > 0) {
      setTimeout(() => removeToast(id), duration);
    }
  }, [removeToast]);

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((t) => {
          const cfg = STYLES[t.type] || STYLES.info;
          const Icon = cfg.icon;
          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-start gap-3 p-3.5 rounded-xl border shadow-elevated transition-all ${cfg.classes}`}
            >
              <Icon className={`w-5 h-5 shrink-0 mt-0.5 ${cfg.iconClass}`} />
              <p className="text-sm leading-snug flex-1">{t.message}</p>
              <button
                onClick={() => removeToast(t.id)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-0.5"
                aria-label="Dismiss notification"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
