import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, UserMinus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Textarea, statusTone } from "../../components/ui";

export function ResignationsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [letters, setLetters] = useState(null);

  const { data, isLoading } = useQuery({ queryKey: ["resignations"], queryFn: async () => (await api.get("/offboarding/resignations/")).data });

  const createMut = useMutation({
    mutationFn: (p) => api.post("/offboarding/resignations/", p),
    onSuccess: () => {
      toast.success("Resignation submitted.");
      qc.invalidateQueries({ queryKey: ["resignations"] });
      setOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }) => api.post(`/offboarding/resignations/${id}/${action}/`, {}),
    onSuccess: () => {
      toast.success("Resignation updated.");
      qc.invalidateQueries({ queryKey: ["resignations"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const viewLetters = async (id) => {
    const res = await api.get(`/offboarding/resignations/${id}/letters/`);
    setLetters(res.data);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resignations & Notice Period"
        subtitle="Submit resignations, track notice period approvals, and access relieving/experience letters"
        actions={<Button onClick={() => setOpen(true)}><UserMinus className="h-4 w-4" /> Submit Resignation</Button>}
      />

      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "employee_name", header: "Employee", render: (r) => `${r.employee_name} (${r.employee_code})` },
            { key: "resignation_date", header: "Resigned On", render: (r) => formatDate(r.resignation_date) },
            { key: "proposed_last_working_day", header: "Proposed LWD", render: (r) => formatDate(r.proposed_last_working_day) },
            { key: "notice_period_days", header: "Notice (Days)" },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Actions",
              render: (r) => (
                <div className="flex flex-wrap gap-1.5">
                  {r.status === "SUBMITTED" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") && (
                    <Button size="sm" variant="outline" onClick={() => actionMut.mutate({ id: r.id, action: "manager-approve" })}>
                      Manager Approve
                    </Button>
                  )}
                  {(r.status === "SUBMITTED" || r.status === "MANAGER_APPROVED") && hasRole("SUPER_ADMIN", "HR_ADMIN") && (
                    <Button size="sm" onClick={() => actionMut.mutate({ id: r.id, action: "hr-approve" })}>
                      HR Approve
                    </Button>
                  )}
                  <Button size="sm" variant="ghost" onClick={() => viewLetters(r.id)}>
                    <FileText className="h-3.5 w-3.5" /> Letters
                  </Button>
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="Submit Resignation">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              resignation_date: fd.get("resignation_date"),
              proposed_last_working_day: fd.get("proposed_last_working_day"),
              reason: fd.get("reason"),
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <Input label="Resignation Date" name="resignation_date" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required />
            <Input label="Proposed Last Working Day" name="proposed_last_working_day" type="date" required />
          </div>
          <Textarea label="Reason" name="reason" rows={3} required />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="destructive">Submit Resignation</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!letters} onClose={() => setLetters(null)} title="Relieving & Experience Letters" maxWidth="max-w-2xl">
        {letters && (
          <div className="space-y-4 text-sm">
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <h4 className="mb-2 font-semibold">Relieving Letter</h4>
              <p className="whitespace-pre-line text-xs text-slate-600 dark:text-slate-300">{letters.relieving_letter}</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <h4 className="mb-2 font-semibold">Experience Certificate</h4>
              <p className="whitespace-pre-line text-xs text-slate-600 dark:text-slate-300">{letters.experience_letter}</p>
            </div>
            <div className="flex justify-end border-t border-slate-100 pt-3 dark:border-slate-800">
              <Button type="button" variant="outline" size="sm" onClick={() => setLetters(null)}>Close</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
