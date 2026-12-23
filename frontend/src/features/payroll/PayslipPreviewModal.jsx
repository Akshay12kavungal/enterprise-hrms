import React from "react";
import { Download } from "lucide-react";
import { formatCurrency } from "../../lib/utils";
import { Button, Modal } from "../../components/ui";

export function PayslipPreviewModal({ payslip, onClose, onDownloadPdf }) {
  const item = payslip?.payroll_item_detail;

  return (
    <Modal
      open={!!payslip}
      onClose={onClose}
      title={`Salary Statement — ${payslip?.payslip_number}`}
      subtitle={`${payslip?.employee_name} (${payslip?.employee_code}) · ${payslip?.designation_title || ""}`}
      maxWidth="max-w-2xl"
    >
      {item && (
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3 rounded-xl bg-slate-50 p-3.5 text-xs dark:bg-slate-950">
            <div><span className="text-slate-400">Pay Period</span><p className="font-semibold">{payslip.year}-{String(payslip.month).padStart(2, "0")}</p></div>
            <div><span className="text-slate-400">Payable Days</span><p className="tabular-nums font-semibold">{item.payable_days} / {item.total_days}</p></div>
            <div><span className="text-slate-400">LOP Days</span><p className="tabular-nums font-semibold">{item.lop_days}</p></div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">Earnings</h4>
              <div className="space-y-2 text-xs">
                {Object.entries(item.earnings_breakdown || {}).map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <span className="text-slate-600 dark:text-slate-400">{k}</span>
                    <span className="tabular-nums font-medium">{formatCurrency(v)}</span>
                  </div>
                ))}
                {Number(item.arrears_and_reimbursements) > 0 && (
                  <div className="flex justify-between">
                    <span className="text-slate-600 dark:text-slate-400">Arrears / Reimbursements</span>
                    <span className="tabular-nums font-medium">{formatCurrency(item.arrears_and_reimbursements)}</span>
                  </div>
                )}
                <div className="flex justify-between border-t border-slate-100 pt-2 font-semibold dark:border-slate-800">
                  <span>Gross Earnings</span>
                  <span className="tabular-nums">{formatCurrency(item.gross_earnings)}</span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-rose-700 dark:text-rose-400">Statutory & Deductions</h4>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between"><span className="text-slate-500">EPF (Employee)</span><span className="tabular-nums">{formatCurrency(item.epf_employee)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">ESI (Employee)</span><span className="tabular-nums">{formatCurrency(item.esi_employee)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Professional Tax</span><span className="tabular-nums">{formatCurrency(item.professional_tax)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">TDS (Income Tax)</span><span className="tabular-nums">{formatCurrency(item.tds)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Other Deductions</span><span className="tabular-nums">{formatCurrency(item.other_deductions)}</span></div>
                <div className="flex justify-between border-t border-slate-100 pt-2 font-semibold dark:border-slate-800">
                  <span>Total Deductions</span>
                  <span className="tabular-nums">{formatCurrency(item.total_deductions)}</span>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-indigo-900 px-5 py-4 text-white dark:bg-indigo-950">
            <div>
              <p className="text-xs text-indigo-200">Net Take-Home Pay</p>
              <p className="tabular-nums text-2xl font-bold">{formatCurrency(item.net_pay)}</p>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => onDownloadPdf(payslip)}>
                <Download className="h-3.5 w-3.5" /> Download PDF
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onClose}
                className="border-indigo-300/40 bg-transparent text-white hover:bg-white/10 hover:text-white"
              >
                Close
              </Button>
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
}
