import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Plus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage } from "../../lib/utils";
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardContent,
  Input,
  Modal,
  PageHeader,
  Select,
  Textarea,
} from "../../components/ui";

const leaveSchema = z
  .object({
    leave_type: z.string().min(1, "Select leave type"),
    start_date: z.string().min(1, "Start date required"),
    end_date: z.string().min(1, "End date required"),
    is_half_day: z.boolean().optional(),
    half_day_session: z.string().optional(),
    reason: z.string().min(3, "Reason is required"),
  })
  .refine((d) => d.end_date >= d.start_date, {
    message: "End date must be on or after start date",
    path: ["end_date"],
  });

export function LeaveDashboardPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [applyOpen, setApplyOpen] = useState(false);
  const [errMsg, setErrMsg] = useState("");
  const year = new Date().getFullYear();

  const { data: balancesData, isLoading } = useQuery({
    queryKey: ["leave-balances", year],
    queryFn: async () => (await api.get(`/leave/balances/?year=${year}&page_size=50`)).data,
  });

  const { data: typesData } = useQuery({
    queryKey: ["leave-types"],
    queryFn: async () => (await api.get("/leave/types/?page_size=50")).data,
  });

  const form = useForm({
    resolver: zodResolver(leaveSchema),
    defaultValues: { is_half_day: false, half_day_session: "FIRST_HALF" },
  });
  const isHalf = form.watch("is_half_day");

  const applyMut = useMutation({
    mutationFn: (vals) =>
      api.post("/leave/requests/", {
        ...vals,
        leave_type: Number(vals.leave_type),
        end_date: vals.is_half_day ? vals.start_date : vals.end_date,
      }),
    onSuccess: () => {
      toast.success("Leave request submitted.");
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
      qc.invalidateQueries({ queryKey: ["leave-requests"] });
      setApplyOpen(false);
      setErrMsg("");
      form.reset();
    },
    onError: (e) => setErrMsg(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leave Dashboard"
        subtitle={`Your leave balances and accruals for ${year}`}
        actions={<Button onClick={() => setApplyOpen(true)}><Plus className="h-4 w-4" /> Apply Leave</Button>}
      />

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-3">
          {[1, 2, 3].map((i) => <div key={i} className="h-32 animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />)}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(balancesData?.results || []).map((b) => (
            <Card key={b.id}>
              <CardContent className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-500">{b.leave_type_name}</span>
                  <Badge tone="indigo">{b.leave_type_code}</Badge>
                </div>
                <p className="tabular-nums text-3xl font-bold text-slate-900 dark:text-slate-100">{b.available}</p>
                <p className="tabular-nums text-xs text-slate-500">
                  Allocated: {b.allocated} · CF: {b.carried_forward} · Used: {b.used} · Pending: {b.pending}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Modal open={applyOpen} onClose={() => setApplyOpen(false)} title="Apply for Leave">
        <div className="mb-3"><AlertBanner tone="error" message={errMsg} /></div>
        <form onSubmit={form.handleSubmit((v) => applyMut.mutate(v))} className="space-y-4">
          <Select label="Leave Type" error={form.formState.errors.leave_type?.message} {...form.register("leave_type")}>
            <option value="">Select Leave Type</option>
            {(typesData?.results || []).map((t) => (
              <option key={t.id} value={t.id}>{t.name} ({t.code})</option>
            ))}
          </Select>
          <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
            <input type="checkbox" {...form.register("is_half_day")} className="rounded" />
            Half-day leave
          </label>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Start Date" type="date" error={form.formState.errors.start_date?.message} {...form.register("start_date")} />
            {!isHalf ? (
              <Input label="End Date" type="date" error={form.formState.errors.end_date?.message} {...form.register("end_date")} />
            ) : (
              <Select label="Half-Day Session" {...form.register("half_day_session")}>
                <option value="FIRST_HALF">First Half</option>
                <option value="SECOND_HALF">Second Half</option>
              </Select>
            )}
          </div>
          <Textarea label="Reason" rows={3} error={form.formState.errors.reason?.message} {...form.register("reason")} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setApplyOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={applyMut.isPending}>{applyMut.isPending ? "Submitting..." : "Submit Leave Request"}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
