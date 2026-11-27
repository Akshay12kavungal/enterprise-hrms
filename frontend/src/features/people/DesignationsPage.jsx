import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader } from "../../components/ui";

export function DesignationsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["designations"],
    queryFn: async () => (await api.get("/organization/designations/?page_size=100")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/organization/designations/", payload),
    onSuccess: () => {
      toast.success("Designation created.");
      qc.invalidateQueries({ queryKey: ["designations"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Designations & Job Levels"
        subtitle="Standardized role titles and hierarchy bands"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Add Designation</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "code", header: "Code", render: (r) => <span className="font-mono text-xs">{r.code}</span> },
            { key: "title", header: "Title" },
            { key: "level", header: "Level", render: (r) => `L${r.level}` },
            { key: "department_name", header: "Department" },
            { key: "is_active", header: "Status", render: (r) => <Badge tone={r.is_active ? "emerald" : "default"}>{r.is_active ? "Active" : "Inactive"}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create Designation">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({ title: fd.get("title"), code: fd.get("code"), level: Number(fd.get("level")) });
          }}
          className="space-y-4"
        >
          <Input label="Title" name="title" required />
          <Input label="Code" name="code" required />
          <Input label="Job Level (1-10)" name="level" type="number" defaultValue="3" required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Save</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
