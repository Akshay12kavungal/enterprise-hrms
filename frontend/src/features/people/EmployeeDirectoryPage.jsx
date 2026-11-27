import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Eye, LayoutGrid, List, UserPlus } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { api } from "../../lib/api";
import { extractErrorMessage } from "../../lib/utils";
import {
  AlertBanner,
  AvatarInitials,
  Badge,
  Button,
  Card,
  CardContent,
  DataTable,
  Input,
  Modal,
  PageHeader,
  PaginationBar,
  SearchFilterBar,
  Select,
  statusTone,
} from "../../components/ui";
import { EmployeeProfileModal } from "./EmployeeProfileModal";

const empSchema = z.object({
  first_name: z.string().min(1, "First name is required"),
  last_name: z.string().min(1, "Last name is required"),
  work_email: z.string().email("Valid work email is required"),
  phone: z.string().optional(),
  department: z.string().optional(),
  designation: z.string().optional(),
  work_location: z.string().optional(),
  employment_type: z.string(),
  joining_date: z.string().min(1, "Joining date is required"),
});

export function EmployeeDirectoryPage() {
  const { hasRole } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [searchParams] = useSearchParams();
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [deptFilter, setDeptFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [viewMode, setViewMode] = useState("table");
  const [page, setPage] = useState(1);
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedEmpId, setSelectedEmpId] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const q = searchParams.get("search");
    if (q !== null) setSearch(q);
  }, [searchParams]);

  const { data, isLoading } = useQuery({
    queryKey: ["employees", search, deptFilter, statusFilter, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page) });
      if (search) params.set("search", search);
      if (deptFilter) params.set("department", deptFilter);
      if (statusFilter) params.set("status", statusFilter);
      return (await api.get(`/employees/?${params.toString()}`)).data;
    },
  });

  const { data: depts } = useQuery({ queryKey: ["departments"], queryFn: async () => (await api.get("/organization/departments/?page_size=100")).data.results });
  const { data: desigs } = useQuery({ queryKey: ["designations"], queryFn: async () => (await api.get("/organization/designations/?page_size=100")).data.results });
  const { data: locs } = useQuery({ queryKey: ["locations"], queryFn: async () => (await api.get("/organization/locations/?page_size=100")).data.results });

  const form = useForm({
    resolver: zodResolver(empSchema),
    defaultValues: { employment_type: "FULL_TIME", joining_date: new Date().toISOString().slice(0, 10) },
  });

  const createMut = useMutation({
    mutationFn: (vals) =>
      api.post("/employees/", {
        ...vals,
        department: vals.department ? Number(vals.department) : null,
        designation: vals.designation ? Number(vals.designation) : null,
        work_location: vals.work_location ? Number(vals.work_location) : null,
      }),
    onSuccess: (res) => {
      toast.success(`Employee ${res.data.employee_id} created.`);
      qc.invalidateQueries({ queryKey: ["employees"] });
      setCreateOpen(false);
      form.reset();
      setErrorMsg("");
    },
    onError: (e) => setErrorMsg(extractErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Employee Directory"
        subtitle={`${data?.count || 0} employees across departments and office locations`}
        actions={
          <div className="flex items-center gap-2">
            <div className="flex rounded-lg border border-slate-200 bg-white p-0.5 dark:border-slate-700 dark:bg-slate-900">
              <button
                onClick={() => setViewMode("table")}
                className={`rounded-md p-1.5 ${viewMode === "table" ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300" : "text-slate-400"}`}
                title="Table view"
              >
                <List className="h-4 w-4" />
              </button>
              <button
                onClick={() => setViewMode("grid")}
                className={`rounded-md p-1.5 ${viewMode === "grid" ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300" : "text-slate-400"}`}
                title="Card grid view"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
            </div>
            {hasRole("SUPER_ADMIN", "HR_ADMIN") && (
              <Button onClick={() => setCreateOpen(true)}>
                <UserPlus className="h-4 w-4" /> Add Employee
              </Button>
            )}
          </div>
        }
      />

      <Card>
        <SearchFilterBar
          searchValue={search}
          onSearchChange={(val) => {
            setSearch(val);
            setPage(1);
          }}
          placeholder="Search name, ID, email..."
        >
          <select
            value={deptFilter}
            onChange={(e) => {
              setDeptFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All Departments</option>
            {(depts || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="PROBATION">Probation</option>
            <option value="NOTICE_PERIOD">Notice Period</option>
            <option value="RESIGNED">Resigned</option>
          </select>
        </SearchFilterBar>

        {viewMode === "table" ? (
          <DataTable
            loading={isLoading}
            rows={data?.results || []}
            columns={[
              { key: "employee_id", header: "Emp ID", render: (r) => <span className="font-mono text-xs font-semibold text-indigo-700 dark:text-indigo-300">{r.employee_id}</span> },
              {
                key: "full_name",
                header: "Employee",
                render: (r) => (
                  <div className="flex items-center gap-3">
                    <AvatarInitials name={r.full_name} size="sm" />
                    <div>
                      <p className="font-medium text-slate-900 dark:text-slate-100">{r.full_name}</p>
                      <p className="text-xs text-slate-500">{r.work_email}</p>
                    </div>
                  </div>
                ),
              },
              { key: "department_name", header: "Department" },
              { key: "designation_title", header: "Designation" },
              { key: "location_name", header: "Location" },
              { key: "status", header: "Status", render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
              {
                key: "actions",
                header: "",
                render: (r) => (
                  <Button size="sm" variant="ghost" onClick={() => setSelectedEmpId(r.id)}>
                    <Eye className="h-3.5 w-3.5" /> Profile
                  </Button>
                ),
              },
            ]}
          />
        ) : (
          <CardContent>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {(data?.results || []).map((r) => (
                <div
                  key={r.id}
                  onClick={() => setSelectedEmpId(r.id)}
                  className="cursor-pointer rounded-xl border border-slate-200/90 p-4 transition-all hover:border-indigo-300 hover:shadow-sm dark:border-slate-800 dark:hover:border-indigo-700"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <AvatarInitials name={r.full_name} size="md" />
                      <div>
                        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{r.full_name}</p>
                        <p className="text-xs text-slate-500">{r.designation_title || "Employee"}</p>
                      </div>
                    </div>
                    <Badge tone={statusTone(r.status)}>{r.status}</Badge>
                  </div>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800">
                    <span>{r.department_name || "—"}</span>
                    <span className="font-mono text-[11px] font-medium">{r.employee_id}</span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        )}

        <PaginationBar
          page={page}
          hasPrevious={!!data?.previous}
          hasNext={!!data?.next}
          totalCount={data?.count}
          onPageChange={setPage}
        />
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Add New Employee" subtitle="Auto-generates employee ID and login credentials" maxWidth="max-w-2xl">
        <div className="mb-3"><AlertBanner tone="error" message={errorMsg} /></div>
        <form onSubmit={form.handleSubmit((v) => createMut.mutate(v))} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Input label="First Name" error={form.formState.errors.first_name?.message} {...form.register("first_name")} />
            <Input label="Last Name" error={form.formState.errors.last_name?.message} {...form.register("last_name")} />
            <Input label="Work Email" type="email" error={form.formState.errors.work_email?.message} {...form.register("work_email")} />
            <Input label="Phone" {...form.register("phone")} />
            <Select label="Department" {...form.register("department")}>
              <option value="">Select Department</option>
              {(depts || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </Select>
            <Select label="Designation" {...form.register("designation")}>
              <option value="">Select Designation</option>
              {(desigs || []).map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
            </Select>
            <Select label="Work Location" {...form.register("work_location")}>
              <option value="">Select Location</option>
              {(locs || []).map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
            </Select>
            <Select label="Employment Type" {...form.register("employment_type")}>
              <option value="FULL_TIME">Full Time</option>
              <option value="PART_TIME">Part Time</option>
              <option value="CONTRACT">Contract</option>
              <option value="INTERN">Intern</option>
            </Select>
            <Input label="Joining Date" type="date" error={form.formState.errors.joining_date?.message} {...form.register("joining_date")} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createMut.isPending}>{createMut.isPending ? "Creating..." : "Create Employee"}</Button>
          </div>
        </form>
      </Modal>

      <EmployeeProfileModal employeeId={selectedEmpId} onClose={() => setSelectedEmpId(null)} />
    </div>
  );
}
