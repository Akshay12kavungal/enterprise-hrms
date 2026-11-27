import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader } from "../../components/ui";

export function DepartmentsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["departments"],
    queryFn: async () => (await api.get("/organization/departments/?page_size=100")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/organization/departments/", payload),
    onSuccess: () => {
      toast.success("Department created.");
      qc.invalidateQueries({ queryKey: ["departments"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Departments"
        subtitle="Company business units and reporting heads"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Add Department</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "code", header: "Code", render: (r) => <span className="font-mono text-xs">{r.code}</span> },
            { key: "name", header: "Department Name" },
            { key: "head_name", header: "Department Head" },
            { key: "employee_count", header: "Headcount" },
            { key: "is_active", header: "Status", render: (r) => <Badge tone={r.is_active ? "emerald" : "default"}>{r.is_active ? "Active" : "Inactive"}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create Department">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({ name: fd.get("name"), code: fd.get("code"), description: fd.get("description") });
          }}
          className="space-y-4"
        >
          <Input label="Department Name" name="name" required />
          <Input label="Code" name="code" required placeholder="e.g. DATA" />
          <Input label="Description" name="description" />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Save</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
