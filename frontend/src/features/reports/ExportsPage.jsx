import React from "react";
import { Download } from "lucide-react";
import { downloadFile } from "../../lib/download";
import { Button, Card, CardContent, PageHeader } from "../../components/ui";

const REPORT_CARDS = [
  { key: "employees", title: "Employee Directory Report", desc: "Active and exited employees with department, designation, and location." },
  { key: "leave", title: "Leave Utilization Report", desc: "All leave requests, durations, and approval statuses." },
  { key: "payroll", title: "Monthly Payroll Summary", desc: "Gross, deductions, and net disbursals across payroll runs." },
  { key: "assets", title: "Asset Allocation Report", desc: "Laptops, equipment inventory, serial numbers, and assignees." },
  { key: "timesheets", title: "Timesheet & Project Hours", desc: "Project-wise billable and non-billable logged hours." },
];

export function ExportsPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Data Exports" subtitle="Download audit-ready CSV and Excel (.xlsx) reports" />
      <div className="grid gap-4 md:grid-cols-2">
        {REPORT_CARDS.map((r) => (
          <Card key={r.key}>
            <CardContent className="flex items-center justify-between gap-4">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{r.title}</h3>
                <p className="mt-1 text-xs text-slate-500">{r.desc}</p>
              </div>
              <div className="flex shrink-0 gap-2">
                <Button size="sm" variant="outline" onClick={() => downloadFile(`/reports/export/${r.key}/?format=csv`, `${r.key}_report.csv`)}>
                  <Download className="h-3.5 w-3.5" /> CSV
                </Button>
                <Button size="sm" onClick={() => downloadFile(`/reports/export/${r.key}/?format=xlsx`, `${r.key}_report.xlsx`)}>
                  <Download className="h-3.5 w-3.5" /> Excel
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
