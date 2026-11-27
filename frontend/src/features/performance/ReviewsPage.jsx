import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Textarea, statusTone } from "../../components/ui";

export function ReviewsPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [activeReview, setActiveReview] = useState(null);
  const [mode, setMode] = useState("self");

  const { data, isLoading } = useQuery({ queryKey: ["perf-reviews"], queryFn: async () => (await api.get("/performance/reviews/")).data });

  const submitMut = useMutation({
    mutationFn: ({ id, endpoint, payload }) => api.post(`/performance/reviews/${id}/${endpoint}/`, payload),
    onSuccess: () => {
      toast.success("Performance review submitted.");
      qc.invalidateQueries({ queryKey: ["perf-reviews"] });
      setActiveReview(null);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Performance Reviews" subtitle="Self-assessments, manager ratings, and promotion recommendations" />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "cycle_name", header: "Cycle" },
            { key: "employee_name", header: "Employee" },
            { key: "reviewer_name", header: "Reviewer" },
            { key: "self_rating", header: "Self Rating" },
            { key: "final_rating", header: "Final Rating" },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            {
              key: "actions",
              header: "Actions",
              render: (r) => (
                <div className="flex gap-1.5">
                  {r.status === "SELF_PENDING" && (
                    <Button size="sm" variant="outline" onClick={() => { setActiveReview(r); setMode("self"); }}>
                      Self Review
                    </Button>
                  )}
                  {r.status === "MANAGER_PENDING" && hasRole("SUPER_ADMIN", "HR_ADMIN", "MANAGER") && (
                    <Button size="sm" onClick={() => { setActiveReview(r); setMode("manager"); }}>
                      Manager Review
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      </Card>
      <Modal open={!!activeReview} onClose={() => setActiveReview(null)} title={mode === "self" ? "Self Assessment" : "Manager Evaluation"}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            if (mode === "self") {
              submitMut.mutate({
                id: activeReview.id,
                endpoint: "submit-self",
                payload: { self_assessment: fd.get("text"), self_rating: fd.get("rating") },
              });
            } else {
              submitMut.mutate({
                id: activeReview.id,
                endpoint: "submit-manager",
                payload: {
                  manager_feedback: fd.get("text"),
                  manager_rating: fd.get("rating"),
                  promotion_recommended: fd.get("promo") === "on",
                },
              });
            }
          }}
          className="space-y-4"
        >
          <Textarea label={mode === "self" ? "Self Assessment" : "Manager Feedback"} name="text" rows={4} required />
          <Input label="Rating (1.0 - 5.0)" name="rating" type="number" step="0.1" min="1" max="5" defaultValue="4.0" required />
          {mode === "manager" && (
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" name="promo" className="rounded" /> Recommend for Promotion / Revision
            </label>
          )}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setActiveReview(null)}>Cancel</Button>
            <Button type="submit">Submit Review</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
