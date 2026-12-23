import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Calendar,
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Coffee,
  Home,
  List,
  Plus,
  Timer,
  XCircle,
} from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import { LiveWorkTimer } from "./LiveWorkTimer";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Modal,
  PageHeader,
  Select,
  StatCard,
  Textarea,
  statusTone,
} from "../../components/ui";

const CELL_STATUS_STYLE = {
  PRESENT: {
    bg: "border-emerald-200/80 bg-emerald-50/40 dark:border-emerald-900/60 dark:bg-emerald-950/20",
    dot: "bg-emerald-500",
    label: "Present",
  },
  WFH: {
    bg: "border-sky-200/80 bg-sky-50/40 dark:border-sky-900/60 dark:bg-sky-950/20",
    dot: "bg-sky-500",
    label: "WFH",
  },
  HALF_DAY: {
    bg: "border-amber-200/80 bg-amber-50/40 dark:border-amber-900/60 dark:bg-amber-950/20",
    dot: "bg-amber-500",
    label: "Half Day",
  },
  ABSENT: {
    bg: "border-rose-200/80 bg-rose-50/40 dark:border-rose-900/60 dark:bg-rose-950/20",
    dot: "bg-rose-500",
    label: "Absent",
  },
  ON_LEAVE: {
    bg: "border-violet-200/80 bg-violet-50/40 dark:border-violet-900/60 dark:bg-violet-950/20",
    dot: "bg-violet-500",
    label: "On Leave",
  },
};

function formatTimeShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatMinutes(mins) {
  const m = Number(mins || 0);
  if (m <= 0) return "0m";
  const h = Math.floor(m / 60);
  const rem = m % 60;
  if (h === 0) return `${rem}m`;
  if (rem === 0) return `${h}h`;
  return `${h}h ${rem}m`;
}

