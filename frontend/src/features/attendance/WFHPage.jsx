import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, Home, Plus, XCircle } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import {
  ApprovalActions,
  AvatarInitials,
  Badge,
  Button,
  Card,
  DataTable,
  Input,
  Modal,
  PageHeader,
  StatCard,
  Textarea,
  statusTone,
} from "../../components/ui";

function countDays(start, end) {
  if (!start || !end) return 1;
  const s = new Date(start);
  const e = new Date(end);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) return 1;
  return Math.max(1, Math.round((e - s) / 86400000) + 1);
}

export function WFHPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["wfh-requests"],
    queryFn: async () => (await api.get("/attendance/wfh-requests/")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/attendance/wfh-requests/", payload),
    onSuccess: () => {
      toast.success("WFH request submitted.");
      qc.invalidateQueries({ queryKey: ["wfh-requests"] });
      setOpen(false);
    },
  });

  const reviewMut = useMutation({
    mutationFn: ({ id, approve }) =>
      api.post(`/attendance/wfh-requests/${id}/${approve ? "approve" : "reject"}/`, {}),
    onSuccess: (_, v) => {
      toast.success(v.approve ? "WFH approved." : "WFH rejected.");
      qc.invalidateQueries({ queryKey: ["wfh-requests"] });
    },
  });

  const rows = data?.results || [];
  const stats = useMemo(
    () => ({
      total: rows.length,
      pending: rows.filter((r) => r.status === "PENDING").length,
      approved: rows.filter((r) => r.status === "APPROVED").length,
      rejected: rows.filter((r) => r.status === "REJECTED").length,
    }),
    [rows]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Work From Home Requests"
        subtitle="Apply and approve remote / WFH schedules"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Request WFH</Button>}
      />

      <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Requests" value={stats.total} icon={Home} tone="indigo" />
        <StatCard label="Pending Review" value={stats.pending} icon={Clock} tone="amber" />
        <StatCard label="Approved" value={stats.approved} icon={CheckCircle2} tone="emerald" />
        <StatCard label="Rejected" value={stats.rejected} icon={XCircle} tone="rose" />
      </div>

      <Card>
        <DataTable
          loading={isLoading}
          rows={rows}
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
            {
              key: "dates",
              header: "Period",
              render: (r) => (
                <div className="flex items-center gap-2">
                  <span className="tabular-nums text-xs text-slate-700 dark:text-slate-200">
                    {formatDate(r.start_date)} → {formatDate(r.end_date)}
                  </span>
                  <Badge tone="sky" className="text-[10px]">{countDays(r.start_date, r.end_date)}d</Badge>
                </div>
              ),
            },
            {
              key: "reason",
              header: "Reason",
              render: (r) => <span className="block max-w-xs truncate text-slate-600 dark:text-slate-300">{r.reason}</span>,
            },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Actions",
              render: (r) =>
                r.status === "PENDING" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") ? (
                  <ApprovalActions
                    onApprove={() => reviewMut.mutate({ id: r.id, approve: true })}
                    onReject={() => reviewMut.mutate({ id: r.id, approve: false })}
                  />
                ) : null,
            },
          ]}
        />
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="New WFH Request">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              start_date: fd.get("start_date"),
              end_date: fd.get("end_date"),
              reason: fd.get("reason"),
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <Input label="Start Date" name="start_date" type="date" required />
            <Input label="End Date" name="end_date" type="date" required />
          </div>
          <Textarea label="Reason" name="reason" required placeholder="Briefly explain your WFH request..." />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createMut.isPending}>Submit WFH Request</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
