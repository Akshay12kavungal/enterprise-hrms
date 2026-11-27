import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import { Badge, Card, DataTable, PageHeader, statusTone } from "../../components/ui";

export function AppraisalsPage() {
  const { data: cycles } = useQuery({ queryKey: ["perf-cycles"], queryFn: async () => (await api.get("/performance/cycles/")).data });
  const { data: pips } = useQuery({ queryKey: ["pips"], queryFn: async () => (await api.get("/performance/pips/")).data });

  return (
    <div className="space-y-6">
      <PageHeader title="Appraisal Cycles & PIPs" subtitle="Active review cycles and Performance Improvement Plans" />
      <Card>
        <DataTable
          rows={cycles?.results || []}
          columns={[
            { key: "name", header: "Cycle Name" },
            { key: "start_date", header: "Start", render: (r) => formatDate(r.start_date) },
            { key: "end_date", header: "End", render: (r) => formatDate(r.end_date) },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>
      <Card>
        <DataTable
          emptyText="No active Performance Improvement Plans."
          rows={pips?.results || []}
          columns={[
            { key: "employee_name", header: "Employee" },
            { key: "manager_name", header: "Manager" },
            { key: "start_date", header: "Start", render: (r) => formatDate(r.start_date) },
            { key: "end_date", header: "End", render: (r) => formatDate(r.end_date) },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>
    </div>
  );
}
