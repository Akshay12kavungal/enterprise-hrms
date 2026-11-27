import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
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
  Textarea,
  statusTone,
} from "../../components/ui";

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

  return (
    <div className="space-y-6">
      <PageHeader
        title="Work From Home Requests"
        subtitle="Apply and approve remote / WFH schedules"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Request WFH</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "employee_name", header: "Employee" },
            { key: "start_date", header: "From", render: (r) => formatDate(r.start_date) },
            { key: "end_date", header: "To", render: (r) => formatDate(r.end_date) },
            { key: "reason", header: "Reason" },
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
          <Textarea label="Reason" name="reason" required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Submit WFH Request</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
