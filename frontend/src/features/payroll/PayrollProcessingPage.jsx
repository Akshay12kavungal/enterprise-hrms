import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, Play, Plus, RotateCcw } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatCurrency } from "../../lib/utils";
import {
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

export function PayrollProcessingPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedRun, setSelectedRun] = useState(null);
  const [reopenRun, setReopenRun] = useState(null);
  const [reopenReason, setReopenReason] = useState("");

  const { data: runsData, isLoading } = useQuery({
    queryKey: ["payroll-runs"],
    queryFn: async () => (await api.get("/payroll/runs/")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/payroll/runs/", payload),
    onSuccess: () => {
      toast.success("Payroll run created.");
      qc.invalidateQueries({ queryKey: ["payroll-runs"] });
      setCreateOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const runAction = useMutation({
    mutationFn: ({ id, action, payload }) => api.post(`/payroll/runs/${id}/${action}/`, payload || {}),
    onSuccess: (_, vars) => {
      toast.success(`Payroll ${vars.action} completed.`);
      qc.invalidateQueries({ queryKey: ["payroll-runs"] });
      qc.invalidateQueries({ queryKey: ["payslips"] });
      setReopenRun(null);
      setReopenReason("");
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Payroll Processing"
        subtitle="Execute monthly payroll runs, review LOP & statutory deductions, approve, and lock payslips"
        actions={<Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" /> New Payroll Run</Button>}
      />

      <Card>
        <DataTable
          loading={isLoading}
          rows={runsData?.results || []}
          columns={[
            { key: "title", header: "Payroll Period" },
            { key: "employee_count", header: "Employees" },
            { key: "total_gross", header: "Gross", render: (r) => <span className="tabular-nums">{formatCurrency(r.total_gross)}</span> },
            { key: "total_deductions", header: "Deductions", render: (r) => <span className="tabular-nums">{formatCurrency(r.total_deductions)}</span> },
            { key: "total_net", header: "Net Pay", render: (r) => <span className="tabular-nums font-semibold text-emerald-700 dark:text-emerald-400">{formatCurrency(r.total_net)}</span> },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Workflow",
              render: (r) => (
                <div className="flex flex-wrap gap-1.5">
                  <Button size="sm" variant="outline" onClick={() => setSelectedRun(r)}>Items</Button>
                  {r.status !== "LOCKED" && (
                    <Button size="sm" onClick={() => runAction.mutate({ id: r.id, action: "process" })}>
                      <Play className="h-3.5 w-3.5" /> Process
                    </Button>
                  )}
                  {r.status === "PROCESSED" && (
                    <Button size="sm" variant="secondary" onClick={() => runAction.mutate({ id: r.id, action: "approve" })}>
                      Approve
                    </Button>
                  )}
                  {r.status === "APPROVED" && (
                    <Button size="sm" onClick={() => runAction.mutate({ id: r.id, action: "lock" })}>
                      <Lock className="h-3.5 w-3.5" /> Lock & Publish
                    </Button>
                  )}
                  {r.status === "LOCKED" && (
                    <Button size="sm" variant="outline" onClick={() => setReopenRun(r)}>
                      <RotateCcw className="h-3.5 w-3.5" /> Reopen
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      </Card>

      <Modal open={!!selectedRun} onClose={() => setSelectedRun(null)} title={`${selectedRun?.title} — Itemized Breakdown`} maxWidth="max-w-4xl">
        <DataTable
          rows={selectedRun?.items || []}
          columns={[
            { key: "employee_name", header: "Employee", render: (i) => `${i.employee_name} (${i.employee_code})` },
            { key: "payable_days", header: "Payable / LOP", render: (i) => <span className="tabular-nums">{i.payable_days} / {i.lop_days}</span> },
            { key: "gross_earnings", header: "Gross", render: (i) => <span className="tabular-nums">{formatCurrency(i.gross_earnings)}</span> },
            { key: "epf_employee", header: "EPF", render: (i) => <span className="tabular-nums">{formatCurrency(i.epf_employee)}</span> },
            { key: "professional_tax", header: "PT", render: (i) => <span className="tabular-nums">{formatCurrency(i.professional_tax)}</span> },
            { key: "tds", header: "TDS", render: (i) => <span className="tabular-nums">{formatCurrency(i.tds)}</span> },
            { key: "net_pay", header: "Net Pay", render: (i) => <span className="tabular-nums font-semibold">{formatCurrency(i.net_pay)}</span> },
          ]}
        />
        <div className="mt-4 flex justify-end border-t border-slate-100 pt-3 dark:border-slate-800">
          <Button type="button" variant="outline" size="sm" onClick={() => setSelectedRun(null)}>Close</Button>
        </div>
      </Modal>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Monthly Payroll Run">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({ month: Number(fd.get("month")), year: Number(fd.get("year")) });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <Input label="Month (1-12)" name="month" type="number" min="1" max="12" defaultValue={new Date().getMonth() + 1} required />
            <Input label="Year" name="year" type="number" defaultValue={new Date().getFullYear()} required />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit">Create Run</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!reopenRun} onClose={() => setReopenRun(null)} title="Controlled Payroll Reopen">
        <div className="space-y-4">
          <p className="text-xs text-slate-500">Reopening {reopenRun?.title} unpublishes payslips and records an immutable audit log.</p>
          <Textarea label="Mandatory Reopen Reason" value={reopenReason} onChange={(e) => setReopenReason(e.target.value)} required />
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setReopenRun(null)}>Cancel</Button>
            <Button onClick={() => runAction.mutate({ id: reopenRun.id, action: "reopen", payload: { reason: reopenReason } })}>
              Reopen Payroll
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
