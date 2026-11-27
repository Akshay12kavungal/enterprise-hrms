import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { Button, Card, CardContent, Input, PageHeader, Textarea } from "../../components/ui";

export function CompanySettingsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["company-settings"], queryFn: async () => (await api.get("/organization/settings/")).data });

  const saveMut = useMutation({
    mutationFn: (p) => api.patch("/organization/settings/", p),
    onSuccess: () => {
      toast.success("Company settings updated.");
      qc.invalidateQueries({ queryKey: ["company-settings"] });
    },
  });

  if (!data) return null;

  return (
    <div className="space-y-6">
      <PageHeader title="Company Settings" subtitle="Organization profile, employee ID format, and working-day defaults" />
      <Card>
        <CardContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fd = new FormData(e.target);
              saveMut.mutate({
                company_name: fd.get("company_name"),
                company_code: fd.get("company_code"),
                employee_id_prefix: fd.get("employee_id_prefix"),
                default_notice_period_days: Number(fd.get("default_notice_period_days")),
                address: fd.get("address"),
              });
            }}
            className="grid gap-4 sm:grid-cols-2"
          >
            <Input label="Company Name" name="company_name" defaultValue={data.company_name} />
            <Input label="Company Code" name="company_code" defaultValue={data.company_code} />
            <Input label="Employee ID Prefix" name="employee_id_prefix" defaultValue={data.employee_id_prefix} />
            <Input label="Default Notice Period (Days)" name="default_notice_period_days" type="number" defaultValue={data.default_notice_period_days} />
            <div className="sm:col-span-2">
              <Textarea label="Registered Address" name="address" defaultValue={data.address} rows={2} />
            </div>
            <div className="sm:col-span-2 flex justify-end">
              <Button type="submit">Save Company Settings</Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
