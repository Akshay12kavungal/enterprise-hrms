import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import { Badge, Button, Card, DataTable, PageHeader, statusTone } from "../../components/ui";

export function NotificationsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["notifications"], queryFn: async () => (await api.get("/notifications/")).data });

  const markAll = useMutation({
    mutationFn: () => api.post("/notifications/mark-all-read/"),
    onSuccess: () => {
      toast.info("All notifications marked as read.");
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-top"] });
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notifications"
        subtitle="System alerts, approvals, and payroll updates"
        actions={<Button variant="outline" onClick={() => markAll.mutate()}>Mark All Read</Button>}
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "title", header: "Title" },
            { key: "message", header: "Message" },
            { key: "level", header: "Level", render: (r) => <Badge tone={statusTone(r.level)}>{r.level}</Badge> },
            { key: "is_read", header: "State", render: (r) => (r.is_read ? "Read" : "Unread") },
            { key: "created_at", header: "Date", render: (r) => formatDate(r.created_at) },
          ]}
        />
      </Card>
    </div>
  );
}
