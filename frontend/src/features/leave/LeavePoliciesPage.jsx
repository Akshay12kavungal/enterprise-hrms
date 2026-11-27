import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, CardHeader, CardTitle, DataTable, PageHeader } from "../../components/ui";

export function LeavePoliciesPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const { data: policies } = useQuery({ queryKey: ["leave-policies"], queryFn: async () => (await api.get("/leave/policies/")).data });
  const { data: types } = useQuery({ queryKey: ["leave-types"], queryFn: async () => (await api.get("/leave/types/")).data });

  const accrueMut = useMutation({
    mutationFn: () => api.post("/leave/balances/accrue/", {}),
    onSuccess: (res) => {
      toast.success(res.data.detail);
      qc.invalidateQueries({ queryKey: ["leave-balances"] });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leave Types & Policies"
        subtitle="Accrual rules, eligibility thresholds, and carry-forward limits"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <Button onClick={() => accrueMut.mutate()} disabled={accrueMut.isPending}>Run Leave Accrual</Button>
          )
        }
      />
      <Card>
        <CardHeader><CardTitle>Active Leave Policies</CardTitle></CardHeader>
        <DataTable
          rows={policies?.results || []}
          columns={[
            { key: "name", header: "Policy Name" },
            { key: "leave_type_code", header: "Leave Code", render: (r) => <Badge tone="indigo">{r.leave_type_code}</Badge> },
            { key: "annual_quota", header: "Annual Quota" },
            { key: "accrual_frequency", header: "Frequency" },
            { key: "accrual_amount", header: "Accrual Amount" },
            { key: "max_carry_forward", header: "Max Carry Forward" },
          ]}
        />
      </Card>
      <Card>
        <CardHeader><CardTitle>Configured Leave Types</CardTitle></CardHeader>
        <DataTable
          rows={types?.results || []}
          columns={[
            { key: "code", header: "Code" },
            { key: "name", header: "Name" },
            { key: "is_paid", header: "Paid", render: (r) => (r.is_paid ? "Yes" : "Unpaid (LOP)") },
            { key: "allow_half_day", header: "Half Day", render: (r) => (r.allow_half_day ? "Allowed" : "No") },
          ]}
        />
      </Card>
    </div>
  );
}
