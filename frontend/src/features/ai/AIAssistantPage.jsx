import React from "react";
import { Link } from "react-router-dom";
import { BookOpen, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ChatWorkspace } from "./ChatWorkspace";

export function AIAssistantPage() {
  const { hasRole } = useAuth();
  const isHR = hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN");

  return (
    <div className="flex h-[calc(100vh-140px)] flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200/60 bg-gradient-to-r from-indigo-950 via-indigo-900 to-slate-900 px-5 py-3.5 text-white shadow-sm dark:border-slate-800">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 ring-1 ring-white/20">
            <Sparkles className="h-5 w-5 text-indigo-100" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-tight">AI HR Assistant</h1>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-400/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-100 ring-1 ring-inset ring-emerald-300/30">
                <ShieldCheck className="h-3 w-3" /> Role-Based
              </span>
            </div>
            <p className="text-xs text-indigo-200/85">
              Natural-language HR policy search, leave, attendance, payroll &amp; analytics
            </p>
          </div>
        </div>
        {isHR && (
          <Link
            to="/ai/documents"
            className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-3.5 py-2 text-xs font-semibold text-white ring-1 ring-inset ring-white/20 transition-colors hover:bg-white/20"
          >
            <BookOpen className="h-3.5 w-3.5" /> Manage HR Documents
          </Link>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <ChatWorkspace fullScreen isHR={isHR} />
      </div>
    </div>
  );
}
