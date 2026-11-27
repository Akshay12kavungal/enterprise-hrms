import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatCurrency } from "../../lib/utils";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Select, Textarea, statusTone } from "../../components/ui";

export function RecruitmentPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["jobs"], queryFn: async () => (await api.get("/recruitment/jobs/")).data });
  const { data: depts } = useQuery({ queryKey: ["departments"], queryFn: async () => (await api.get("/organization/departments/?page_size=100")).data });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/recruitment/jobs/", payload),
    onSuccess: () => {
      toast.success("Job opening published.");
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job Openings & Hiring"
        subtitle="Active requisitions and headcount pipeline"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> New Job Opening</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "code", header: "Job Code", render: (r) => <span className="font-mono text-xs">{r.code}</span> },
            { key: "title", header: "Title" },
            { key: "department_name", header: "Department" },
            { key: "positions_count", header: "Openings" },
            { key: "candidate_count", header: "Candidates" },
            { key: "budget", header: "Budget CTC", render: (r) => <span className="tabular-nums">{formatCurrency(r.budget_min_ctc)} – {formatCurrency(r.budget_max_ctc)}</span> },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Create Job Opening">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              title: fd.get("title"),
              code: fd.get("code"),
              department: fd.get("department") ? Number(fd.get("department")) : null,
              positions_count: Number(fd.get("positions_count")),
              budget_min_ctc: fd.get("budget_min_ctc") || "0",
              budget_max_ctc: fd.get("budget_max_ctc") || "0",
              description: fd.get("description"),
            });
          }}
          className="space-y-4"
        >
          <Input label="Job Title" name="title" required />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Code" name="code" required placeholder="JOB-102" />
            <Select label="Department" name="department">
              <option value="">Select</option>
              {(depts?.results || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </Select>
            <Input label="Openings" name="positions_count" type="number" defaultValue="1" />
            <Input label="Min CTC" name="budget_min_ctc" type="number" defaultValue="1200000" />
            <Input label="Max CTC" name="budget_max_ctc" type="number" defaultValue="1800000" />
          </div>
          <Textarea label="Description" name="description" rows={3} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Publish Opening</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
