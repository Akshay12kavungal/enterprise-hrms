import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { KeyRound, MessageSquarePlus, Shield, UserCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage, formatDate } from "../../lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  Input,
  Modal,
  PageHeader,
  Select,
  Textarea,
  statusTone,
} from "../../components/ui";

const pwSchema = z
  .object({
    current_password: z.string().min(1, "Required"),
    new_password: z.string().min(8, "Minimum 8 characters"),
    confirm_password: z.string().min(8, "Minimum 8 characters"),
  })
  .refine((d) => d.new_password === d.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });

const ticketSchema = z.object({
  title: z.string().min(3, "Enter a subject"),
  category: z.string(),
  priority: z.string(),
  description: z.string().min(5, "Describe your request"),
});

export function SelfServicePage() {
  const { user, refreshUser } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [ticketOpen, setTicketOpen] = useState(false);

  const { data: empData } = useQuery({
    queryKey: ["my-employee", user?.employee_id],
    queryFn: async () => (await api.get(`/employees/${user.employee_id}/`)).data,
    enabled: !!user?.employee_id,
  });

  const { data: ticketsData } = useQuery({
    queryKey: ["hr-requests"],
    queryFn: async () => (await api.get("/employees/requests/")).data,
  });

  const pwForm = useForm({ resolver: zodResolver(pwSchema) });
  const ticketForm = useForm({
    resolver: zodResolver(ticketSchema),
    defaultValues: { category: "DOCUMENTS", priority: "MEDIUM" },
  });

  const profileMut = useMutation({
    mutationFn: (payload) => api.patch(`/employees/${user.employee_id}/`, payload),
    onSuccess: () => {
      toast.success("Profile updated successfully.");
      qc.invalidateQueries({ queryKey: ["my-employee"] });
      refreshUser();
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const pwMut = useMutation({
    mutationFn: (vals) =>
      api.post("/auth/change-password/", {
        current_password: vals.current_password,
        new_password: vals.new_password,
      }),
    onSuccess: () => {
      toast.success("Password updated successfully.");
      pwForm.reset();
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const ticketMut = useMutation({
    mutationFn: (vals) => api.post("/employees/requests/", vals),
    onSuccess: () => {
      toast.success("HR request submitted.");
      qc.invalidateQueries({ queryKey: ["hr-requests"] });
      setTicketOpen(false);
      ticketForm.reset();
    },
    onError: (e) => toast.error(extractErrorMessage(e)),
  });

  const handleProfileSubmit = (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    profileMut.mutate({
      phone: fd.get("phone"),
      personal_email: fd.get("personal_email"),
      current_address: fd.get("current_address"),
      bio: fd.get("bio"),
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Profile & HR Support"
        subtitle="Manage your permitted personal information, security settings, and HR tickets"
        actions={
          user?.employee_id && (
            <Button onClick={() => setTicketOpen(true)}>
              <MessageSquarePlus className="h-4 w-4" /> New HR Request
            </Button>
          )
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-indigo-600" /> Personal Details ({empData?.employee_id || "Account"})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {empData ? (
              <form onSubmit={handleProfileSubmit} className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Input label="Full Name" value={empData.full_name} disabled />
                  <Input label="Work Email" value={empData.work_email} disabled />
                  <Input label="Department" value={empData.department_name || "—"} disabled />
                  <Input label="Designation" value={empData.designation_title || "—"} disabled />
                  <Input label="Phone" name="phone" defaultValue={empData.phone || ""} />
                  <Input label="Personal Email" name="personal_email" defaultValue={empData.personal_email || ""} />
                </div>
                <Textarea label="Current Address" name="current_address" rows={2} defaultValue={empData.current_address || ""} />
                <Textarea label="Bio / About" name="bio" rows={2} defaultValue={empData.bio || ""} />
                <Button type="submit" disabled={profileMut.isPending}>
                  {profileMut.isPending ? "Saving..." : "Update Profile"}
                </Button>
              </form>
            ) : (
              <p className="text-sm text-slate-500">Signed in as {user?.email} (System Account).</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-indigo-600" /> Security & Password
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="mb-4 flex flex-wrap gap-1.5">
              {(user?.role_codes || []).map((r) => (
                <Badge key={r} tone="indigo">
                  <Shield className="mr-1 h-3 w-3" /> {r}
                </Badge>
              ))}
            </div>
            <form onSubmit={pwForm.handleSubmit((v) => pwMut.mutate(v))} className="space-y-3">
              <Input label="Current Password" type="password" error={pwForm.formState.errors.current_password?.message} {...pwForm.register("current_password")} />
              <Input label="New Password" type="password" error={pwForm.formState.errors.new_password?.message} {...pwForm.register("new_password")} />
              <Input label="Confirm New Password" type="password" error={pwForm.formState.errors.confirm_password?.message} {...pwForm.register("confirm_password")} />
              <Button type="submit" variant="outline" disabled={pwMut.isPending}>
                Update Password
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>HR Support Tickets & Requests</CardTitle></CardHeader>
        <DataTable
          rows={ticketsData?.results || []}
          columns={[
            { key: "title", header: "Subject" },
            { key: "employee_name", header: "Employee" },
            { key: "category", header: "Category" },
            { key: "priority", header: "Priority", render: (r) => <Badge tone={statusTone(r.priority)}>{r.priority}</Badge> },
            { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
            { key: "created_at", header: "Submitted", render: (r) => formatDate(r.created_at) },
          ]}
        />
      </Card>

      <Modal open={ticketOpen} onClose={() => setTicketOpen(false)} title="Submit HR Support Request">
        <form onSubmit={ticketForm.handleSubmit((v) => ticketMut.mutate(v))} className="space-y-4">
          <Input label="Subject" error={ticketForm.formState.errors.title?.message} {...ticketForm.register("title")} />
          <div className="grid grid-cols-2 gap-3">
            <Select label="Category" {...ticketForm.register("category")}>
              <option value="DOCUMENTS">Letters & Documents</option>
              <option value="PAYROLL">Payroll & Tax</option>
              <option value="IT_ACCESS">IT & Access</option>
              <option value="POLICY">Policy Clarification</option>
              <option value="OTHER">Other</option>
            </Select>
            <Select label="Priority" {...ticketForm.register("priority")}>
              <option value="LOW">Low</option>
              <option value="MEDIUM">Medium</option>
              <option value="HIGH">High</option>
              <option value="URGENT">Urgent</option>
            </Select>
          </div>
          <Textarea label="Description" rows={3} error={ticketForm.formState.errors.description?.message} {...ticketForm.register("description")} />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setTicketOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={ticketMut.isPending}>Submit Request</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
