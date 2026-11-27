import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare, Plus, Square } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatCurrency, formatDate } from "../../lib/utils";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, PageHeader, statusTone } from "../../components/ui";

export function ExitManagementPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [fnfTarget, setFnfTarget] = useState(null);

  const { data } = useQuery({ queryKey: ["resignations"], queryFn: async () => (await api.get("/offboarding/resignations/")).data });

  const toggleItem = useMutation({
    mutationFn: (itemId) => api.post(`/offboarding/checklist/${itemId}/toggle/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["resignations"] }),
  });

  const completeExit = useMutation({
    mutationFn: (id) => api.post(`/offboarding/resignations/${id}/complete/`, {}),
    onSuccess: () => {
      toast.success("Exit completed and employee account deactivated.");
      qc.invalidateQueries({ queryKey: ["resignations"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const saveFnf = useMutation({
    mutationFn: (payload) => api.post("/offboarding/settlements/", payload),
    onSuccess: () => {
      toast.success("Full & Final settlement saved.");
      qc.invalidateQueries({ queryKey: ["resignations"] });
      setFnfTarget(null);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Exit Management & Full & Final" subtitle="Verify handover checklists, asset clearance, F&F settlement, and final account deactivation" />
      <div className="grid gap-6 lg:grid-cols-2">
        {(data?.results || []).map((res) => (
          <Card key={res.id}>
            <CardHeader>
              <div>
                <CardTitle>{res.employee_name} ({res.employee_code})</CardTitle>
                <p className="text-xs text-slate-500">LWD: {formatDate(res.approved_last_working_day || res.proposed_last_working_day)}</p>
              </div>
              <Badge tone={statusTone(res.status)}>{res.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="space-y-1.5">
                {(res.checklist_items || []).map((item) => (
                  <button
                    key={item.id}
                    onClick={() => toggleItem.mutate(item.id)}
                    className="flex w-full items-center gap-2.5 rounded-lg border border-slate-100 p-2 text-left text-xs hover:bg-slate-50 dark:border-slate-800"
                  >
                    {item.is_completed ? <CheckSquare className="h-4 w-4 text-emerald-600" /> : <Square className="h-4 w-4 text-slate-400" />}
                    <span className={item.is_completed ? "line-through text-slate-400" : ""}>{item.title}</span>
                  </button>
                ))}
              </div>
              {res.fnf_settlement && (
                <div className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-950">
                  F&F Net Settlement: <b className="tabular-nums">{formatCurrency(res.fnf_settlement.net_settlement)}</b> ({res.fnf_settlement.status})
                </div>
              )}
              <div className="flex flex-wrap gap-2 pt-2">
                {!res.fnf_settlement && hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN") && (
                  <Button size="sm" variant="outline" onClick={() => setFnfTarget(res)}>
                    <Plus className="h-3.5 w-3.5" /> Record F&F
                  </Button>
                )}
                {res.status === "HR_APPROVED" && hasRole("SUPER_ADMIN", "HR_ADMIN") && (
                  <Button size="sm" variant="destructive" onClick={() => completeExit.mutate(res.id)}>
                    Complete Exit & Deactivate User
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Modal open={!!fnfTarget} onClose={() => setFnfTarget(null)} title={`F&F Settlement — ${fnfTarget?.employee_name}`}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            saveFnf.mutate({
              resignation: fnfTarget.id,
              pending_salary: fd.get("pending_salary") || "0",
              leave_encashment: fd.get("leave_encashment") || "0",
              gratuity_payout: fd.get("gratuity_payout") || "0",
              notice_pay_recovery: fd.get("notice_pay_recovery") || "0",
              status: "APPROVED",
            });
          }}
          className="space-y-3"
        >
          <Input label="Pending Salary (INR)" name="pending_salary" type="number" defaultValue="0" />
          <Input label="Leave Encashment (INR)" name="leave_encashment" type="number" defaultValue="0" />
          <Input label="Gratuity Payout (INR)" name="gratuity_payout" type="number" defaultValue="0" />
          <Input label="Notice Recovery (INR)" name="notice_pay_recovery" type="number" defaultValue="0" />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setFnfTarget(null)}>Cancel</Button>
            <Button type="submit">Save Settlement</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
