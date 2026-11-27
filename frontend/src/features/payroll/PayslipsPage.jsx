import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, Eye } from "lucide-react";
import { api } from "../../lib/api";
import { downloadFile } from "../../lib/download";
import { formatCurrency } from "../../lib/utils";
import { Button, Card, DataTable, PageHeader } from "../../components/ui";
import { PayslipPreviewModal } from "./PayslipPreviewModal";

export function PayslipsPage() {
  const [previewSlip, setPreviewSlip] = useState(null);
  const { data, isLoading } = useQuery({
    queryKey: ["payslips"],
    queryFn: async () => (await api.get("/payroll/payslips/")).data,
  });

  const handlePdf = (slip) => downloadFile(`/payroll/payslips/${slip.id}/pdf/`, `${slip.payslip_number}.pdf`);

  return (
    <div className="space-y-6">
      <PageHeader title="Payslips" subtitle="Inspect itemized salary statements and download official PDF payslips" />
      <Card>
        <DataTable
          loading={isLoading}
          rows={data?.results || []}
          columns={[
            { key: "payslip_number", header: "Payslip #", render: (r) => <span className="font-mono text-xs">{r.payslip_number}</span> },
            { key: "employee_name", header: "Employee" },
            { key: "period", header: "Period", render: (r) => `${r.year}-${String(r.month).padStart(2, "0")}` },
            { key: "gross", header: "Gross", render: (r) => <span className="tabular-nums">{formatCurrency(r.payroll_item_detail?.gross_earnings)}</span> },
            { key: "deductions", header: "Deductions", render: (r) => <span className="tabular-nums">{formatCurrency(r.payroll_item_detail?.total_deductions)}</span> },
            { key: "net", header: "Net Pay", render: (r) => <span className="tabular-nums font-semibold text-emerald-700 dark:text-emerald-400">{formatCurrency(r.payroll_item_detail?.net_pay)}</span> },
            {
              key: "actions",
              header: "",
              render: (r) => (
                <div className="flex gap-1.5">
                  <Button size="sm" variant="ghost" onClick={() => setPreviewSlip(r)}><Eye className="h-3.5 w-3.5" /> View</Button>
                  <Button size="sm" variant="outline" onClick={() => handlePdf(r)}><Download className="h-3.5 w-3.5" /> PDF</Button>
                </div>
              ),
            },
          ]}
        />
      </Card>

      <PayslipPreviewModal payslip={previewSlip} onClose={() => setPreviewSlip(null)} onDownloadPdf={handlePdf} />
    </div>
  );
}
