import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { Building2, CheckCircle2, Eye, EyeOff, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { api } from "../../lib/api";
import { extractErrorMessage } from "../../lib/utils";
import { AlertBanner, Button, Input } from "../../components/ui";

const loginSchema = z.object({
  email: z.string().email("Enter a valid corporate email"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});

const DEMO_ACCOUNTS = [
  { label: "Super Admin", role: "Full System", email: "admin@acmetech.io" },
  { label: "HR Admin", role: "People & Ops", email: "hr@acmetech.io" },
  { label: "Payroll Admin", role: "Finance & Tax", email: "payroll@acmetech.io" },
  { label: "Manager", role: "Team Lead", email: "manager@acmetech.io" },
  { label: "Employee", role: "Self-Service", email: "employee@acmetech.io" },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [resetMode, setResetMode] = useState(false);
  const [resetMsg, setResetMsg] = useState("");

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values) => {
    setError("");
    try {
      await login(values.email, values.password);
      navigate("/");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleResetRequest = async (e) => {
    e.preventDefault();
    const email = e.target.reset_email.value;
    try {
      const { data } = await api.post("/auth/password-reset/", { email });
      setResetMsg(data.detail);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="grid min-h-screen bg-slate-50 lg:grid-cols-12 dark:bg-slate-950">
      <div className="flex flex-col justify-center px-6 py-12 sm:px-12 lg:col-span-6 lg:px-16 xl:px-24">
        <div className="mx-auto w-full max-w-md">
          <div className="mb-8 flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-900 text-white shadow-sm dark:bg-indigo-600">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
                AcmeHR Enterprise
              </h1>
              <p className="text-xs text-slate-500">Human Resource & Payroll Operations Platform</p>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              {resetMode ? "Reset your password" : "Sign in to your workspace"}
            </h2>
            <p className="mt-1 mb-5 text-xs text-slate-500">
              {resetMode
                ? "Enter your work email and we'll dispatch a reset token."
                : "Use your corporate credentials to access your role dashboard."}
            </p>

            <div className="space-y-3">
              <AlertBanner tone="error" message={error} />
              <AlertBanner tone="success" message={resetMsg} />
            </div>

            {!resetMode ? (
              <form onSubmit={handleSubmit(onSubmit)} className="mt-3 space-y-4">
                <Input
                  label="Work Email"
                  type="email"
                  placeholder="name@acmetech.io"
                  error={errors.email?.message}
                  {...register("email")}
                />
                <div className="relative">
                  <Input
                    label="Password"
                    type={showPassword ? "text" : "password"}
                    placeholder="••••••••"
                    error={errors.password?.message}
                    {...register("password")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute top-[29px] right-2.5 rounded p-1 text-slate-400 hover:text-slate-600"
                    aria-label="Toggle password visibility"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">JWT Session Protected</span>
                  <button
                    type="button"
                    onClick={() => setResetMode(true)}
                    className="font-medium text-indigo-700 hover:underline dark:text-indigo-400"
                  >
                    Forgot password?
                  </button>
                </div>

                <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
                  <Lock className="h-4 w-4" />
                  {isSubmitting ? "Signing in..." : "Sign In"}
                </Button>

                <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
                  <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Demo Role Quick-Fill (Password: Demo@1234)
                  </p>
                  <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                    {DEMO_ACCOUNTS.map((acc) => (
                      <button
                        key={acc.email}
                        type="button"
                        onClick={() => {
                          setValue("email", acc.email);
                          setValue("password", "Demo@1234");
                        }}
                        className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-left transition-colors hover:border-indigo-300 hover:bg-indigo-50/50 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <p className="text-[11px] font-semibold text-slate-800 dark:text-slate-200">{acc.label}</p>
                        <p className="text-[10px] text-slate-400">{acc.role}</p>
                      </button>
                    ))}
                  </div>
                </div>
              </form>
            ) : (
              <form onSubmit={handleResetRequest} className="mt-3 space-y-4">
                <Input label="Account Email" name="reset_email" type="email" required placeholder="you@acmetech.io" />
                <Button type="submit" size="lg" className="w-full">
                  <Mail className="h-4 w-4" /> Send Reset Instructions
                </Button>
                <button
                  type="button"
                  onClick={() => {
                    setResetMode(false);
                    setResetMsg("");
                  }}
                  className="w-full text-center text-xs font-medium text-slate-500 hover:underline"
                >
                  Back to Sign In
                </button>
              </form>
            )}
          </div>
        </div>
      </div>

      <div className="hidden flex-col justify-between bg-slate-900 p-12 text-slate-100 lg:col-span-6 lg:flex">
        <div className="flex items-center gap-2 text-xs font-medium text-indigo-300">
          <ShieldCheck className="h-4 w-4" /> Role-Based Access Control · Encrypted Audit Trail
        </div>

        <div className="max-w-md space-y-6">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white">
            Unified People, Payroll & Operations for Growing Tech Teams.
          </h2>
          <p className="text-sm leading-relaxed text-slate-300">
            Designed for 50–500 person engineering and IT organizations with real-time attendance, holiday-aware leave workflows, and configurable India-ready statutory payroll.
          </p>
          <div className="space-y-3 pt-2 text-sm text-slate-200">
            {[
              "Configurable EPF, ESI, Professional Tax, TDS & Gratuity Engine",
              "Manager & HR multi-stage approvals with immutable audit logs",
              "Candidate-to-employee onboarding, IT asset tracking & exit F&F",
            ].map((item) => (
              <div key={item} className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                <span className="text-xs text-slate-300">{item}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="text-xs text-slate-500">
          Acme Tech Solutions HRMS · PostgreSQL + Django 5.2 LTS + React
        </p>
      </div>
    </div>
  );
}
