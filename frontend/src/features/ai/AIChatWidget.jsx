import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, Maximize2, X } from "lucide-react";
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
        <div className="fixed right-4 bottom-20 z-50 flex h-[560px] w-[400px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
          <div className="flex items-center justify-between bg-indigo-600 px-4 py-2.5 text-white">
            <div className="flex items-center gap-2">
              <Bot className="h-4 w-4" />
              <div>
                <div className="text-xs font-semibold leading-tight">HRMS AI Assistant</div>
                <div className="text-[10px] text-indigo-100">Policies, Leave, Attendance & Payroll</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  navigate("/ai/assistant");
                }}
                className="rounded-md p-1 text-indigo-100 hover:bg-white/15 hover:text-white"
                title="Open full screen"
              >
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-md p-1 text-indigo-100 hover:bg-white/15 hover:text-white"
                title="Close"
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
        className="fixed right-5 bottom-5 z-50 flex h-12 w-12 items-center justify-center rounded-full bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 transition-transform hover:scale-105 hover:bg-indigo-700"
        title="Open AI HR Assistant"
        aria-label="Open AI HR Assistant"
      >
        {open ? <X className="h-5 w-5" /> : <Bot className="h-5 w-5" />}
      </button>
    </>
  );
}
