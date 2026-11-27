import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { formatDate } from "../../lib/utils";
import { Badge, Button, Card, DataTable, Input, Modal, PageHeader, Select } from "../../components/ui";

export function HolidaysPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["holidays"],
    queryFn: async () => (await api.get("/organization/holidays/?page_size=50")).data,
  });

  const createMut = useMutation({
    mutationFn: (payload) => api.post("/organization/holidays/", payload),
    onSuccess: () => {
      toast.success("Holiday added.");
      qc.invalidateQueries({ queryKey: ["holidays"] });
      setOpen(false);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Holiday Calendar"
        subtitle="Official public, company, and optional holidays"
        actions={
          hasRole("SUPER_ADMIN", "HR_ADMIN") && (
            <Button onClick={() => setOpen(true)}><Calendar className="h-4 w-4" /> Add Holiday</Button>
          )
        }
      />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "date", header: "Date", render: (r) => formatDate(r.date) },
            { key: "name", header: "Holiday" },
            { key: "holiday_type", header: "Type", render: (r) => <Badge tone="indigo">{r.holiday_type}</Badge> },
            { key: "location_name", header: "Applicability" },
          ]}
        />
      </Card>
      <Modal open={open} onClose={() => setOpen(false)} title="Add Company Holiday">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            createMut.mutate({ name: fd.get("name"), date: fd.get("date"), holiday_type: fd.get("holiday_type") });
          }}
          className="space-y-4"
        >
          <Input label="Holiday Name" name="name" required />
          <Input label="Date" name="date" type="date" required />
          <Select label="Type" name="holiday_type" defaultValue="PUBLIC">
            <option value="PUBLIC">Public Holiday</option>
            <option value="COMPANY">Company Holiday</option>
            <option value="OPTIONAL">Optional Holiday</option>
          </Select>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Add Holiday</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
