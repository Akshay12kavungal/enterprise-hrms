import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, statusTone } from "../../components/ui";

export function ProjectsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["projects"], queryFn: async () => (await api.get("/projects/items/")).data });

  const createMut = useMutation({
    mutationFn: (p) => api.post("/projects/items/", p),
    onSuccess: () => {
      toast.success("Project created.");
      qc.invalidateQueries({ queryKey: ["projects"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects & Client Allocations"
        subtitle="Active client engagements, internal initiatives, and team staffing"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> New Project</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "code", header: "Code", render: (r) => <span className="font-mono text-xs">{r.code}</span> },
            { key: "name", header: "Project" },
            { key: "client_name", header: "Client" },
            { key: "manager_name", header: "Lead" },
            { key: "member_count", header: "Members" },
            { key: "is_billable", header: "Billing", render: (r) => <Badge tone={r.is_billable ? "emerald" : "default"}>{r.is_billable ? "Billable" : "Non-Billable"}</Badge> },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create Project">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              code: fd.get("code"),
              name: fd.get("name"),
              client_name: fd.get("client_name"),
              start_date: fd.get("start_date"),
              is_billable: fd.get("is_billable") === "on",
            });
          }}
          className="space-y-4"
        >
          <Input label="Project Code" name="code" required />
          <Input label="Project Name" name="name" required />
          <Input label="Client Name" name="client_name" defaultValue="Internal" />
          <Input label="Start Date" name="start_date" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required />
          <label className="flex items-center gap-2 text-xs"><input type="checkbox" name="is_billable" defaultChecked /> Billable Project</label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Project</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
