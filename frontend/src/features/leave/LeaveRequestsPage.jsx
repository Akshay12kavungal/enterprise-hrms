import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, ShieldAlert } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { downloadFile } from "../../lib/download";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import {
  ApprovalActions,
  Badge,
  Button,
  Card,
  DataTable,
  Modal,
  PageHeader,
  Select,
  Textarea,
  statusTone,
} from "../../components/ui";

export function LeaveRequestsPage() {
  const { hasRole, user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [overrideTarget, setOverrideTarget] = useState(null);
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideStatus, setOverrideStatus] = useState("APPROVED");

  const { data, isLoading } = useQuery({
    queryKey: ["leave-requests"],
    queryFn: async () => (await api.get("/leave/requests/")).data,
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action, payload }) => api.post(`/leave/requests/${id}/${action}/`, payload || {}),
    onSuccess: (_, v) => {
      toast.success(`Leave request ${v.action} completed.`);
      qc.invalidateQueries({ queryKey: ["leave-requests"] });
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
      setOverrideTarget(null);
      setOverrideReason("");
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leave Requests & Approvals"
        subtitle="Manage employee leave applications, manager approvals, and HR overrides"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN", "MANAGER") && (
            <Button variant="outline" onClick={() => downloadFile("/leave/export/", "leave_report.csv")}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          )
        }
      />

      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "employee_name", header: "Employee", render: (r) => `${r.employee_name} (${r.employee_code})` },
            { key: "leave_type_code", header: "Type", render: (r) => <Badge tone="indigo">{r.leave_type_code}</Badge> },
            { key: "start_date", header: "Dates", render: (r) => `${formatDate(r.start_date)} – ${formatDate(r.end_date)}` },
            { key: "total_days", header: "Days" },
            { key: "reason", header: "Reason" },
            {
              key: "status",
              header: "Status",
              render: (r) => (
                <div className="flex items-center gap-1">
                  <Badge tone={statusTone(r.status)}>{r.status}</Badge>
                  {r.is_hr_override && <Badge tone="amber">HR Override</Badge>}
                </div>
              ),
            },
            {
              key: "actions",
              header: "Actions",
              render: (r) => (
                <div className="flex flex-wrap gap-1">
                  {r.status === "PENDING" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") && (
                    <ApprovalActions
                      onApprove={() => actionMut.mutate({ id: r.id, action: "approve" })}
                      onReject={() => actionMut.mutate({ id: r.id, action: "reject" })}
                    />
                  )}
                  {(r.status === "PENDING" || r.status === "APPROVED") && r.employee === user?.employee_id && (
                    <Button size="sm" variant="outline" onClick={() => actionMut.mutate({ id: r.id, action: "cancel" })}>
                      Cancel
                    </Button>
                  )}
                  {hasRole("SUPER_ADMIN", "HR_ADMIN") && (
                    <Button size="sm" variant="ghost" onClick={() => setOverrideTarget(r)}>
                      <ShieldAlert className="h-3.5 w-3.5" /> Override
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Modal open={!!overrideTarget} onClose={() => setOverrideTarget(null)} title="HR Leave Status Override">
        <div className="space-y-4">
          <p className="text-xs text-slate-500">
            Overriding leave for <b>{overrideTarget?.employee_name}</b> ({overrideTarget?.total_days} days) is logged in the audit trail.
          </p>
          <Select label="New Status" value={overrideStatus} onChange={(e) => setOverrideStatus(e.target.value)}>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
            <option value="CANCELLED">Cancelled</option>
          </Select>
          <Textarea label="Audit Override Reason" value={overrideReason} onChange={(e) => setOverrideReason(e.target.value)} required />
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setOverrideTarget(null)}>Cancel</Button>
            <Button
              onClick={() =>
                actionMut.mutate({
                  id: overrideTarget.id,
                  action: "hr-override",
                  payload: { status: overrideStatus, override_reason: overrideReason },
                })
              }
            >
              Confirm Override
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
