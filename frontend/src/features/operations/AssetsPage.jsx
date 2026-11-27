import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, RotateCcw } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  CardTitle,
  DataTable,
  Input,
  Modal,
  PageHeader,
  Select,
  statusTone,
} from "../../components/ui";

export function AssetsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [addOpen, setAddOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);

  const { data: items, isLoading } = useQuery({ queryKey: ["assets"], queryFn: async () => (await api.get("/assets/items/")).data });
  const { data: assignments } = useQuery({ queryKey: ["asset-assignments"], queryFn: async () => (await api.get("/assets/assignments/")).data });
  const { data: employees } = useQuery({ queryKey: ["employees-all"], queryFn: async () => (await api.get("/employees/?page_size=100")).data });

  const createAsset = useMutation({
    mutationFn: (p) => api.post("/assets/items/", p),
    onSuccess: () => {
      toast.success("Asset registered.");
      qc.invalidateQueries({ queryKey: ["assets"] });
      setAddOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const assignAsset = useMutation({
    mutationFn: (p) => api.post("/assets/assignments/", p),
    onSuccess: () => {
      toast.success("Asset assigned to employee.");
      qc.invalidateQueries({ queryKey: ["assets"] });
      qc.invalidateQueries({ queryKey: ["asset-assignments"] });
      setAssignOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const returnMut = useMutation({
    mutationFn: (id) => api.post(`/assets/assignments/${id}/return-asset/`, { condition_on_return: "GOOD" }),
    onSuccess: () => {
      toast.success("Asset marked as returned.");
      qc.invalidateQueries({ queryKey: ["assets"] });
      qc.invalidateQueries({ queryKey: ["asset-assignments"] });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="IT & Equipment Assets"
        subtitle="Track company laptops, monitors, serial numbers, and employee allocations"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setAssignOpen(true)}>Assign Asset</Button>
              <Button onClick={() => setAddOpen(true)}><Plus className="h-4 w-4" /> Add Asset</Button>
            </div>
          )
        }
      />
      <Card>
        <CardHeader><CardTitle>Asset Inventory</CardTitle></CardHeader>
        <DataTable
          loading={isLoading}
          rows={items?.results || []}
          columns={[
            { key: "asset_tag", header: "Tag", render: (r) => <span className="font-mono text-xs">{r.asset_tag}</span> },
            { key: "name", header: "Asset" },
            { key: "category", header: "Category" },
            { key: "serial_number", header: "Serial #" },
            { key: "current_assignee", header: "Assigned To", render: (r) => r.current_assignee?.name || "In Stock" },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>

      <Card>
        <CardHeader><CardTitle>Asset Assignments & Returns</CardTitle></CardHeader>
        <DataTable
          rows={assignments?.results || []}
          columns={[
            { key: "asset_tag", header: "Asset Tag" },
            { key: "asset_name", header: "Device" },
            { key: "employee_name", header: "Employee" },
            { key: "assigned_date", header: "Issued", render: (r) => formatDate(r.assigned_date) },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "",
              render: (r) =>
                r.status === "ASSIGNED" && hasRole("SUPER_ADMIN", "HR_ADMIN") ? (
                  <Button size="sm" variant="outline" onClick={() => returnMut.mutate(r.id)}>
                    <RotateCcw className="h-3.5 w-3.5" /> Mark Returned
                  </Button>
                ) : null,
            },
          ]}
        />
      </Card>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Register Company Asset">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createAsset.mutate({
              asset_tag: fd.get("asset_tag"),
              name: fd.get("name"),
              category: fd.get("category"),
              serial_number: fd.get("serial_number"),
            });
          }}
          className="space-y-4"
        >
          <Input label="Asset Tag" name="asset_tag" required placeholder="AST-MBP-009" />
          <Input label="Device Name" name="name" required />
          <Select label="Category" name="category" defaultValue="LAPTOP">
            <option value="LAPTOP">Laptop</option>
            <option value="MONITOR">Monitor</option>
            <option value="PHONE">Mobile Phone</option>
            <option value="ACCESSORY">Accessory</option>
          </Select>
          <Input label="Serial Number" name="serial_number" required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit">Add Asset</Button>
          </div>
        </form>
      </Modal>

      <Modal open={assignOpen} onClose={() => setAssignOpen(false)} title="Assign Asset to Employee">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            assignAsset.mutate({
              asset: Number(fd.get("asset")),
              employee: Number(fd.get("employee")),
              assigned_date: fd.get("assigned_date"),
            });
          }}
          className="space-y-4"
        >
          <Select label="Available Asset" name="asset" required>
            <option value="">Select Available Asset</option>
            {(items?.results || []).filter((a) => a.status === "AVAILABLE").map((a) => (
              <option key={a.id} value={a.id}>{a.asset_tag} — {a.name}</option>
            ))}
          </Select>
          <Select label="Employee" name="employee" required>
            <option value="">Select Employee</option>
            {(employees?.results || []).map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_id})</option>)}
          </Select>
          <Input label="Assigned Date" name="assigned_date" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAssignOpen(false)}>Cancel</Button>
            <Button type="submit">Assign</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
