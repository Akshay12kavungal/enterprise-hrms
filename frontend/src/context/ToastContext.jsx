import React, { createContext, useCallback, useContext, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message, { type = "success", title = "" } = {}) => {
      const id = Date.now() + Math.random();
      setToasts((prev) => [...prev.slice(-3), { id, message, type, title }]);
      setTimeout(() => removeToast(id), 4500);
    },
    [removeToast]
  );

  const toast = {
    success: (msg, title = "Success") => showToast(msg, { type: "success", title }),
    error: (msg, title = "Action Failed") => showToast(msg, { type: "error", title }),
    info: (msg, title = "Notice") => showToast(msg, { type: "info", title }),
  };

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="pointer-events-none fixed right-4 bottom-4 z-[100] flex w-full max-w-sm flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`pointer-events-auto flex items-start gap-3 rounded-xl border bg-white p-3.5 shadow-lg dark:bg-slate-900 ${
              t.type === "error"
                ? "border-rose-200 dark:border-rose-900"
                : t.type === "info"
                  ? "border-sky-200 dark:border-sky-900"
                  : "border-emerald-200 dark:border-emerald-900"
            }`}
          >
            {t.type === "error" ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            ) : t.type === "info" ? (
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
            )}
            <div className="min-w-0 flex-1">
              {t.title && <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">{t.title}</p>}
              <p className="text-xs text-slate-600 dark:text-slate-300">{t.message}</p>
            </div>
            <button
              onClick={() => removeToast(t.id)}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext) || {
    success: () => {},
    error: () => {},
    info: () => {},
  };
}
