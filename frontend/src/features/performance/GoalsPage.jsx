import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, statusTone } from "../../components/ui";

export function GoalsPage() {
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["goals"], queryFn: async () => (await api.get("/performance/goals/")).data });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/performance/goals/", payload),
    onSuccess: () => {
      toast.success("Goal saved.");
      qc.invalidateQueries({ queryKey: ["goals"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Employee Goals & KPIs"
        subtitle="Track OKRs, measurable KPIs, and progress across review cycles"
        actions={
          user?.employee_id && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Add Goal</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "employee_name", header: "Employee" },
            { key: "title", header: "Goal" },
            { key: "kpi_metric", header: "KPI Metric" },
            { key: "weightage", header: "Weightage", render: (r) => `${r.weightage}%` },
            { key: "progress_percent", header: "Progress", render: (r) => `${r.progress_percent}%` },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create Goal / KPI">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              employee: user.employee_id,
              title: fd.get("title"),
              kpi_metric: fd.get("kpi_metric"),
              weightage: fd.get("weightage") || "25",
              progress_percent: Number(fd.get("progress_percent") || 0),
            });
          }}
          className="space-y-4"
        >
          <Input label="Goal Title" name="title" required />
          <Input label="KPI Metric" name="kpi_metric" required />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Weightage (%)" name="weightage" type="number" defaultValue="25" />
            <Input label="Progress (%)" name="progress_percent" type="number" defaultValue="0" />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Save Goal</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
