import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Clock, Plus, ShieldCheck, Timer } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, CardContent, Input, Modal, PageHeader } from "../../components/ui";

export function ShiftsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["shifts"],
    queryFn: async () => (await api.get("/organization/shifts/?page_size=50")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/organization/shifts/", payload),
    onSuccess: () => {
      toast.success("Shift created.");
      qc.invalidateQueries({ queryKey: ["shifts"] });
      setOpen(false);
    },
  });

  const shifts = data?.results || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Work Shifts & Schedules"
        subtitle="Configured shift timings, grace periods, and full-day hour rules"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Add Shift</Button>
          )
        }
      />

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-40 animate-pulse rounded-xl bg-slate-200/70 dark:bg-slate-800" />
          ))}
        </div>
      ) : shifts.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12 text-center">
            <Clock className="mb-2 h-6 w-6 text-slate-400" />
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">No shifts configured yet</p>
            <p className="mt-1 text-xs text-slate-500">Add a work shift to track check-in grace periods and hours.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shifts.map((s) => (
            <Card key={s.id} className="transition-all hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md dark:hover:border-indigo-700">
              <CardContent className="space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
                      <Clock className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{s.name}</h3>
                      <span className="font-mono text-[11px] text-slate-400">{s.code}</span>
                    </div>
                  </div>
                  {s.is_default && <Badge tone="emerald">Default</Badge>}
                </div>

                <div className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/80 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <div>
                    <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Start</p>
                    <p className="tabular-nums text-sm font-bold text-slate-900 dark:text-white">
                      {String(s.start_time || "").slice(0, 5)}
                    </p>
                  </div>
                  <ArrowRight className="h-4 w-4 text-indigo-400" />
                  <div className="text-right">
                    <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">End</p>
                    <p className="tabular-nums text-sm font-bold text-slate-900 dark:text-white">
                      {String(s.end_time || "").slice(0, 5)}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-2 text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
                    <ShieldCheck className="h-3.5 w-3.5 text-amber-500" />
                    <span>Grace: <strong>{s.grace_period_minutes}m</strong></span>
                  </div>
                  <div className="flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-2 text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
                    <Timer className="h-3.5 w-3.5 text-sky-500" />
                    <span>Full Day: <strong>{s.full_day_hours}h</strong></span>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Create Shift">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              name: fd.get("name"),
              code: fd.get("code"),
              start_time: fd.get("start_time"),
              end_time: fd.get("end_time"),
              grace_period_minutes: Number(fd.get("grace")),
            });
          }}
          className="space-y-4"
        >
          <Input label="Shift Name" name="name" required />
          <Input label="Code" name="code" required />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Start Time" name="start_time" type="time" defaultValue="09:30" required />
            <Input label="End Time" name="end_time" type="time" defaultValue="18:30" required />
          </div>
          <Input label="Grace Period (Minutes)" name="grace" type="number" defaultValue="15" />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createMut.isPending}>Save Shift</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
