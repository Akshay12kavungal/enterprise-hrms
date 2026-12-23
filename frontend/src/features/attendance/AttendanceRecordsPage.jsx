import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  FileCheck2,
  Home,
  Search,
  Users,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { downloadFile } from "../../lib/download";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import {
  ApprovalActions,
  AvatarInitials,
  Badge,
  Button,
  Card,
  DataTable,
  PageHeader,
  StatCard,
  statusTone,
} from "../../components/ui";

const STATUS_FILTERS = ["ALL", "PRESENT", "WFH", "HALF_DAY", "ABSENT", "ON_LEAVE", "LATE"];

export function AttendanceRecordsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState("logs");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");

  const { data: recordsData, isLoading } = useQuery({
    queryKey: ["attendance-records"],
    queryFn: async () => (await api.get("/attendance/records/")).data,
  });
  const { data: correctionsData, isLoading: corrLoading } = useQuery({
    queryKey: ["attendance-corrections"],
    queryFn: async () => (await api.get("/attendance/corrections/")).data,
  });

  const approveCorr = useMutation({
    mutationFn: ({ id, approve }) =>
      api.post(`/attendance/corrections/${id}/${approve ? "approve" : "reject"}/`, {}),
    onSuccess: (_, vars) => {
      toast.success(vars.approve ? "Correction approved." : "Correction rejected.");
      qc.invalidateQueries({ queryKey: ["attendance-corrections"] });
      qc.invalidateQueries({ queryKey: ["attendance-records"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const allRecords = recordsData?.results || [];
  const allCorrections = correctionsData?.results || [];
  const pendingCorrCount = allCorrections.filter((c) => c.status === "PENDING").length;

  const stats = useMemo(() => {
    return {
      total: allRecords.length,
      present: allRecords.filter((r) => r.status === "PRESENT").length,
      wfh: allRecords.filter((r) => r.status === "WFH").length,
      late: allRecords.filter((r) => r.is_late).length,
      pendingCorr: pendingCorrCount,
    };
  }, [allRecords, pendingCorrCount]);

  const filteredRecords = useMemo(() => {
    const q = search.trim().toLowerCase();
    return allRecords.filter((r) => {
      if (statusFilter === "LATE" && !r.is_late) return false;
      if (statusFilter !== "ALL" && statusFilter !== "LATE" && r.status !== statusFilter) return false;
      if (q) {
        const hay = `${r.employee_name || ""} ${r.employee_code || ""} ${r.work_mode || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [allRecords, statusFilter, search]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Attendance Records & Corrections"
        subtitle="Filter daily attendance logs and review missed-punch approvals"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN", "MANAGER") && (
            <Button variant="outline" onClick={() => downloadFile("/attendance/export/", "attendance_report.csv")}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          )
        }
      />

      {/* Summary KPIs */}
      <div className="grid gap-4 grid-cols-2 lg:grid-cols-5">
        <StatCard label="Total Logs" value={stats.total} icon={Users} tone="indigo" />
        <StatCard label="Present" value={stats.present} icon={CheckCircle2} tone="emerald" />
        <StatCard label="WFH" value={stats.wfh} icon={Home} tone="sky" />
        <StatCard label="Late Check-ins" value={stats.late} icon={AlertTriangle} tone="rose" />
        <StatCard label="Pending Corrections" value={stats.pendingCorr} icon={FileCheck2} tone="amber" />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setActiveTab("logs")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
              activeTab === "logs"
                ? "bg-white text-indigo-700 shadow-xs dark:bg-slate-800 dark:text-indigo-300"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
            }`}
          >
            <Clock className="h-3.5 w-3.5" /> Daily Logs
            <Badge tone="default" className="ml-1 px-1.5 py-0 text-[10px]">{allRecords.length}</Badge>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("corrections")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
              activeTab === "corrections"
                ? "bg-white text-indigo-700 shadow-xs dark:bg-slate-800 dark:text-indigo-300"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
            }`}
          >
            <FileCheck2 className="h-3.5 w-3.5" /> Corrections
            {pendingCorrCount > 0 && (
              <Badge tone="amber" className="ml-1 px-1.5 py-0 text-[10px]">{pendingCorrCount}</Badge>
            )}
          </button>
        </div>

        {activeTab === "logs" && (
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search employee or ID..."
              className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>
        )}
      </div>

      {activeTab === "logs" ? (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {STATUS_FILTERS.map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setStatusFilter(f)}
                className={`rounded-full border px-3 py-1 text-[11px] font-medium transition-colors ${
                  statusFilter === f
                    ? "border-indigo-600 bg-indigo-600 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300 hover:text-indigo-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                }`}
              >
                {f.replace(/_/g, " ")}
              </button>
            ))}
          </div>

          <Card>
            <DataTable
              loading={isLoading}
              rows={filteredRecords}
              columns={[
                {
                  key: "employee_name",
                  header: "Employee",
                  render: (r) => (
                    <div className="flex items-center gap-2.5">
                      <AvatarInitials name={r.employee_name} size="sm" />
                      <div>
                        <p className="font-semibold text-slate-900 dark:text-slate-100">{r.employee_name}</p>
                        <p className="font-mono text-[10px] text-slate-400">{r.employee_code}</p>
                      </div>
                    </div>
                  ),
                },
                { key: "date", header: "Date", render: (r) => <span className="tabular-nums">{formatDate(r.date)}</span> },
                {
                  key: "check_in",
                  header: "Login",
                  render: (r) => (
                    <span className="tabular-nums font-medium">
                      {r.check_in
                        ? new Date(r.check_in).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                        : "—"}
                    </span>
                  ),
                },
                {
                  key: "check_out",
                  header: "Check-Out",
                  render: (r) => (
                    <span className="tabular-nums font-medium">
                      {r.check_out
                        ? new Date(r.check_out).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                        : r.check_in
                        ? "Active"
                        : "—"}
                    </span>
                  ),
                },
                {
                  key: "break_minutes",
                  header: "Break",
                  render: (r) => {
                    const m = Number(r.break_minutes || 0);
                    if (m <= 0) return <span className="text-slate-400">0m</span>;
                    const h = Math.floor(m / 60);
                    const rem = m % 60;
                    const label = h > 0 ? (rem > 0 ? `${h}h ${rem}m` : `${h}h`) : `${rem}m`;
                    return <Badge tone="amber">{label}</Badge>;
                  },
                },
                { key: "work_mode", header: "Mode", render: (r) => <Badge tone={r.work_mode === "WFH" ? "sky" : "default"}>{r.work_mode}</Badge> },
                { key: "working_hours", header: "Hours", render: (r) => <span className="tabular-nums font-medium">{r.working_hours}h</span> },
                { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
                {
                  key: "is_late",
                  header: "Punctuality",
                  render: (r) =>
                    r.is_late ? (
                      <Badge tone="rose">Late {r.late_minutes}m</Badge>
                    ) : (
                      <Badge tone="emerald">On time</Badge>
                    ),
                },
              ]}
            />
          </Card>
        </div>
      ) : (
        <Card>
          <DataTable
            loading={corrLoading}
            rows={allCorrections}
            columns={[
              {
                key: "employee_name",
                header: "Employee",
                render: (r) => (
                  <div className="flex items-center gap-2.5">
                    <AvatarInitials name={r.employee_name} size="sm" />
                    <span className="font-semibold text-slate-900 dark:text-slate-100">{r.employee_name}</span>
                  </div>
                ),
              },
              { key: "date", header: "Date", render: (r) => <span className="tabular-nums">{formatDate(r.date)}</span> },
              { key: "reason", header: "Reason", render: (r) => <span className="max-w-xs truncate block text-slate-600 dark:text-slate-300">{r.reason}</span> },
              { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
              {
                key: "actions",
                header: "Actions",
                render: (r) =>
                  r.status === "PENDING" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") ? (
                    <ApprovalActions
                      onApprove={() => approveCorr.mutate({ id: r.id, approve: true })}
                      onReject={() => approveCorr.mutate({ id: r.id, approve: false })}
                    />
                  ) : null,
              },
            ]}
          />
        </Card>
      )}
    </div>
  );
}
