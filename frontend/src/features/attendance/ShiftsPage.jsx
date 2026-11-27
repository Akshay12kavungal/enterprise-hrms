import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Button, Card, DataTable, Input, Modal, PageHeader } from "../../components/ui";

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
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "code", header: "Code", render: (r) => <span className="font-mono text-xs">{r.code}</span> },
            { key: "name", header: "Shift Name" },
            { key: "start_time", header: "Start" },
            { key: "end_time", header: "End" },
            { key: "grace_period_minutes", header: "Grace (min)" },
            { key: "full_day_hours", header: "Full Day (hrs)" },
          ]}
        />
      </Card>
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
            <Button type="submit">Save Shift</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
