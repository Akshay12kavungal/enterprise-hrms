import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Clock, Plus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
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
  Textarea,
  statusTone,
} from "../../components/ui";

export function AttendanceOverviewPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [workMode, setWorkMode] = useState("OFFICE");
  const [corrOpen, setCorrOpen] = useState(false);
  const now = new Date();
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
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const checkOut = useMutation({
    mutationFn: () => api.post("/attendance/check-out/", {}),
    onSuccess: () => {
      toast.success("Checked out for today.");
      qc.invalidateQueries({ queryKey: ["attendance-today"] });
      qc.invalidateQueries({ queryKey: ["attendance-calendar"] });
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
        isWeekend: weekday >= 5,
        record: recMap[iso],
        holiday: holMap[iso],
      });
    }
    return cells;
  }, [calendarData, viewMonth, viewYear]);

  const shiftMonth = (delta) => {
    const dt = new Date(viewYear, viewMonth - 1 + delta, 1);
    setViewYear(dt.getFullYear());
    setViewMonth(dt.getMonth() + 1);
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

      <Card>
        <CardContent className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-medium text-slate-500">Today's Status ({formatDate(todayData?.date)})</p>
            <div className="mt-1.5 flex items-center gap-2">
              <Badge tone={statusTone(rec?.status || "DEFAULT")}>{rec?.status || "Not Checked In"}</Badge>
              {rec?.work_mode && <Badge tone="indigo">{rec.work_mode}</Badge>}
              {rec?.is_late && <Badge tone="rose">Late ({rec.late_minutes}m)</Badge>}
            </div>
            {rec?.check_in && (
              <p className="tabular-nums mt-1.5 text-xs text-slate-500">
                In: {new Date(rec.check_in).toLocaleTimeString()} · Out:{" "}
                {rec.check_out ? new Date(rec.check_out).toLocaleTimeString() : "—"} · Hours: {rec.working_hours}h
              </p>
            )}
          </div>
          <div className="flex items-center gap-2">
            {!rec?.check_in && (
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
                          : "text-slate-500"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <Button onClick={() => checkIn.mutate()} disabled={checkIn.isPending}>
                  <Clock className="h-4 w-4" /> Check In
                </Button>
              </>
            )}
            {rec?.check_in && !rec?.check_out && (
              <Button variant="outline" onClick={() => checkOut.mutate()} disabled={checkOut.isPending}>
                Check Out
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Monthly Attendance Calendar — {monthLabel}</CardTitle>
          <div className="flex items-center gap-1">
            <Button size="sm" variant="outline" onClick={() => shiftMonth(-1)}><ChevronLeft className="h-3.5 w-3.5" /></Button>
            <Button size="sm" variant="outline" onClick={() => shiftMonth(1)}><ChevronRight className="h-3.5 w-3.5" /></Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="mb-2 grid grid-cols-7 gap-2 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <div key={d}>{d}</div>)}
          </div>
          <div className="grid grid-cols-7 gap-2">
            {calendarCells.map((cell) =>
              cell.empty ? (
                <div key={cell.key} className="min-h-20 rounded-lg bg-slate-50/40 dark:bg-slate-950/30" />
              ) : (
                <div
                  key={cell.key}
                  className={`min-h-20 rounded-xl border p-2 text-xs transition-colors ${
                    cell.holiday
                      ? "border-emerald-200 bg-emerald-50/40 dark:border-emerald-900 dark:bg-emerald-950/20"
                      : cell.isWeekend
                        ? "border-slate-100 bg-slate-50/80 dark:border-slate-800/60 dark:bg-slate-950/60"
                        : "border-slate-200/80 bg-white dark:border-slate-800 dark:bg-slate-900"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="tabular-nums font-semibold text-slate-700 dark:text-slate-200">{cell.day}</span>
                    {cell.record && <Badge tone={statusTone(cell.record.status)}>{cell.record.status}</Badge>}
                  </div>
                  {cell.holiday && <p className="mt-1 truncate text-[10px] font-medium text-emerald-700 dark:text-emerald-300">{cell.holiday.name}</p>}
                  {cell.record && <p className="tabular-nums mt-1.5 text-[11px] text-slate-500">{cell.record.working_hours}h · {cell.record.work_mode}</p>}
                  {!cell.record && !cell.holiday && cell.isWeekend && <p className="mt-2 text-[10px] text-slate-400">Week Off</p>}
                </div>
              )
            )}
          </div>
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
            <Button type="submit">Submit Request</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
