import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  CreditCard,
  FileText,
  Megaphone,
  UserPlus,
  Users,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatCurrency, formatDate } from "../../lib/utils";
import {
  AvatarInitials,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  PageHeader,
  StatCard,
  statusTone,
} from "../../components/ui";

const CHART_COLORS = ["#312e81", "#0284c7", "#059669", "#d97706", "#64748b"];

export function DashboardPage() {
  const { user, hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [workMode, setWorkMode] = useState("OFFICE");

  const { data, isLoading } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: async () => (await api.get("/reports/dashboard/")).data,
  });

  const checkInMut = useMutation({
    mutationFn: () => api.post("/attendance/check-in/", { work_mode: workMode }),
    onSuccess: () => {
      toast.success(`Checked in (${workMode}) for today.`);
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const checkOutMut = useMutation({
    mutationFn: () => api.post("/attendance/check-out/", {}),
    onSuccess: () => {
      toast.success("Checked out successfully. Working hours updated.");
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-16 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
          ))}
        </div>
      </div>
    );
  }

  const hr = data?.hr_dashboard;
  const mgr = data?.manager_dashboard;
  const payroll = data?.payroll_dashboard;
  const emp = data?.employee_dashboard;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Good day, ${user?.first_name || "Team Member"}`}
        subtitle={`Workspace overview for ${formatDate(data?.today)} · Signed in as ${user?.role_codes?.join(", ") || "EMPLOYEE"}`}
        actions={
          emp && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
              {!emp.today_attendance?.checked_in ? (
                <>
                  <div className="flex rounded-lg bg-slate-100 p-0.5 dark:bg-slate-950">
                    {["OFFICE", "WFH", "REMOTE"].map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setWorkMode(m)}
                        className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                          workMode === m
                            ? "bg-white text-indigo-800 shadow-2xs dark:bg-slate-800 dark:text-indigo-300"
                            : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                  <Button size="sm" onClick={() => checkInMut.mutate()} disabled={checkInMut.isPending}>
                    <Clock className="h-3.5 w-3.5" /> Check In
                  </Button>
                </>
              ) : !emp.today_attendance?.checked_out ? (
                <div className="flex items-center gap-2 px-1.5">
                  <Badge tone="sky">Checked In ({emp.today_attendance.work_mode})</Badge>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => checkOutMut.mutate()}
                    disabled={checkOutMut.isPending}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Check Out
                  </Button>
                </div>
              ) : (
                <div className="px-2 py-0.5">
                  <Badge tone="emerald">Shift Completed ({emp.today_attendance.work_mode})</Badge>
                </div>
              )}
            </div>
          )
        }
      />

      <div className="flex flex-wrap gap-2">
        {[
          { to: "/leave/dashboard", icon: Calendar, color: "text-indigo-600", label: "Apply Leave" },
          { to: "/payroll/payslips", icon: FileText, color: "text-emerald-600", label: "My Payslips" },
          { to: "/operations/timesheets", icon: Clock, color: "text-sky-600", label: "Log Timesheet" },
        ].map(({ to, icon: Icon, color, label }) => (
          <Link
            key={to}
            to={to}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:border-indigo-300 hover:text-indigo-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
          >
            <Icon className={`h-3.5 w-3.5 ${color}`} /> {label} <ArrowRight className="h-3 w-3 text-slate-400" />
          </Link>
        ))}
      </div>

      {hr && hasRole("SUPER_ADMIN", "HR_ADMIN") && (
        <section className="space-y-4">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">HR & Workforce Metrics</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard label="Total Active Employees" value={hr.total_employees} icon={Users} tone="indigo" />
            <StatCard label="New Joiners (30d)" value={hr.new_joiners} icon={UserPlus} tone="emerald" />
            <StatCard label="On Leave Today" value={hr.on_leave_today} icon={Calendar} tone="amber" />
            <StatCard label="Attendance Today" value={`${hr.attendance_percentage}%`} icon={Clock} tone="sky" />
            <StatCard label="Pending HR Approvals" value={hr.pending_approvals} icon={CheckCircle2} tone="rose" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Department Headcount Distribution</CardTitle></CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={hr.department_distribution || []}
                      dataKey="count"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={52}
                      outerRadius={82}
                      paddingAngle={3}
                    >
                      {(hr.department_distribution || []).map((_, idx) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend verticalAlign="bottom" height={28} iconType="circle" wrapperStyle={{ fontSize: "12px" }} />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>Monthly Hiring & Exit Trends</CardTitle></CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={hr.hiring_exit_trends || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip />
                    <Legend verticalAlign="top" height={28} iconType="circle" wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="joined" name="Joined" fill="#312e81" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="exited" name="Exited" fill="#e11d48" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>
        </section>
      )}

      {payroll && hasRole("SUPER_ADMIN", "PAYROLL_ADMIN") && (
        <section className="space-y-4">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Payroll Summary</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Latest Run Status" value={payroll.latest_run?.status || "N/A"} hint={payroll.latest_run?.title} icon={CreditCard} tone="indigo" />
            <StatCard label="Total Gross Payroll" value={formatCurrency(payroll.latest_run?.total_gross)} icon={CreditCard} tone="sky" />
            <StatCard label="Total Net Disbursal" value={formatCurrency(payroll.latest_run?.total_net)} icon={CreditCard} tone="emerald" />
            <StatCard label="Pending Payroll Approvals" value={payroll.pending_approvals} icon={CheckCircle2} tone="amber" />
          </div>
        </section>
      )}

      {mgr && hasRole("MANAGER") && (
        <section className="space-y-4">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Team & Manager Overview</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Direct Team Size" value={mgr.team_size} icon={Users} tone="indigo" />
            <StatCard label="Team Present Today" value={mgr.team_present_today} icon={Clock} tone="emerald" />
            <StatCard
              label="Pending Team Approvals"
              value={mgr.pending_approvals}
              hint={`${mgr.pending_leaves} leave · ${mgr.pending_corrections} att · ${mgr.pending_timesheets} ts`}
              icon={CheckCircle2}
              tone="amber"
            />
            <StatCard label="Upcoming Team Leaves" value={mgr.team_leave_calendar?.length || 0} icon={Calendar} tone="sky" />
          </div>
        </section>
      )}

      {emp && (
        <section className="space-y-4">
          <h2 className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Personal Summary</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Present Days (This Month)"
              value={emp.monthly_attendance_summary?.present || 0}
              hint={`Avg ${emp.monthly_attendance_summary?.avg_hours?.toFixed?.(1) || 0} hrs/day`}
              icon={Clock}
              tone="indigo"
            />
            <StatCard
              label="Available Leave Balance"
              value={`${emp.leave_balances?.reduce((s, b) => s + Number(b.available || 0), 0)} days`}
              hint={emp.leave_balances?.map((b) => `${b.leave_type__code}: ${b.available}`).join(" · ")}
              icon={Calendar}
              tone="emerald"
            />
            <StatCard label="Open Requests" value={emp.pending_requests} icon={CheckCircle2} tone="amber" />
            <StatCard
              label="Published Payslips"
              value={emp.recent_payslips?.length || 0}
              hint={emp.recent_payslips?.[0] ? `Latest: ${formatCurrency(emp.recent_payslips[0].payroll_item__net_pay)}` : "None yet"}
              icon={CreditCard}
              tone="sky"
            />
          </div>
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Megaphone className="h-4 w-4 text-indigo-600" /> HR Announcements
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {(data?.announcements || []).length === 0 ? (
              <p className="text-xs text-slate-400">No active announcements.</p>
            ) : (
              data.announcements.map((a) => (
                <div key={a.id} className="rounded-xl border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">{a.title}</p>
                    <Badge tone={statusTone(a.category)}>{a.category}</Badge>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">{a.content}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-emerald-600" /> Upcoming Holidays
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {(data?.upcoming_holidays || []).length === 0 ? (
              <p className="text-xs text-slate-400">No upcoming holidays this year.</p>
            ) : (
              data.upcoming_holidays.map((h) => (
                <div
                  key={h.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-950/60"
                >
                  <div>
                    <p className="font-semibold text-slate-800 dark:text-slate-200">{h.name}</p>
                    <p className="text-[10px] text-slate-400">{h.holiday_type}</p>
                  </div>
                  <Badge tone="emerald">{formatDate(h.date)}</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Team Celebrations</CardTitle></CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            {(hr?.upcoming_birthdays || []).map((b) => (
              <div key={`b-${b.id}`} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="flex items-center gap-2.5">
                  <AvatarInitials name={b.name} size="sm" />
                  <div>
                    <p className="font-semibold text-slate-800 dark:text-slate-200">{b.name}</p>
                    <p className="text-[10px] text-slate-400">Birthday · {b.department}</p>
                  </div>
                </div>
                <span className="text-slate-500">{formatDate(b.date)}</span>
              </div>
            ))}
            {(hr?.work_anniversaries || []).map((a) => (
              <div key={`a-${a.id}`} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60">
                <div className="flex items-center gap-2.5">
                  <AvatarInitials name={a.name} size="sm" />
                  <div>
                    <p className="font-semibold text-slate-800 dark:text-slate-200">{a.name}</p>
                    <p className="text-[10px] text-slate-400">{a.years} Year Work Anniversary</p>
                  </div>
                </div>
                <span className="text-slate-500">{formatDate(a.joining_date)}</span>
              </div>
            ))}
            {(!hr?.upcoming_birthdays?.length && !hr?.work_anniversaries?.length) && (
              <p className="text-slate-400">No upcoming birthdays or anniversaries this month.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
