import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, CreditCard } from "lucide-react";
import { api } from "../../lib/api";
import { formatCurrency } from "../../lib/utils";
import { Card, CardContent, CardHeader, CardTitle, PageHeader, StatCard } from "../../components/ui";

export function PayrollDashboardPage() {
  const { data } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: async () => (await api.get("/reports/dashboard/")).data,
  });
  const payroll = data?.payroll_dashboard;

  return (
    <div className="space-y-6">
      <PageHeader title="Payroll Dashboard" subtitle="Monthly compensation totals, approvals, and processing history" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Latest Payroll" value={payroll?.latest_run?.status || "N/A"} hint={payroll?.latest_run?.title} icon={CreditCard} tone="indigo" />
        <StatCard label="Gross Earnings" value={formatCurrency(payroll?.latest_run?.total_gross)} icon={CreditCard} tone="sky" />
        <StatCard label="Total Deductions" value={formatCurrency(payroll?.latest_run?.total_deductions)} icon={CreditCard} tone="amber" />
        <StatCard label="Net Disbursal" value={formatCurrency(payroll?.latest_run?.total_net)} icon={CheckCircle2} tone="emerald" />
      </div>

      <Card>
        <CardHeader><CardTitle>Payroll History (Gross vs Net Disbursal)</CardTitle></CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={[...(payroll?.history || [])].reverse()}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="title" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip />
              <Legend verticalAlign="top" height={28} iconType="circle" wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="total_gross" name="Gross Earnings" fill="#312e81" radius={[4, 4, 0, 0]} />
              <Bar dataKey="total_net" name="Net Disbursal" fill="#059669" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
    </div>
  );
}
