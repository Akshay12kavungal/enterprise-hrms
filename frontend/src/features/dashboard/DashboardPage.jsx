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
  ArrowUpRight,
  Award,
  Cake,
  Calendar,
  CalendarDays,
  CheckCircle2,
  Clock,
  CreditCard,
  FileText,
  Megaphone,
  Sparkles,
  TrendingUp,
  UserPlus,
  Users,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatCurrency, formatDate } from "../../lib/utils";
import { LiveWorkTimer } from "../attendance/LiveWorkTimer";
import {
  AvatarInitials,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  StatCard,
  statusTone,
} from "../../components/ui";

const CHART_COLORS = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#64748b", "#8b5cf6"];

function getTimeGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function parseMonthDay(isoDate) {
  if (!isoDate) return { mon: "—", day: "—" };
  const d = new Date(isoDate);
  if (Number.isNaN(d.getTime())) return { mon: "—", day: "—" };
  return {
    mon: d.toLocaleDateString("en-US", { month: "short" }).toUpperCase(),
    day: String(d.getDate()).padStart(2, "0"),
  };
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-lg backdrop-blur dark:border-slate-700 dark:bg-slate-900/95">
      {label && <p className="mb-1 font-semibold text-slate-800 dark:text-slate-100">{label}</p>}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: entry.color || entry.payload?.fill || "#4f46e5" }}
              />
              {entry.name}
            </span>
            <span className="font-semibold text-slate-900 dark:text-white">{entry.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function SectionHeading({ title, subtitle, action }) {
  return (
    <div className="flex items-end justify-between gap-2">
      <div>
        <h2 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
          {title}
        </h2>
        {subtitle && (
          <p className="text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
        )}
      </div>
      {action}
    </div>
  );
}

function EmptyState({ icon: Icon, text }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-4 py-7 text-center dark:border-slate-800 dark:bg-slate-950/40">
      <Icon className="mb-2 h-5 w-5 text-slate-400" />
      <p className="text-xs text-slate-500 dark:text-slate-400">{text}</p>
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div className="h-32 animate-pulse rounded-2xl bg-slate-200/70 dark:bg-slate-800" />
      <div className="grid gap-3 grid-cols-2 md:grid-cols-3 lg:grid-cols-5">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="h-16 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
        ))}
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="h-72 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
        <div className="h-72 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
      </div>
    </div>
  );
}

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
      toast.success("Checked out. You can resume anytime if you're on a break.");
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  if (isLoading) return <DashboardSkeleton />;

  const hr = data?.hr_dashboard;
  const mgr = data?.manager_dashboard;
  const payroll = data?.payroll_dashboard;
  const emp = data?.employee_dashboard;

  const isHR = Boolean(hr && hasRole("SUPER_ADMIN", "HR_ADMIN"));
  const isPayroll = Boolean(payroll && hasRole("SUPER_ADMIN", "PAYROLL_ADMIN"));
  const isManager = Boolean(mgr && hasRole("MANAGER"));

  const deptDist = hr?.department_distribution || [];
  const totalDeptHeadcount = deptDist.reduce((sum, d) => sum + Number(d.count || 0), 0);
  const hiringTrends = hr?.hiring_exit_trends || [];

  const quickActions = [
    {
      to: "/leave/dashboard",
      icon: Calendar,
      label: "Apply Leave",
      hint: "Request time off",
      iconBg: "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400",
    },
    {
      to: "/payroll/payslips",
      icon: FileText,
      label: "My Payslips",
      hint: "View & download",
      iconBg: "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/70 dark:text-emerald-400",
    },
    {
      to: "/operations/timesheets",
      icon: Clock,
      label: "Log Timesheet",
      hint: "Track project hours",
      iconBg: "bg-sky-50 text-sky-600 dark:bg-sky-950/70 dark:text-sky-400",
    },
    {
      to: "/ai/assistant",
      icon: Sparkles,
      label: "AI Assistant",
      hint: "Ask HR anything",
      iconBg: "bg-violet-50 text-violet-600 dark:bg-violet-950/70 dark:text-violet-400",
    },
    ...(isHR
      ? [
          {
            to: "/people/employees",
            icon: Users,
            label: "Directory",
            hint: "Manage workforce",
            iconBg: "bg-amber-50 text-amber-600 dark:bg-amber-950/70 dark:text-amber-400",
          },
        ]
      : isPayroll
      ? [
          {
            to: "/payroll/dashboard",
            icon: CreditCard,
            label: "Payroll Hub",
            hint: "Runs & approvals",
            iconBg: "bg-amber-50 text-amber-600 dark:bg-amber-950/70 dark:text-amber-400",
          },
        ]
      : [
          {
            to: "/attendance/overview",
            icon: CalendarDays,
            label: "Attendance",
            hint: "Monthly logs",
            iconBg: "bg-amber-50 text-amber-600 dark:bg-amber-950/70 dark:text-amber-400",
          },
        ]),
  ];

  return (
    <div className="space-y-6">
      {/* Hero Welcome Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-indigo-200/60 bg-gradient-to-br from-indigo-950 via-indigo-900 to-slate-900 p-6 text-white shadow-sm dark:border-slate-800">
        <div className="pointer-events-none absolute -top-20 -right-16 h-64 w-64 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-56 w-56 rounded-full bg-sky-500/15 blur-3xl" />

        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-indigo-100 ring-1 ring-inset ring-white/15">
                <CalendarDays className="h-3 w-3" /> {formatDate(data?.today)}
              </span>
              {(user?.role_codes || ["EMPLOYEE"]).map((r) => (
                <span
                  key={r}
                  className="inline-flex rounded-full bg-indigo-400/20 px-2.5 py-0.5 text-[10px] font-semibold tracking-wider text-indigo-100 ring-1 ring-inset ring-indigo-300/25"
                >
                  {r.replace(/_/g, " ")}
                </span>
              ))}
            </div>
            <h1 className="text-2xl font-bold tracking-tight sm:text-[26px]">
              {getTimeGreeting()}, {user?.first_name || "Team Member"}
            </h1>
            <p className="max-w-xl text-xs text-indigo-100/80 sm:text-sm">
              Here&apos;s your live workspace snapshot — attendance, leaves, workforce metrics, and updates in one place.
            </p>
          </div>

          {emp && (
            <div className="flex flex-col gap-2.5 rounded-xl bg-white/10 p-3.5 backdrop-blur-md ring-1 ring-inset ring-white/15 sm:flex-row sm:items-center">
              {!emp.today_attendance?.checked_in ? (
                <>
                  <div className="flex rounded-lg bg-slate-950/35 p-0.5">
                    {["OFFICE", "WFH", "REMOTE"].map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setWorkMode(m)}
                        className={`rounded-md px-2.5 py-1.5 text-[11px] font-semibold transition-all ${
                          workMode === m
                            ? "bg-white text-indigo-900 shadow-xs"
                            : "text-indigo-100/80 hover:text-white"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                  <Button
                    size="sm"
                    onClick={() => checkInMut.mutate()}
                    disabled={checkInMut.isPending}
                    className="bg-emerald-500 text-white hover:bg-emerald-400"
                  >
                    <Clock className="h-3.5 w-3.5" /> Check In
                  </Button>
                </>
              ) : !emp.today_attendance?.checked_out ? (
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex items-center gap-2 text-xs">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
                    <span className="font-medium text-white">
                      {emp.today_attendance.work_mode}
                    </span>
                    <span className="rounded-md bg-slate-950/40 px-2 py-0.5 font-mono text-xs font-bold text-emerald-300 ring-1 ring-inset ring-emerald-400/30">
                      <LiveWorkTimer checkIn={emp.today_attendance.check_in} />
                    </span>
                  </div>
                  <Button
                    size="sm"
                    onClick={() => checkOutMut.mutate()}
                    disabled={checkOutMut.isPending}
                    className="bg-white text-indigo-950 hover:bg-indigo-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Check Out
                  </Button>
                </div>
              ) : (() => {
                const isFullShift =
                  !emp.today_attendance.early_departure &&
                  !["HALF_DAY", "ABSENT"].includes(emp.today_attendance.status) &&
                  Number(emp.today_attendance.working_hours || 0) >= 7;
                return (
                  <div className="flex flex-wrap items-center gap-3">
                    <div
                      className={`flex items-center gap-2 px-1 text-xs font-medium ${
                        isFullShift ? "text-emerald-200" : "text-amber-200"
                      }`}
                    >
                      {isFullShift ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <Clock className="h-4 w-4 text-amber-300" />
                      )}
                      {isFullShift ? "Shift Completed" : "On Break / Checked Out"} (
                      {Number(emp.today_attendance.working_hours || 0).toFixed(1)}h)
                    </div>
                    <Button
                      size="sm"
                      onClick={() => checkInMut.mutate()}
                      disabled={checkInMut.isPending}
                      className="bg-emerald-500 text-white hover:bg-emerald-400"
                    >
                      <Clock className="h-3.5 w-3.5" /> Resume
                    </Button>
                  </div>
                );
              })()}
            </div>
          )}
        </div>
      </div>

      {/* Quick Actions Grid */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {quickActions.map(({ to, icon: Icon, label, hint, iconBg }) => (
          <Link
            key={to}
            to={to}
            className="group flex items-center gap-3 rounded-xl border border-slate-200/90 bg-white p-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition-all hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-700"
          >
            <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${iconBg}`}>
              <Icon className="h-4 w-4" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-1">
                <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                  {label}
                </p>
                <ArrowUpRight className="h-3 w-3 shrink-0 text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-indigo-500" />
              </div>
              <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">{hint}</p>
            </div>
          </Link>
        ))}
      </div>

      {/* Personal Summary */}
      {emp && (
        <section className="space-y-3">
          <SectionHeading
            title="My Workspace"
            subtitle="Your attendance, leave balance, and latest payroll"
          />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Present This Month"
              value={emp.monthly_attendance_summary?.present || 0}
              hint={`Avg ${emp.monthly_attendance_summary?.avg_hours?.toFixed?.(1) || 0} hrs/day`}
              icon={Clock}
              tone="indigo"
            />
            <StatCard
              label="Available Leave"
              value={`${emp.leave_balances?.reduce((s, b) => s + Number(b.available || 0), 0)} days`}
              hint={emp.leave_balances?.map((b) => `${b.leave_type__code}: ${b.available}`).join(" · ") || "No balances"}
              icon={Calendar}
              tone="emerald"
            />
            <StatCard
              label="Open Requests"
              value={emp.pending_requests}
              hint="Awaiting review"
              icon={CheckCircle2}
              tone="amber"
            />
            <StatCard
              label="Published Payslips"
              value={emp.recent_payslips?.length || 0}
              hint={
                emp.recent_payslips?.[0]
                  ? `Latest: ${formatCurrency(emp.recent_payslips[0].payroll_item__net_pay)}`
                  : "None published yet"
              }
              icon={CreditCard}
              tone="sky"
            />
          </div>
        </section>
      )}

      {/* HR & Workforce Metrics + Charts */}
      {isHR && (
        <section className="space-y-4">
          <SectionHeading
            title="HR & Workforce Analytics"
            subtitle="Real-time headcount, attendance, and hiring trends"
            action={
              <Link
                to="/reports/analytics"
                className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
              >
                View reports <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            }
          />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard label="Active Employees" value={hr.total_employees} icon={Users} tone="indigo" />
            <StatCard label="New Joiners (30d)" value={hr.new_joiners} icon={UserPlus} tone="emerald" />
            <StatCard label="On Leave Today" value={hr.on_leave_today} icon={Calendar} tone="amber" />
            <StatCard label="Attendance Today" value={`${hr.attendance_percentage}%`} icon={Clock} tone="sky" />
            <StatCard label="Pending Approvals" value={hr.pending_approvals} icon={CheckCircle2} tone="rose" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Users className="h-4 w-4 text-indigo-600" />
                  Department Headcount
                </CardTitle>
                <Badge tone="indigo">{totalDeptHeadcount} Total</Badge>
              </CardHeader>
              <CardContent className="h-72">
                {deptDist.length === 0 ? (
                  <div className="flex h-full items-center justify-center">
                    <EmptyState icon={Users} text="No department distribution data available yet." />
                  </div>
                ) : (
                  <div className="relative h-full w-full">
                    <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-7">
                      <span className="text-2xl font-bold text-slate-900 dark:text-white">
                        {totalDeptHeadcount}
                      </span>
                      <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                        Employees
                      </span>
                    </div>
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={deptDist}
                          dataKey="count"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          innerRadius={62}
                          outerRadius={92}
                          paddingAngle={3}
                          strokeWidth={0}
                        >
                          {deptDist.map((_, idx) => (
                            <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip content={<CustomTooltip />} />
                        <Legend
                          verticalAlign="bottom"
                          height={28}
                          iconType="circle"
                          wrapperStyle={{ fontSize: "12px" }}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-emerald-600" />
                  Hiring & Exit Trends
                </CardTitle>
                <Badge tone="default">Monthly</Badge>
              </CardHeader>
              <CardContent className="h-72">
                {hiringTrends.length === 0 ? (
                  <div className="flex h-full items-center justify-center">
                    <EmptyState icon={TrendingUp} text="No hiring or exit trend data recorded yet." />
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hiringTrends} barGap={6} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" strokeOpacity={0.2} vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(79,70,229,0.06)" }} />
                      <Legend verticalAlign="top" height={30} iconType="circle" wrapperStyle={{ fontSize: "12px" }} />
                      <Bar dataKey="joined" name="Joined" fill="#4f46e5" radius={[6, 6, 0, 0]} maxBarSize={28} />
                      <Bar dataKey="exited" name="Exited" fill="#f43f5e" radius={[6, 6, 0, 0]} maxBarSize={28} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>
        </section>
      )}

      {/* Manager & Payroll Side-by-Side when both apply, otherwise full width */}
      {(isPayroll || isManager) && (
        <div className="space-y-6">
          {isPayroll && (
            <section className="space-y-3">
              <SectionHeading
                title="Payroll Summary"
                subtitle="Latest payroll run status and disbursal totals"
              />
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Latest Run Status"
                  value={payroll.latest_run?.status || "N/A"}
                  hint={payroll.latest_run?.title || "No run yet"}
                  icon={CreditCard}
                  tone="indigo"
                />
                <StatCard
                  label="Total Gross Payroll"
                  value={formatCurrency(payroll.latest_run?.total_gross)}
                  icon={CreditCard}
                  tone="sky"
                />
                <StatCard
                  label="Total Net Disbursal"
                  value={formatCurrency(payroll.latest_run?.total_net)}
                  icon={CreditCard}
                  tone="emerald"
                />
                <StatCard
                  label="Pending Approvals"
                  value={payroll.pending_approvals}
                  icon={CheckCircle2}
                  tone="amber"
                />
              </div>
            </section>
          )}

          {isManager && (
            <section className="space-y-3">
              <SectionHeading
                title="Team Overview"
                subtitle="Direct reports, attendance, and pending team approvals"
              />
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard label="Direct Team Size" value={mgr.team_size} icon={Users} tone="indigo" />
                <StatCard label="Present Today" value={mgr.team_present_today} icon={Clock} tone="emerald" />
                <StatCard
                  label="Pending Approvals"
                  value={mgr.pending_approvals}
                  hint={`${mgr.pending_leaves} leave · ${mgr.pending_corrections} att · ${mgr.pending_timesheets} ts`}
                  icon={CheckCircle2}
                  tone="amber"
                />
                <StatCard
                  label="Upcoming Team Leaves"
                  value={mgr.team_leave_calendar?.length || 0}
                  icon={Calendar}
                  tone="sky"
                />
              </div>
            </section>
          )}
        </div>
      )}

      {/* Bottom 3-Column Feed */}
      <div className="grid gap-4 lg:grid-cols-3">
        {/* Announcements */}
        <Card className="flex flex-col">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Megaphone className="h-4 w-4 text-indigo-600" /> HR Announcements
            </CardTitle>
            <Badge tone="default">{data?.announcements?.length || 0}</Badge>
          </CardHeader>
          <CardContent className="flex-1 space-y-3">
            {(data?.announcements || []).length === 0 ? (
              <EmptyState icon={Megaphone} text="No active announcements right now." />
            ) : (
              data.announcements.map((a) => (
                <div
                  key={a.id}
                  className="rounded-xl border border-slate-100 border-l-4 border-l-indigo-500 bg-slate-50/70 p-3.5 transition-colors hover:bg-slate-50 dark:border-slate-800 dark:border-l-indigo-400 dark:bg-slate-950/60"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {a.title}
                    </p>
                    <Badge tone={statusTone(a.category)}>{a.category}</Badge>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                    {a.content}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Upcoming Holidays */}
        <Card className="flex flex-col">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-emerald-600" /> Upcoming Holidays
            </CardTitle>
            <Badge tone="emerald">{data?.upcoming_holidays?.length || 0}</Badge>
          </CardHeader>
          <CardContent className="flex-1 space-y-2.5">
            {(data?.upcoming_holidays || []).length === 0 ? (
              <EmptyState icon={Calendar} text="No upcoming holidays left this year." />
            ) : (
              data.upcoming_holidays.map((h) => {
                const { mon, day } = parseMonthDay(h.date);
                return (
                  <div
                    key={h.id}
                    className="flex items-center gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-2.5 transition-colors hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-950/60"
                  >
                    <div className="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-lg bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200/70 dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-800">
                      <span className="text-[9px] font-bold tracking-wider">{mon}</span>
                      <span className="text-sm font-bold leading-none">{day}</span>
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                        {h.name}
                      </p>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400">
                        {h.holiday_type} · {formatDate(h.date)}
                      </p>
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Team Celebrations */}
        <Card className="flex flex-col">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Cake className="h-4 w-4 text-amber-500" /> Team Celebrations
            </CardTitle>
            <Badge tone="amber">
              {(hr?.upcoming_birthdays?.length || 0) + (hr?.work_anniversaries?.length || 0)}
            </Badge>
          </CardHeader>
          <CardContent className="flex-1 space-y-2.5 text-xs">
            {(hr?.upcoming_birthdays || []).map((b) => (
              <div
                key={`b-${b.id}`}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <AvatarInitials name={b.name} size="sm" />
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-slate-900 dark:text-slate-100">
                      {b.name}
                    </p>
                    <p className="flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
                      <Cake className="h-3 w-3 text-rose-500" /> Birthday · {b.department}
                    </p>
                  </div>
                </div>
                <span className="shrink-0 text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  {formatDate(b.date)}
                </span>
              </div>
            ))}
            {(hr?.work_anniversaries || []).map((a) => (
              <div
                key={`a-${a.id}`}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <AvatarInitials name={a.name} size="sm" />
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-slate-900 dark:text-slate-100">
                      {a.name}
                    </p>
                    <p className="flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
                      <Award className="h-3 w-3 text-amber-500" /> {a.years} Yr Anniversary
                    </p>
                  </div>
                </div>
                <span className="shrink-0 text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  {formatDate(a.joining_date)}
                </span>
              </div>
            ))}
            {!hr?.upcoming_birthdays?.length && !hr?.work_anniversaries?.length && (
              <EmptyState icon={Cake} text="No birthdays or anniversaries this month." />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