export function AttendanceOverviewPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [workMode, setWorkMode] = useState("OFFICE");
  const [monthView, setMonthView] = useState("calendar");
  const [corrOpen, setCorrOpen] = useState(false);
  const now = new Date();
  const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
    now.getDate()
  ).padStart(2, "0")}`;
  const [viewYear, setViewYear] = useState(now.getFullYear());
  const [viewMonth, setViewMonth] = useState(now.getMonth() + 1);

  const { data: todayData } = useQuery({
    queryKey: ["attendance-today"],
    queryFn: async () => (await api.get("/attendance/today/")).data,
  });

  const { data: calendarData } = useQuery({
    queryKey: ["attendance-calendar", viewMonth, viewYear],
    queryFn: async () =>
      (await api.get(`/attendance/calendar/?month=${viewMonth}&year=${viewYear}`)).data,
  });

  const checkIn = useMutation({
    mutationFn: () => api.post("/attendance/check-in/", { work_mode: workMode }),
    onSuccess: () => {
      toast.success(`Checked in (${workMode}).`);
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
      qc.invalidateQueries({ queryKey: ["attendance-calendar"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const checkOut = useMutation({
    mutationFn: () => api.post("/attendance/check-out/", {}),
    onSuccess: () => {
      toast.success("Checked out. You can resume anytime if you're on a break.");
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
      qc.invalidateQueries({ queryKey: ["attendance-calendar"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const corrMut = useMutation({
    mutationFn: (payload) => api.post("/attendance/corrections/", payload),
    onSuccess: () => {
      toast.success("Correction request submitted for approval.");
      setCorrOpen(false);
      qc.invalidateQueries({ queryKey: ["attendance-corrections"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const monthlyStats = useMemo(() => {
    const records = calendarData?.records || [];
    const present = records.filter((r) => r.status === "PRESENT").length;
    const wfh = records.filter((r) => r.status === "WFH").length;
    const absent = records.filter((r) => r.status === "ABSENT").length;
    const onLeave = records.filter((r) => r.status === "ON_LEAVE").length;
    const late = records.filter((r) => r.is_late).length;
    const totalHours = records.reduce((s, r) => s + Number(r.working_hours || 0), 0);
    const totalBreakMin = records.reduce((s, r) => s + Number(r.break_minutes || 0), 0);
    return { present, wfh, absent, onLeave, late, totalHours: totalHours.toFixed(1), totalBreakMin };
  }, [calendarData]);

  const calendarCells = useMemo(() => {
    const daysInMonth = new Date(viewYear, viewMonth, 0).getDate();
    const firstWeekday = (new Date(viewYear, viewMonth - 1, 1).getDay() + 6) % 7;
    const recMap = Object.fromEntries((calendarData?.records || []).map((r) => [r.date, r]));
    const holMap = Object.fromEntries((calendarData?.holidays || []).map((h) => [h.date, h]));

    const cells = [];
    for (let i = 0; i < firstWeekday; i++) cells.push({ empty: true, key: `pad-${i}` });
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${viewYear}-${String(viewMonth).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const weekday = (new Date(viewYear, viewMonth - 1, d).getDay() + 6) % 7;
      cells.push({
        empty: false,
        key: iso,
        day: d,
        isToday: iso === todayIso,
        isWeekend: weekday >= 5,
        record: recMap[iso],
        holiday: holMap[iso],
      });
    }
    return cells;
  }, [calendarData, viewMonth, viewYear, todayIso]);

  const shiftMonth = (delta) => {
    const dt = new Date(viewYear, viewMonth - 1 + delta, 1);
    setViewYear(dt.getFullYear());
    setViewMonth(dt.getMonth() + 1);
  };

  const goToday = () => {
    setViewYear(now.getFullYear());
    setViewMonth(now.getMonth() + 1);
  };

  const rec = todayData?.record;
  const monthLabel = new Date(viewYear, viewMonth - 1, 1).toLocaleString("en-US", {
    month: "long",
    year: "numeric",
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Attendance Overview"
        subtitle="Daily check-in/out, shift tracking, and monthly attendance calendar"
        actions={
          <Button variant="outline" onClick={() => setCorrOpen(true)}>
            <Plus className="h-4 w-4" /> Missed-Punch Correction
          </Button>
        }
      />

      {/* Hero Today's Status Card */}
      <div className="relative overflow-hidden rounded-2xl border border-indigo-200/60 bg-gradient-to-br from-indigo-950 via-indigo-900 to-slate-900 p-6 text-white shadow-sm dark:border-slate-800">
        <div className="pointer-events-none absolute -top-16 -right-12 h-56 w-56 rounded-full bg-emerald-500/15 blur-3xl" />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-indigo-100 ring-1 ring-inset ring-white/15">
                <CalendarDays className="h-3 w-3" /> {formatDate(todayData?.date || todayIso)}
              </span>
              {rec?.status ? (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-400/20 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-100 ring-1 ring-inset ring-emerald-300/30">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  {rec.status}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-indigo-100">
                  Not Checked In
                </span>
              )}
              {rec?.work_mode && (
                <span className="rounded-full bg-indigo-400/20 px-2.5 py-0.5 text-[10px] font-semibold tracking-wider text-indigo-100">
                  {rec.work_mode}
                </span>
              )}
              {rec?.is_late && (
                <span className="rounded-full bg-rose-500/25 px-2.5 py-0.5 text-[11px] font-semibold text-rose-100 ring-1 ring-inset ring-rose-300/30">
                  Late · {rec.late_minutes}m
                </span>
              )}
            </div>

            <div className="grid grid-cols-3 gap-4 pt-1 sm:gap-8">
              <div>
                <p className="text-[10px] font-medium uppercase tracking-wider text-indigo-200/70">Check In</p>
                <p className="tabular-nums mt-0.5 text-lg font-bold">
                  {rec?.check_in
                    ? new Date(rec.check_in).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                    : "—"}
                </p>
              </div>
              <div>
                <p className="text-[10px] font-medium uppercase tracking-wider text-indigo-200/70">Check Out</p>
                <p className="tabular-nums mt-0.5 text-lg font-bold">
                  {rec?.check_out
                    ? new Date(rec.check_out).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                    : "—"}
                </p>
              </div>
              <div>
                <p className="text-[10px] font-medium uppercase tracking-wider text-indigo-200/70">
                  {rec?.check_in && !rec?.check_out ? "Live Timer" : "Working Hours"}
                </p>
                <p className="tabular-nums mt-0.5 text-lg font-bold">
                  {rec?.check_in && !rec?.check_out ? (
                    <LiveWorkTimer checkIn={rec.check_in} className="text-emerald-300" />
                  ) : (
                    `${rec?.working_hours || "0.0"}h`
                  )}
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-2.5 rounded-xl bg-white/10 p-3.5 backdrop-blur-md ring-1 ring-inset ring-white/15 sm:flex-row sm:items-center">
            {!rec?.check_in ? (
              <>
                <div className="flex rounded-lg bg-slate-950/35 p-0.5">
                  {["OFFICE", "WFH", "REMOTE"].map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setWorkMode(m)}
                      className={`rounded-md px-3 py-1.5 text-[11px] font-semibold transition-all ${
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
                  onClick={() => checkIn.mutate()}
                  disabled={checkIn.isPending}
                  className="bg-emerald-500 text-white hover:bg-emerald-400"
                >
                  <Clock className="h-4 w-4" /> Check In
                </Button>
              </>
            ) : !rec?.check_out ? (
              <Button
                onClick={() => checkOut.mutate()}
                disabled={checkOut.isPending}
                className="bg-white text-indigo-950 hover:bg-indigo-50"
              >
                <CheckCircle2 className="h-4 w-4 text-emerald-600" /> Check Out
              </Button>
            ) : (() => {
              const isFullShift =
                !rec.early_departure &&
                !["HALF_DAY", "ABSENT"].includes(rec.status) &&
                Number(rec.working_hours || 0) >= 7;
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
                    {Number(rec.working_hours || 0).toFixed(1)}h)
                  </div>
                  <Button
                    onClick={() => checkIn.mutate()}
                    disabled={checkIn.isPending}
                    className="bg-emerald-500 text-white hover:bg-emerald-400"
                  >
                    <Clock className="h-4 w-4" /> Resume Work
                  </Button>
                </div>
              );
            })()}
          </div>
        </div>
      </div>

      {/* Today's Login / Check-Out / Break Sessions Timeline */}
      {rec && Array.isArray(rec.sessions) && rec.sessions.length > 0 && (
        <Card>
          <CardHeader className="flex-wrap gap-2">
            <CardTitle className="flex items-center gap-2">
              <Coffee className="h-4 w-4 text-amber-500" />
              Today&apos;s Punch &amp; Break Log
            </CardTitle>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone="indigo">{rec.sessions.length} Session{rec.sessions.length > 1 ? "s" : ""}</Badge>
              <Badge tone="amber">Break: {formatMinutes(rec.break_minutes)}</Badge>
              <Badge tone="emerald">Worked: {rec.working_hours || "0.0"}h</Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap items-center gap-2">
              {rec.sessions.map((s, idx) => {
                let gapMin = 0;
                if (idx > 0 && rec.sessions[idx - 1].check_out && s.check_in) {
                  gapMin = Math.max(
                    0,
                    Math.floor((new Date(s.check_in) - new Date(rec.sessions[idx - 1].check_out)) / 60000)
                  );
                }
                return (
                  <React.Fragment key={idx}>
                    {idx > 0 && (
                      <div className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-700 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                        <Coffee className="h-3 w-3" /> Break {formatMinutes(gapMin)}
                      </div>
                    )}
                    <div className="flex items-center gap-2.5 rounded-xl border border-slate-200/90 bg-slate-50/70 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950/60">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-indigo-100 text-[10px] font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                        {idx + 1}
                      </span>
                      <span className="tabular-nums font-semibold text-slate-800 dark:text-slate-100">
                        {formatTimeShort(s.check_in)}
                      </span>
                      <span className="text-slate-400">→</span>
                      <span className="tabular-nums font-semibold text-slate-800 dark:text-slate-100">
                        {s.check_out ? formatTimeShort(s.check_out) : "Active"}
                      </span>
                      {s.duration_minutes != null && (
                        <span className="tabular-nums text-[10px] text-slate-500 dark:text-slate-400">
                          ({formatMinutes(s.duration_minutes)})
                        </span>
                      )}
                    </div>
                  </React.Fragment>
                );
              })}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Monthly KPI Summary */}
      <div className="grid gap-4 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
        <StatCard label="Present" value={monthlyStats.present} icon={CheckCircle2} tone="emerald" />
        <StatCard label="WFH" value={monthlyStats.wfh} icon={Home} tone="sky" />
        <StatCard label="Absent" value={monthlyStats.absent} icon={XCircle} tone="rose" />
        <StatCard label="Break Time" value={formatMinutes(monthlyStats.totalBreakMin)} icon={Coffee} tone="amber" />
        <StatCard label="Late Days" value={monthlyStats.late} icon={AlertTriangle} tone="rose" />
        <StatCard label="Total Hours" value={`${monthlyStats.totalHours}h`} icon={Timer} tone="indigo" />
      </div>

      {/* Monthly Calendar / All Records */}
      <Card>
        <CardHeader className="flex-wrap gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <CardTitle>{monthLabel}</CardTitle>
            <Button size="sm" variant="outline" onClick={goToday}>
              Today
            </Button>
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-800 dark:bg-slate-950">
              <button
                type="button"
                onClick={() => setMonthView("calendar")}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-semibold transition-all ${
                  monthView === "calendar"
                    ? "bg-white text-indigo-700 shadow-2xs dark:bg-slate-800 dark:text-indigo-300"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                }`}
              >
                <Calendar className="h-3 w-3" /> Calendar
              </button>
              <button
                type="button"
                onClick={() => setMonthView("table")}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-semibold transition-all ${
                  monthView === "table"
                    ? "bg-white text-indigo-700 shadow-2xs dark:bg-slate-800 dark:text-indigo-300"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                }`}
              >
                <List className="h-3 w-3" /> All Records
              </button>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <div className="hidden flex-wrap items-center gap-3 text-[11px] text-slate-500 xl:flex">
              {Object.values(CELL_STATUS_STYLE).map((st) => (
                <span key={st.label} className="inline-flex items-center gap-1.5">
                  <span className={`h-2 w-2 rounded-full ${st.dot}`} />
                  {st.label}
                </span>
              ))}
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-teal-500" />
                Holiday
              </span>
            </div>
            <div className="flex items-center gap-1">
              <Button size="sm" variant="outline" onClick={() => shiftMonth(-1)} aria-label="Previous month">
                <ChevronLeft className="h-3.5 w-3.5" />
              </Button>
              <Button size="sm" variant="outline" onClick={() => shiftMonth(1)} aria-label="Next month">
                <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {monthView === "calendar" ? (
            <>
              <div className="mb-2 grid grid-cols-7 gap-2 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
                  <div key={d}>{d}</div>
                ))}
              </div>
              <div className="grid grid-cols-7 gap-2">
                {calendarCells.map((cell) => {
                  if (cell.empty) {
                    return <div key={cell.key} className="min-h-22 rounded-xl bg-slate-50/40 dark:bg-slate-950/30" />;
                  }
                  const style = cell.record ? CELL_STATUS_STYLE[cell.record.status] : null;
                  return (
                    <div
                      key={cell.key}
                      className={`flex min-h-22 flex-col justify-between rounded-xl border p-2.5 text-xs transition-all hover:shadow-xs ${
                        cell.isToday ? "ring-2 ring-indigo-500 ring-offset-1 dark:ring-offset-slate-900" : ""
                      } ${
                        cell.holiday
                          ? "border-teal-200 bg-teal-50/40 dark:border-teal-900 dark:bg-teal-950/20"
                          : style
                          ? style.bg
                          : cell.isWeekend
                          ? "border-slate-100 bg-slate-50/80 dark:border-slate-800/60 dark:bg-slate-950/60"
                          : "border-slate-200/80 bg-white dark:border-slate-800 dark:bg-slate-900"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span
                          className={`tabular-nums inline-flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
                            cell.isToday
                              ? "bg-indigo-600 text-white"
                              : "text-slate-700 dark:text-slate-200"
                          }`}
                        >
                          {cell.day}
                        </span>
                        {style && <span className={`h-2 w-2 rounded-full ${style.dot}`} title={style.label} />}
                      </div>

                      <div className="mt-1.5 space-y-1">
                        {cell.holiday && (
                          <p className="truncate text-[10px] font-semibold text-teal-700 dark:text-teal-300">
                            {cell.holiday.name}
                          </p>
                        )}
                        {cell.record && (
                          <>
                            <div className="flex flex-wrap items-center gap-1">
                              <Badge tone={statusTone(cell.record.status)} className="text-[9px] px-1.5 py-0">
                                {cell.record.status}
                              </Badge>
                              {cell.record.is_late && (
                                <span className="text-[9px] font-semibold text-rose-600 dark:text-rose-400">
                                  +{cell.record.late_minutes}m
                                </span>
                              )}
                            </div>
                            <p className="tabular-nums text-[10px] text-slate-500 dark:text-slate-400">
                              {formatTimeShort(cell.record.check_in)}–{cell.record.check_out ? formatTimeShort(cell.record.check_out) : "Now"}
                            </p>
                            <p className="tabular-nums text-[10px] text-slate-500 dark:text-slate-400">
                              {cell.record.working_hours}h
                              {cell.record.break_minutes > 0 ? ` · Brk ${formatMinutes(cell.record.break_minutes)}` : ""}
                            </p>
                          </>
                        )}
                        {!cell.record && !cell.holiday && cell.isWeekend && (
                          <p className="text-[10px] text-slate-400">Week Off</p>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50/80 text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <tr>
                    <th className="px-3 py-2.5">Date</th>
                    <th className="px-3 py-2.5">Day</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Mode</th>
                    <th className="px-3 py-2.5">Login Time</th>
                    <th className="px-3 py-2.5">Check-Out Time</th>
                    <th className="px-3 py-2.5">Break Time</th>
                    <th className="px-3 py-2.5 text-right">Worked</th>
                    <th className="px-3 py-2.5">Punctuality</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                  {calendarCells
                    .filter((c) => !c.empty)
                    .map((cell) => {
                      const dayName = new Date(viewYear, viewMonth - 1, cell.day).toLocaleDateString("en-US", {
                        weekday: "short",
                      });
                      const r = cell.record;
                      return (
                        <tr
                          key={cell.key}
                          className={`${
                            cell.isToday
                              ? "bg-indigo-50/50 dark:bg-indigo-950/30"
                              : cell.isWeekend
                              ? "bg-slate-50/50 dark:bg-slate-950/30"
                              : "hover:bg-slate-50/70 dark:hover:bg-slate-800/30"
                          }`}
                        >
                          <td className="tabular-nums px-3 py-2.5 font-medium text-slate-800 dark:text-slate-200 whitespace-nowrap">
                            {cell.key}
                            {cell.isToday && (
                              <span className="ml-1.5 rounded bg-indigo-600 px-1.5 py-0.5 text-[9px] font-semibold text-white">
                                Today
                              </span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-slate-500">{dayName}</td>
                          <td className="px-3 py-2.5">
                            {r ? (
                              <Badge tone={statusTone(r.status)}>{r.status}</Badge>
                            ) : cell.holiday ? (
                              <Badge tone="emerald">{cell.holiday.name}</Badge>
                            ) : cell.isWeekend ? (
                              <span className="text-slate-400">Week Off</span>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-slate-600 dark:text-slate-300">{r?.work_mode || "—"}</td>
                          <td className="tabular-nums px-3 py-2.5 font-medium text-slate-700 dark:text-slate-200">
                            {r ? formatTimeShort(r.check_in) : "—"}
                          </td>
                          <td className="tabular-nums px-3 py-2.5 font-medium text-slate-700 dark:text-slate-200">
                            {r ? (r.check_out ? formatTimeShort(r.check_out) : "Active") : "—"}
                          </td>
                          <td className="tabular-nums px-3 py-2.5 text-amber-700 dark:text-amber-300">
                            {r ? formatMinutes(r.break_minutes) : "—"}
                          </td>
                          <td className="tabular-nums px-3 py-2.5 text-right font-semibold text-slate-800 dark:text-slate-100">
                            {r ? `${r.working_hours}h` : "—"}
                          </td>
                          <td className="px-3 py-2.5">
                            {r ? (
                              r.is_late ? (
                                <Badge tone="rose">Late {r.late_minutes}m</Badge>
                              ) : (
                                <Badge tone="emerald">On time</Badge>
                              )
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      );
                    })}
                </tbody>
                <tfoot className="border-t-2 border-slate-200 bg-slate-50 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950">
                  <tr>
                    <td colSpan={6} className="px-3 py-2.5 text-slate-600 dark:text-slate-300">
                      Monthly Totals ({monthLabel})
                    </td>
                    <td className="tabular-nums px-3 py-2.5 text-amber-700 dark:text-amber-300">
                      {formatMinutes(monthlyStats.totalBreakMin)}
                    </td>
                    <td className="tabular-nums px-3 py-2.5 text-right text-indigo-700 dark:text-indigo-300">
                      {monthlyStats.totalHours}h
                    </td>
                    <td className="px-3 py-2.5 text-slate-500">{monthlyStats.late} late day(s)</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Modal open={corrOpen} onClose={() => setCorrOpen(false)} title="Submit Attendance Correction Request">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            const dt = fd.get("date");
            corrMut.mutate({
              date: dt,
              requested_check_in: `${dt}T${fd.get("in_time")}:00`,
              requested_check_out: fd.get("out_time") ? `${dt}T${fd.get("out_time")}:00` : null,
              requested_work_mode: fd.get("work_mode"),
              reason: fd.get("reason"),
            });
          }}
          className="space-y-4"
        >
          <Input label="Date" name="date" type="date" required />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Check-in Time" name="in_time" type="time" defaultValue="09:30" required />
            <Input label="Check-out Time" name="out_time" type="time" defaultValue="18:30" />
          </div>
          <Select label="Work Mode" name="work_mode" defaultValue="OFFICE">
            <option value="OFFICE">Office</option>
            <option value="WFH">WFH</option>
            <option value="REMOTE">Remote</option>
          </Select>
          <Textarea label="Reason" name="reason" required placeholder="Explain missed punch or correction..." />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCorrOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={corrMut.isPending}>Submit Request</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
