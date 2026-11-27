import React from "react";
import { cn } from "../../lib/utils";

export function Card({ className, children, ...props }) {
  return (
    <div
      className={cn(
        "rounded-xl border border-slate-200/90 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04)] dark:border-slate-800 dark:bg-slate-900",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({ className, children }) {
  return (
    <div className={cn("flex items-center justify-between border-b border-slate-100 px-5 py-3.5 dark:border-slate-800/80", className)}>
      {children}
    </div>
  );
}

export function CardTitle({ className, children }) {
  return <h3 className={cn("text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100", className)}>{children}</h3>;
}

export function CardContent({ className, children }) {
  return <div className={cn("p-5", className)}>{children}</div>;
}

const badgeTone = {
  default: "bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-200/70 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700",
  indigo: "bg-indigo-50 text-indigo-700 ring-1 ring-inset ring-indigo-200/80 dark:bg-indigo-950/70 dark:text-indigo-300 dark:ring-indigo-800",
  emerald: "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200/80 dark:bg-emerald-950/70 dark:text-emerald-300 dark:ring-emerald-800",
  amber: "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200/80 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-800",
  rose: "bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200/80 dark:bg-rose-950/70 dark:text-rose-300 dark:ring-rose-800",
  sky: "bg-sky-50 text-sky-700 ring-1 ring-inset ring-sky-200/80 dark:bg-sky-950/70 dark:text-sky-300 dark:ring-sky-800",
};

export function Badge({ tone = "default", className, children }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium tracking-wide",
        badgeTone[tone] || badgeTone.default,
        className
      )}
    >
      {children}
    </span>
  );
}

export function statusTone(status) {
  const s = String(status || "").toUpperCase();
  if (["ACTIVE", "APPROVED", "COMPLETED", "LOCKED", "PRESENT", "PAID", "HIRED", "RESOLVED", "AVAILABLE"].includes(s)) return "emerald";
  if (["PENDING", "PROCESSED", "SUBMITTED", "IN_PROGRESS", "PROBATION", "SELF_PENDING", "MANAGER_PENDING", "INTERVIEW", "OPEN"].includes(s)) return "amber";
  if (["REJECTED", "TERMINATED", "ABSENT", "CANCELLED", "WITHDRAWN", "DAMAGED", "URGENT", "HIGH"].includes(s)) return "rose";
  if (["WFH", "NOTICE_PERIOD", "OFFERED", "DRAFT", "ASSIGNED", "REMOTE", "POLICY"].includes(s)) return "sky";
  return "default";
}
