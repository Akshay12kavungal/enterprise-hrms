import React from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { AvatarInitials, Card, CardContent, PageHeader } from "../../components/ui";

function OrgNode({ node }) {
  return (
    <div className="ml-4 border-l border-slate-200 pl-4 dark:border-slate-800">
      <div className="my-2 inline-flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
        <AvatarInitials name={node.name} size="sm" />
        <div>
          <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{node.name}</p>
          <p className="text-xs text-slate-500">{node.designation} · {node.department} ({node.employee_id})</p>
        </div>
      </div>
      {node.children?.length > 0 && (
        <div>
          {node.children.map((child) => (
            <OrgNode key={child.id} node={child} />
          ))}
        </div>
      )}
    </div>
  );
}

export function OrgChartPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["org-chart"],
    queryFn: async () => (await api.get("/organization/org-chart/")).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Organization Chart" subtitle="Live reporting hierarchy across the company" />
      <Card>
        <CardContent>
          {isLoading ? (
            <p className="text-sm text-slate-400">Loading reporting tree...</p>
          ) : (data || []).length === 0 ? (
            <p className="text-sm text-slate-400">No hierarchy records yet.</p>
          ) : (
            <div className="space-y-3">
              {data.map((root) => (
                <OrgNode key={root.id} node={root} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
