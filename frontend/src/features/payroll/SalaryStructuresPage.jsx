import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatCurrency } from "../../lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  Input,
  Modal,
  PageHeader,
  Select,
  TabBar,
} from "../../components/ui";

export function SalaryStructuresPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [tab, setTab] = useState("salaries");
  const [assignOpen, setAssignOpen] = useState(false);

  const { data: structures } = useQuery({ queryKey: ["salary-structures"], queryFn: async () => (await api.get("/payroll/structures/")).data });
  const { data: salaries } = useQuery({ queryKey: ["employee-salaries"], queryFn: async () => (await api.get("/payroll/employee-salaries/")).data });
  const { data: rules } = useQuery({ queryKey: ["statutory-rules"], queryFn: async () => (await api.get("/payroll/statutory-rules/")).data });
  const { data: employees } = useQuery({ queryKey: ["employees-all"], queryFn: async () => (await api.get("/employees/?page_size=100")).data });

  const assignMut = useMutation({
    mutationFn: (payload) => api.post("/payroll/employee-salaries/", payload),
    onSuccess: () => {
      toast.success("Salary revision assigned.");
      qc.invalidateQueries({ queryKey: ["employee-salaries"] });
      setAssignOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Salary Structures & Statutory Config"
        subtitle="Manage CTC breakdowns, employee salary revisions, and effective-date India statutory rules (EPF, ESI, PT, TDS, Gratuity)"
        actions={
          <Button onClick={() => setAssignOpen(true)}>
            <Plus className="h-4 w-4" /> Assign / Revise Salary
          </Button>
        }
      />

      <TabBar
        tabs={[
          { key: "salaries", label: "Employee Salaries" },
          { key: "structures", label: "Salary Structures" },
          { key: "statutory", label: "Statutory Rules (EPF / ESI / PT / TDS)" },
        ]}
        activeTab={tab}
        onChange={setTab}
      />

      {tab === "salaries" && (
        <Card>
          <DataTable
            rows={salaries?.results || []}
            columns={[
              { key: "employee_name", header: "Employee", render: (r) => `${r.employee_name} (${r.employee_code})` },
              { key: "structure_name", header: "Structure" },
              { key: "annual_ctc", header: "Annual CTC", render: (r) => <span className="tabular-nums font-medium">{formatCurrency(r.annual_ctc)}</span> },
              { key: "monthly_gross", header: "Monthly Gross", render: (r) => <span className="tabular-nums">{formatCurrency(r.monthly_gross)}</span> },
              { key: "effective_from", header: "Effective From" },
              { key: "is_active", header: "Status", render: (r) => <Badge tone={r.is_active ? "emerald" : "default"}>{r.is_active ? "Active" : "Superseded"}</Badge> },
            ]}
          />
        </Card>
      )}

      {tab === "structures" && (
        <div className="grid gap-4 lg:grid-cols-2">
          {(structures?.results || []).map((st) => (
            <Card key={st.id}>
              <CardHeader><CardTitle>{st.name} ({st.code})</CardTitle></CardHeader>
              <CardContent className="space-y-2 text-xs">
                {(st.components || []).map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-950">
                    <span className="font-medium text-slate-800 dark:text-slate-200">{c.name} ({c.code})</span>
                    <span className="tabular-nums text-slate-500">{c.calculation_type} · {c.value}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {tab === "statutory" && (
        <Card>
          <DataTable
            rows={rules?.results || []}
            columns={[
              { key: "rule_type", header: "Rule Type", render: (r) => <Badge tone="indigo">{r.rule_type}</Badge> },
              { key: "name", header: "Configuration Name" },
              { key: "effective_from", header: "Effective From" },
              { key: "config", header: "Rule Parameters", render: (r) => <code className="text-[11px] text-slate-500">{JSON.stringify(r.config).slice(0, 95)}...</code> },
              { key: "is_active", header: "Active", render: (r) => <Badge tone={r.is_active ? "emerald" : "default"}>{r.is_active ? "Active" : "Inactive"}</Badge> },
            ]}
          />
        </Card>
      )}

      <Modal open={assignOpen} onClose={() => setAssignOpen(false)} title="Assign / Revise Employee Salary">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            assignMut.mutate({
              employee: Number(fd.get("employee")),
              structure: Number(fd.get("structure")),
              annual_ctc: fd.get("annual_ctc"),
              effective_from: fd.get("effective_from"),
              revision_reason: fd.get("revision_reason"),
            });
          }}
          className="space-y-4"
        >
          <Select label="Employee" name="employee" required>
            <option value="">Select Employee</option>
            {(employees?.results || []).map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.employee_id})</option>)}
          </Select>
          <Select label="Salary Structure" name="structure" required>
            {(structures?.results || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
          <Input label="Annual CTC (INR)" name="annual_ctc" type="number" step="0.01" required />
          <Input label="Effective From" name="effective_from" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required />
          <Input label="Revision Reason" name="revision_reason" defaultValue="Annual Compensation Review" />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAssignOpen(false)}>Cancel</Button>
            <Button type="submit">Save Compensation</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
