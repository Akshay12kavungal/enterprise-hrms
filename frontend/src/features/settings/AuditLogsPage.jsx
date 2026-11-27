import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { Badge, Card, DataTable, PageHeader, statusTone } from "../../components/ui";

export function AuditLogsPage() {
  const { data, isLoading } = useQuery({ queryKey: ["audit-logs"], queryFn: async () => (await api.get("/audit-logs/")).data });

  return (
    <div className="space-y-6">
      <PageHeader title="Audit Logs" subtitle="Immutable security & compliance log for sensitive data, payroll, and workflow actions" />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "created_at", header: "Timestamp", render: (r) => new Date(r.created_at).toLocaleString() },
            { key: "actor_email", header: "Actor" },
            { key: "module", header: "Module", render: (r) => <Badge tone="indigo">{r.module}</Badge> },
            { key: "action", header: "Action", render: (r) => <Badge tone={statusTone(r.action)}>{r.action}</Badge> },
            { key: "description", header: "Details" },
          ]}
        />
      </Card>
    </div>
  );
}
