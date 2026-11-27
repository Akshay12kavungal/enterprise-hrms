import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Select, statusTone } from "../../components/ui";

export function InterviewsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["interviews"], queryFn: async () => (await api.get("/recruitment/interviews/")).data });
  const { data: candidates } = useQuery({ queryKey: ["candidates"], queryFn: async () => (await api.get("/recruitment/candidates/?page_size=100")).data });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/recruitment/interviews/", payload),
    onSuccess: () => {
      toast.success("Interview scheduled.");
      qc.invalidateQueries({ queryKey: ["interviews"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Schedule & Feedback"
        subtitle="Coordinate interview rounds and hiring panel evaluations"
        actions={<Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Schedule Interview</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "candidate_name", header: "Candidate" },
            { key: "round_name", header: "Round" },
            { key: "interviewer_name", header: "Interviewer" },
            { key: "scheduled_at", header: "Scheduled", render: (r) => formatDate(r.scheduled_at) },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            { key: "recommendation", header: "Recommendation", render: (r) => <Badge tone="indigo">{r.recommendation}</Badge> },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Schedule Interview">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({
              candidate: Number(fd.get("candidate")),
              round_name: fd.get("round_name"),
              scheduled_at: fd.get("scheduled_at"),
              meeting_link: fd.get("meeting_link"),
            });
          }}
          className="space-y-4"
        >
          <Select label="Candidate" name="candidate" required>
            <option value="">Select Candidate</option>
            {(candidates?.results || []).map((c) => <option key={c.id} value={c.id}>{c.full_name} ({c.job_title})</option>)}
          </Select>
          <Input label="Round Name" name="round_name" defaultValue="Technical Round 1" required />
          <Input label="Date & Time" name="scheduled_at" type="datetime-local" required />
          <Input label="Meeting Link" name="meeting_link" placeholder="https://meet.google.com/..." />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Schedule</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
