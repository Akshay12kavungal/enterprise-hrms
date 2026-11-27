import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, UserCheck } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage } from "../../lib/utils";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Select } from "../../components/ui";

export function CandidatesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["candidates"], queryFn: async () => (await api.get("/recruitment/candidates/")).data });
  const { data: jobs } = useQuery({ queryKey: ["jobs"], queryFn: async () => (await api.get("/recruitment/jobs/?page_size=100")).data });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/recruitment/candidates/", payload),
    onSuccess: () => {
      toast.success("Candidate added.");
      qc.invalidateQueries({ queryKey: ["candidates"] });
      setOpen(false);
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const stageMut = useMutation({
    mutationFn: ({ id, stage }) => api.patch(`/recruitment/candidates/${id}/`, { stage }),
    onSuccess: () => {
      toast.success("Candidate stage updated.");
      qc.invalidateQueries({ queryKey: ["candidates"] });
    },
  });

  const convertMut = useMutation({
    mutationFn: (id) => api.post(`/recruitment/candidates/${id}/convert/`, {}),
    onSuccess: (res) => {
      toast.success(`Converted to employee ${res.data.employee_code} with onboarding checklist.`);
      qc.invalidateQueries({ queryKey: ["candidates"] });
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["onboarding"] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Candidate Pipeline"
        subtitle="Track applicants, update hiring stages, and convert hires to employees"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Add Candidate</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "full_name", header: "Candidate", render: (r) => <div><p className="font-medium">{r.full_name}</p><p className="text-xs text-slate-500">{r.email}</p></div> },
            { key: "job_title", header: "Job Opening" },
            { key: "experience_years", header: "Exp", render: (r) => `${r.experience_years} yrs` },
            {
              key: "stage",
              header: "Stage",
              render: (r) => (
                <select
                  value={r.stage}
                  onChange={(e) => stageMut.mutate({ id: r.id, stage: e.target.value })}
                  className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  {["APPLIED", "SCREENING", "INTERVIEW", "OFFERED", "HIRED", "REJECTED"].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              ),
            },
            {
              key: "convert",
              header: "Onboarding",
              render: (r) =>
                r.converted_employee_code ? (
                  <Badge tone="emerald">Converted ({r.converted_employee_code})</Badge>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => convertMut.mutate(r.id)}>
                    <UserCheck className="h-3.5 w-3.5" /> Convert to Employee
                  </Button>
                ),
            },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Add Candidate">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              job_opening: Number(fd.get("job_opening")),
              first_name: fd.get("first_name"),
              last_name: fd.get("last_name"),
              email: fd.get("email"),
              phone: fd.get("phone"),
              experience_years: fd.get("experience_years") || "2.0",
            });
          }}
          className="space-y-4"
        >
          <Select label="Job Opening" name="job_opening" required>
            <option value="">Select Job</option>
            {(jobs?.results || []).map((j) => <option key={j.id} value={j.id}>{j.title} ({j.code})</option>)}
          </Select>
          <div className="grid grid-cols-2 gap-3">
            <Input label="First Name" name="first_name" required />
            <Input label="Last Name" name="last_name" required />
            <Input label="Email" name="email" type="email" required />
            <Input label="Phone" name="phone" />
            <Input label="Experience (Years)" name="experience_years" type="number" step="0.5" defaultValue="3" />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Add Candidate</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
