import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, Maximize2, Sparkles, X } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ChatWorkspace } from "./ChatWorkspace";

export function AIChatWidget() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const { hasRole } = useAuth();
  const isHR = hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN");

  return (
    <>
      {open && (
        <div className="animate-page-in fixed right-4 bottom-20 z-50 flex h-[600px] w-[420px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-2xl shadow-slate-900/20 dark:border-slate-700 dark:bg-slate-900">
          <div className="flex items-center justify-between bg-gradient-to-r from-indigo-950 via-indigo-900 to-indigo-800 px-4 py-3 text-white">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-white/15 ring-1 ring-white/20">
                <Sparkles className="h-4 w-4 text-indigo-100" />
              </div>
              <div>
                <div className="flex items-center gap-1.5 text-xs font-semibold leading-tight">
                  HRMS AI Assistant
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" title="Online" />
                </div>
                <div className="text-[10px] text-indigo-200/90">Policies, Leave, Attendance &amp; Payroll</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  navigate("/ai/assistant");
                }}
                className="rounded-lg p-1.5 text-indigo-100 transition-colors hover:bg-white/15 hover:text-white"
                title="Open full screen"
                aria-label="Open full screen"
              >
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-1.5 text-indigo-100 transition-colors hover:bg-white/15 hover:text-white"
                title="Close"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
          <div className="min-h-0 flex-1">
            <ChatWorkspace fullScreen={false} isHR={isHR} />
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="fixed right-5 bottom-5 z-50 flex h-13 w-13 items-center justify-center rounded-full bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-lg shadow-indigo-900/35 ring-4 ring-indigo-500/15 transition-all hover:scale-105 hover:shadow-xl"
        title="Open AI HR Assistant"
        aria-label="Open AI HR Assistant"
      >
        {open ? <X className="h-5 w-5" /> : <Bot className="h-5 w-5" />}
      </button>
    </>
  );
}
