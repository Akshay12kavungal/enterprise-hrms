import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Phone, Plus, ShieldAlert } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import {
  AvatarInitials,
  Badge,
  Button,
  Input,
  Modal,
  Select,
  TabBar,
  statusTone,
} from "../../components/ui";

export function EmployeeProfileModal({ employeeId, onClose }) {
  const { hasRole, user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState("profile");

  const canViewSensitive =
    employeeId &&
    (hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN") || user?.employee_id === employeeId);

  const { data: empDetail } = useQuery({
    queryKey: ["employee-detail", employeeId],
    queryFn: async () => (await api.get(`/employees/${employeeId}/`)).data,
    enabled: !!employeeId,
  });

  const { data: sensitiveData, error: sensitiveErr } = useQuery({
    queryKey: ["employee-sensitive", employeeId],
    queryFn: async () => (await api.get(`/employees/${employeeId}/sensitive/`)).data,
    enabled: !!employeeId && activeTab === "sensitive" && !!canViewSensitive,
    retry: false,
  });

  const { data: docsData } = useQuery({
    queryKey: ["employee-docs", employeeId],
    queryFn: async () => (await api.get(`/employees/${employeeId}/documents/`)).data,
    enabled: !!employeeId && activeTab === "docs" && !!canViewSensitive,
    retry: false,
  });

  const { data: contactsData } = useQuery({
    queryKey: ["employee-contacts", employeeId],
    queryFn: async () => (await api.get(`/employees/${employeeId}/emergency-contacts/`)).data,
    enabled: !!employeeId && activeTab === "docs" && !!canViewSensitive,
    retry: false,
  });

  const { data: historyData } = useQuery({
    queryKey: ["employee-history", employeeId],
    queryFn: async () => (await api.get(`/employees/${employeeId}/history/`)).data,
    enabled: !!employeeId && activeTab === "history",
  });

  const saveSensitiveMut = useMutation({
    mutationFn: (payload) => api.patch(`/employees/${employeeId}/sensitive/`, payload),
    onSuccess: () => {
      toast.success("Sensitive KYC & bank details updated.");
      qc.invalidateQueries({ queryKey: ["employee-sensitive", employeeId] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const addContactMut = useMutation({
    mutationFn: (payload) => api.post(`/employees/${employeeId}/emergency-contacts/`, payload),
    onSuccess: () => {
      toast.success("Emergency contact added.");
      qc.invalidateQueries({ queryKey: ["employee-contacts", employeeId] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const addDocMut = useMutation({
    mutationFn: (payload) => api.post(`/employees/${employeeId}/documents/`, payload),
    onSuccess: () => {
      toast.success("Document record added.");
      qc.invalidateQueries({ queryKey: ["employee-docs", employeeId] });
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const tabs = [
    { key: "profile", label: "Overview" },
    ...(canViewSensitive
      ? [
          { key: "sensitive", label: "KYC & Bank" },
          { key: "docs", label: "Documents & Contacts" },
        ]
      : []),
    { key: "history", label: "Employment History" },
  ];

  return (
    <Modal
      open={!!employeeId}
      onClose={onClose}
      title={empDetail ? empDetail.full_name : "Employee Profile"}
      subtitle={
        empDetail
          ? `${empDetail.employee_id} · ${empDetail.designation_title || "Employee"} · ${empDetail.department_name || ""}`
          : ""
      }
      maxWidth="max-w-3xl"
    >
      <TabBar
        tabs={tabs}
        activeTab={activeTab}
        onChange={setActiveTab}
        className="mb-5 border-b border-slate-100 pb-3 dark:border-slate-800"
      />

      {activeTab === "profile" && empDetail && (
        <div className="space-y-4">
          <div className="flex items-center gap-4 rounded-xl bg-slate-50 p-4 dark:bg-slate-950">
            <AvatarInitials name={empDetail.full_name} size="lg" />
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <p className="text-base font-semibold text-slate-900 dark:text-slate-100">{empDetail.full_name}</p>
                <Badge tone={statusTone(empDetail.status)}>{empDetail.status}</Badge>
              </div>
              <p className="text-xs text-slate-500">{empDetail.work_email} · {empDetail.phone || "No phone"}</p>
            </div>
          </div>
          <div className="grid gap-4 text-sm sm:grid-cols-2">
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Department</span><p className="font-medium">{empDetail.department_name || "—"}</p></div>
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Designation</span><p className="font-medium">{empDetail.designation_title || "—"}</p></div>
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Reporting Manager</span><p className="font-medium">{empDetail.reporting_manager_name || "—"}</p></div>
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Work Location</span><p className="font-medium">{empDetail.location_name || "—"}</p></div>
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Employment Type</span><p className="font-medium">{empDetail.employment_type}</p></div>
            <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><span className="text-xs text-slate-400">Joining Date</span><p className="font-medium">{formatDate(empDetail.joining_date)}</p></div>
          </div>
        </div>
      )}

      {activeTab === "sensitive" && (
        sensitiveErr ? (
          <div className="flex items-center gap-2 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">
            <ShieldAlert className="h-4 w-4" /> Access restricted.
          </div>
        ) : sensitiveData ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fd = new FormData(e.target);
              saveSensitiveMut.mutate({
                bank_name: fd.get("bank_name"),
                bank_account_number: fd.get("bank_account_number"),
                ifsc_code: fd.get("ifsc_code"),
                pan_number: fd.get("pan_number"),
                uan_number: fd.get("uan_number"),
                tax_regime: fd.get("tax_regime"),
              });
            }}
            className="grid gap-3 sm:grid-cols-2"
          >
            <Input label="Bank Name" name="bank_name" defaultValue={sensitiveData.bank_name} />
            <Input label="Account Number" name="bank_account_number" defaultValue={sensitiveData.bank_account_number} />
            <Input label="IFSC Code" name="ifsc_code" defaultValue={sensitiveData.ifsc_code} />
            <Input label="PAN Number" name="pan_number" defaultValue={sensitiveData.pan_number} />
            <Input label="UAN Number" name="uan_number" defaultValue={sensitiveData.uan_number} />
            <Select label="Tax Regime" name="tax_regime" defaultValue={sensitiveData.tax_regime}>
              <option value="NEW">New Regime</option>
              <option value="OLD">Old Regime</option>
            </Select>
            {hasRole("SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN") && (
              <div className="sm:col-span-2 flex justify-end pt-2">
                <Button type="submit" size="sm">Save Sensitive Info</Button>
              </div>
            )}
          </form>
        ) : null
      )}

      {activeTab === "docs" && (
        <div className="grid gap-6 sm:grid-cols-2">
          <div className="space-y-3">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <FileText className="h-3.5 w-3.5" /> Documents & Contracts
            </h4>
            {(docsData || []).length === 0 ? (
              <p className="text-xs text-slate-400">No documents uploaded.</p>
            ) : (
              (docsData || []).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                  <div>
                    <p className="font-medium">{d.title}</p>
                    <p className="text-[11px] text-slate-400">{d.document_type}</p>
                  </div>
                  <Badge tone={d.is_verified ? "emerald" : "amber"}>{d.is_verified ? "Verified" : "Pending"}</Badge>
                </div>
              ))
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const fd = new FormData(e.target);
                addDocMut.mutate({ title: fd.get("title"), document_type: fd.get("document_type"), notes: fd.get("notes") });
                e.target.reset();
              }}
              className="space-y-2 rounded-lg bg-slate-50 p-3 dark:bg-slate-950"
            >
              <Input label="Add Document Record" name="title" placeholder="Employment Contract PDF" required />
              <Select name="document_type" defaultValue="CONTRACT">
                <option value="CONTRACT">Employment Contract</option>
                <option value="OFFER_LETTER">Offer Letter</option>
                <option value="ID_PROOF">Government ID</option>
                <option value="PAN_CARD">PAN Card</option>
              </Select>
              <Button type="submit" size="sm" variant="outline" className="w-full"><Plus className="h-3.5 w-3.5" /> Add Document</Button>
            </form>
          </div>

          <div className="space-y-3">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <Phone className="h-3.5 w-3.5" /> Emergency Contacts
            </h4>
            {(contactsData || []).length === 0 ? (
              <p className="text-xs text-slate-400">No emergency contacts recorded.</p>
            ) : (
              (contactsData || []).map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                  <p className="font-semibold">{c.name} ({c.relationship})</p>
                  <p className="text-slate-500">{c.phone}</p>
                </div>
              ))
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const fd = new FormData(e.target);
                addContactMut.mutate({ name: fd.get("name"), relationship: fd.get("relationship"), phone: fd.get("phone"), is_primary: true });
                e.target.reset();
              }}
              className="space-y-2 rounded-lg bg-slate-50 p-3 dark:bg-slate-950"
            >
              <Input label="Contact Name" name="name" required />
              <div className="grid grid-cols-2 gap-2">
                <Input label="Relationship" name="relationship" placeholder="Spouse" required />
                <Input label="Phone" name="phone" required />
              </div>
              <Button type="submit" size="sm" variant="outline" className="w-full"><Plus className="h-3.5 w-3.5" /> Add Contact</Button>
            </form>
          </div>
        </div>
      )}

      {activeTab === "history" && (
        <div className="space-y-2.5">
          {(historyData || []).map((h) => (
            <div key={h.id} className="rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
              <div className="flex items-center justify-between">
                <Badge tone="indigo">{h.event_type}</Badge>
                <span className="text-slate-400">{formatDate(h.effective_date)}</span>
              </div>
              <p className="mt-1.5 text-slate-600 dark:text-slate-300">{h.notes || `${h.new_designation} · ${h.new_department}`}</p>
            </div>
          ))}
        </div>
      )}
    </Modal>
  );
}
