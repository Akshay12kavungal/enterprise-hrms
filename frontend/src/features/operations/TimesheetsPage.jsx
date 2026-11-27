import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Send } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import {
  ApprovalActions,
  Badge,
  Button,
  Card,
  DataTable,
  Input,
  Modal,
  PageHeader,
  Select,
  statusTone,
} from "../../components/ui";

export function TimesheetsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({ queryKey: ["timesheets"], queryFn: async () => (await api.get("/timesheets/entries/")).data });
  const { data: projects } = useQuery({ queryKey: ["projects"], queryFn: async () => (await api.get("/projects/items/?page_size=100")).data });

  const createMut = useMutation({
    mutationFn: (p) => api.post("/timesheets/entries/", p),
    onSuccess: () => {
      toast.success("Timesheet draft saved.");
      qc.invalidateQueries({ queryKey: ["timesheets"] });
      setOpen(false);
    },
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }) => api.post(`/timesheets/entries/${id}/${action}/`, {}),
    onSuccess: (_, v) => {
      toast.success(`Timesheet ${v.action} completed.`);
      qc.invalidateQueries({ queryKey: ["timesheets"] });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Timesheets"
        subtitle="Log billable & non-billable project hours and approve team submissions"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Log Hours</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "date", header: "Date", render: (r) => formatDate(r.date) },
            { key: "employee_name", header: "Employee" },
            { key: "project_name", header: "Project" },
            { key: "hours", header: "Hours", render: (r) => <span className="tabular-nums">{r.hours}</span> },
            { key: "is_billable", header: "Billable", render: (r) => (r.is_billable ? "Yes" : "No") },
            { key: "task_summary", header: "Work Summary" },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Actions",
              render: (r) => (
                <div className="flex gap-1">
                  {r.status === "DRAFT" && (
                    <Button size="sm" variant="outline" onClick={() => actionMut.mutate({ id: r.id, action: "submit" })}>
                      <Send className="h-3 w-3" /> Submit
                    </Button>
                  )}
                  {r.status === "SUBMITTED" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") && (
                    <ApprovalActions
                      onApprove={() => actionMut.mutate({ id: r.id, action: "approve" })}
                      onReject={() => actionMut.mutate({ id: r.id, action: "reject" })}
                    />
                  )}
                </div>
              ),
            },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Log Timesheet Entry">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              project: Number(fd.get("project")),
              date: fd.get("date"),
              hours: fd.get("hours"),
              task_summary: fd.get("task_summary"),
              is_billable: fd.get("is_billable") === "on",
            });
          }}
          className="space-y-4"
        >
          <Select label="Project" name="project" required>
            <option value="">Select Project</option>
            {(projects?.results || []).map((p) => <option key={p.id} value={p.id}>{p.name} ({p.code})</option>)}
          </Select>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Date" name="date" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required />
            <Input label="Hours" name="hours" type="number" step="0.5" min="0.5" max="24" defaultValue="8" required />
          </div>
          <Input label="Task Summary" name="task_summary" required />
          <label className="flex items-center gap-2 text-xs"><input type="checkbox" name="is_billable" defaultChecked /> Billable Hours</label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Save Draft</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
