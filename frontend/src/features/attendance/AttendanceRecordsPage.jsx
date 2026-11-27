import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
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
  CardHeader,
  CardTitle,
  DataTable,
  PageHeader,
  statusTone,
} from "../../components/ui";

export function AttendanceRecordsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();

  const { data: recordsData, isLoading } = useQuery({
    queryKey: ["attendance-records"],
    queryFn: async () => (await api.get("/attendance/records/")).data,
  });
  const { data: correctionsData } = useQuery({
    queryKey: ["attendance-corrections"],
    queryFn: async () => (await api.get("/attendance/corrections/")).data,
  });

  const approveCorr = useMutation({
    mutationFn: ({ id, approve }) =>
      api.post(`/attendance/corrections/${id}/${approve ? "approve" : "reject"}/`, {}),
    onSuccess: (_, vars) => {
      toast.success(vars.approve ? "Correction approved." : "Correction rejected.");
      qc.invalidateQueries({ queryKey: ["attendance-corrections"] });
      qc.invalidateQueries({ queryKey: ["attendance-records"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Attendance Records & Corrections"
        subtitle="Daily attendance logs and missed-punch approvals"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN", "MANAGER") && (
            <Button variant="outline" onClick={() => downloadFile("/attendance/export/", "attendance_report.csv")}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          )
        }
      />
      <Card>
        <CardHeader><CardTitle>Daily Attendance Logs</CardTitle></CardHeader>
        <DataTable
          loading={isLoading}
          rows={recordsData?.results || []}
          columns={[
            { key: "date", header: "Date", render: (r) => formatDate(r.date) },
            { key: "employee_name", header: "Employee", render: (r) => `${r.employee_name} (${r.employee_code})` },
            { key: "work_mode", header: "Mode" },
            { key: "working_hours", header: "Hours", render: (r) => <span className="tabular-nums">{r.working_hours}h</span> },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            { key: "is_late", header: "Punctuality", render: (r) => (r.is_late ? <Badge tone="rose">Late {r.late_minutes}m</Badge> : <Badge tone="emerald">On time</Badge>) },
          ]}
        />
      </Card>

      <Card>
        <CardHeader><CardTitle>Correction Requests</CardTitle></CardHeader>
        <DataTable
          rows={correctionsData?.results || []}
          columns={[
            { key: "employee_name", header: "Employee" },
            { key: "date", header: "Date", render: (r) => formatDate(r.date) },
            { key: "reason", header: "Reason" },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Actions",
              render: (r) =>
                r.status === "PENDING" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") ? (
                  <ApprovalActions
                    onApprove={() => approveCorr.mutate({ id: r.id, approve: true })}
                    onReject={() => approveCorr.mutate({ id: r.id, approve: false })}
                  />
                ) : null,
            },
          ]}
        />
      </Card>
    </div>
  );
}
