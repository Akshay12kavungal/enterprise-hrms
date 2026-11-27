import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, ShieldCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Select } from "../../components/ui";

export function UsersPermissionsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["users"], queryFn: async () => (await api.get("/users/")).data });

  const toggleUser = useMutation({
    mutationFn: ({ id, active }) => api.post(`/users/${id}/${active ? "deactivate" : "activate"}/`, {}),
    onSuccess: (_, v) => {
      toast.success(v.active ? "User account deactivated." : "User account activated.");
      qc.invalidateQueries({ queryKey: ["users"] });
    },
  });

  const createUser = useMutation({
    mutationFn: (p) => api.post("/users/", p),
    onSuccess: () => {
      toast.success("User account created.");
      qc.invalidateQueries({ queryKey: ["users"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Users & Role Permissions"
        subtitle="Manage account activation and RBAC role assignments"
        actions={
          hasRole("SUPER_ADMIN") && (
            <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Create User</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "full_name", header: "User", render: (r) => <div><p className="font-medium">{r.full_name}</p><p className="text-xs text-slate-500">{r.email}</p></div> },
            {
              key: "assigned_roles",
              header: "Roles",
              render: (r) => (
                <div className="flex flex-wrap gap-1">
                  {(r.assigned_roles || []).map((rc) => (
                    <Badge key={rc} tone="indigo"><ShieldCheck className="mr-1 h-3 w-3" />{rc}</Badge>
                  ))}
                </div>
              ),
            },
            { key: "is_active", header: "Status", render: (r) => <Badge tone={r.is_active ? "emerald" : "rose"}>{r.is_active ? "Active" : "Deactivated"}</Badge> },
            {
              key: "actions",
              header: "",
              render: (r) =>
                hasRole("SUPER_ADMIN") && (
                  <Button size="sm" variant="outline" onClick={() => toggleUser.mutate({ id: r.id, active: r.is_active })}>
                    {r.is_active ? "Deactivate" : "Activate"}
                  </Button>
                ),
            },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create System User">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createUser.mutate({
              email: fd.get("email"),
              first_name: fd.get("first_name"),
              last_name: fd.get("last_name"),
              password: fd.get("password"),
              role_codes: [fd.get("role")],
            });
          }}
          className="space-y-3"
        >
          <Input label="Email" name="email" type="email" required />
          <div className="grid grid-cols-2 gap-3">
            <Input label="First Name" name="first_name" required />
            <Input label="Last Name" name="last_name" />
          </div>
          <Input label="Temporary Password" name="password" type="password" required />
          <Select label="Role" name="role" defaultValue="EMPLOYEE">
            <option value="EMPLOYEE">Employee</option>
            <option value="MANAGER">Manager</option>
            <option value="HR_ADMIN">HR Admin</option>
            <option value="PAYROLL_ADMIN">Payroll Admin</option>
            <option value="SUPER_ADMIN">Super Admin</option>
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Account</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
