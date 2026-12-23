import React from "react";
import { Link } from "react-router-dom";
import { BookOpen, Sparkles } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { ChatWorkspace } from "./ChatWorkspace";

export function AIAssistantPage() {
  const { hasRole } = useAuth();
  const isHR = hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN");

  return (
    <div className="flex h-[calc(100vh-140px)] flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-900 dark:text-white">
              AI HR Assistant
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Natural-language HR policy search, leave, attendance, payroll & analytics
            </p>
          </div>
        </div>
        {isHR && (
          <Link
            to="/ai/documents"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            <BookOpen className="h-3.5 w-3.5" /> Manage HR Documents
          </Link>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <ChatWorkspace fullScreen isHR={isHR} />
      </div>
    </div>
  );
}
