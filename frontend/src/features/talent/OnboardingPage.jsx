import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare, Square } from "lucide-react";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import { Badge, Card, CardContent, CardHeader, CardTitle, PageHeader, statusTone } from "../../components/ui";

export function OnboardingPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["onboarding"], queryFn: async () => (await api.get("/onboarding/checklists/")).data });

  const toggleMut = useMutation({
    mutationFn: (taskId) => api.post(`/onboarding/tasks/${taskId}/toggle/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["onboarding"] }),
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Employee Onboarding" subtitle="Track joining formalities, document verification, and IT provisioning checklists" />
      {isLoading ? (
        <p className="text-sm text-slate-400">Loading checklists...</p>
      ) : (data?.results || []).length === 0 ? (
        <Card><CardContent className="text-sm text-slate-500">No active onboarding checklists.</CardContent></Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          {data.results.map((cl) => (
            <Card key={cl.id}>
              <CardHeader>
                <div>
                  <CardTitle>{cl.employee_name} ({cl.employee_code})</CardTitle>
                  <p className="text-xs text-slate-500">{cl.department_name} · Target {formatDate(cl.target_completion_date)}</p>
                </div>
                <Badge tone={statusTone(cl.status)}>{cl.progress_percent}% · {cl.status}</Badge>
              </CardHeader>
              <CardContent className="space-y-2">
                {(cl.tasks || []).map((t) => (
                  <button
                    key={t.id}
                    onClick={() => toggleMut.mutate(t.id)}
                    className="flex w-full items-center gap-3 rounded-lg border border-slate-100 p-2.5 text-left text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                  >
                    {t.is_completed ? (
                      <CheckSquare className="h-4 w-4 shrink-0 text-emerald-600" />
                    ) : (
                      <Square className="h-4 w-4 shrink-0 text-slate-400" />
                    )}
                    <div className="flex-1">
                      <p className={t.is_completed ? "line-through text-slate-400" : "font-medium text-slate-800 dark:text-slate-200"}>
                        {t.title}
                      </p>
                      <p className="text-[11px] text-slate-400">{t.category} · Owner: {t.assigned_role}</p>
                    </div>
                  </button>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
