import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Users,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { api } from "../../lib/api";
import { extractErrorMessage } from "../../lib/utils";
import { AlertBanner, Button, Input } from "../../components/ui";

const loginSchema = z.object({
  email: z.string().email("Enter a valid corporate email"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});

const DEMO_ACCOUNTS = [
  { label: "Super Admin", role: "Full System", email: "admin@acmetech.io", dot: "bg-indigo-500" },
  { label: "HR Admin", role: "People & Ops", email: "hr@acmetech.io", dot: "bg-emerald-500" },
  { label: "Payroll Admin", role: "Finance & Tax", email: "payroll@acmetech.io", dot: "bg-amber-500" },
  { label: "Manager", role: "Team Lead", email: "manager@acmetech.io", dot: "bg-sky-500" },
  { label: "Employee", role: "Self-Service", email: "employee@acmetech.io", dot: "bg-violet-500" },
];

export function LoginPage() {
  const { login } = useAuth();
  const theme = useTheme();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [resetMode, setResetMode] = useState(false);
  const [resetMsg, setResetMsg] = useState("");
  const [selectedDemo, setSelectedDemo] = useState("");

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
    setError("");
    setResetMsg("");
    const email = e.target.reset_email.value;
    try {
      const { data } = await api.post("/auth/password-reset/", { email });
      setResetMsg(data.detail);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleDemoFill = (acc) => {
    setSelectedDemo(acc.email);
    setValue("email", acc.email, { shouldValidate: true });
    setValue("password", "Demo@1234", { shouldValidate: true });
    setError("");
  };

  return (
    <div className="grid min-h-screen bg-slate-50 lg:grid-cols-12 dark:bg-slate-950">
      {/* Left: Auth Form Panel */}
      <div className="bg-dot-grid relative flex flex-col justify-between px-6 py-8 sm:px-12 lg:col-span-6 lg:px-14 xl:px-20">
        {/* Top bar: Brand + Theme Toggle */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-md shadow-indigo-900/20">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-slate-100">
                  AcmeHR
                </h1>
                <span className="rounded-md bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-700 ring-1 ring-inset ring-indigo-200/80 dark:bg-indigo-950/70 dark:text-indigo-300 dark:ring-indigo-800">
                  Enterprise
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                People, Payroll &amp; Operations Platform
              </p>
            </div>
          </div>

          {theme && (
            <button
              type="button"
              onClick={theme.toggleTheme}
              className="rounded-xl border border-slate-200/90 bg-white/80 p-2 text-slate-500 shadow-2xs backdrop-blur-xs transition-colors hover:bg-white hover:text-slate-800 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              title="Toggle light/dark mode"
              aria-label="Toggle light/dark mode"
            >
              {theme.dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          )}
        </div>

        {/* Center Card */}
        <div className="mx-auto my-8 w-full max-w-md">
          <div className="rounded-2xl border border-slate-200/90 bg-white/95 p-7 shadow-xl shadow-slate-200/50 backdrop-blur-sm sm:p-8 dark:border-slate-800 dark:bg-slate-900/95 dark:shadow-none">
            <div className="mb-6">
              <h2 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
                {resetMode ? "Reset your password" : "Welcome back"}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                {resetMode
                  ? "Enter your corporate email and we'll dispatch a secure reset token."
                  : "Sign in with your corporate credentials to access your role workspace."}
              </p>
            </div>

            <div className="space-y-3">
              <AlertBanner tone="error" message={error} />
              <AlertBanner tone="success" message={resetMsg} />
            </div>

            {!resetMode ? (
              <form onSubmit={handleSubmit(onSubmit)} className="mt-4 space-y-4">
                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                    Work Email
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      type="email"
                      placeholder="name@acmetech.io"
                      className={`w-full rounded-xl border bg-white py-2.5 pr-3.5 pl-9 text-sm text-slate-900 shadow-2xs transition-all placeholder:text-slate-400 focus:outline-none focus:ring-2 dark:bg-slate-950 dark:text-slate-100 ${
                        errors.email
                          ? "border-rose-500 focus:border-rose-500 focus:ring-rose-500/15"
                          : "border-slate-200 focus:border-indigo-600 focus:ring-indigo-500/15 dark:border-slate-700 dark:focus:border-indigo-500"
                      }`}
                      {...register("email")}
                    />
                  </div>
                  {errors.email?.message && (
                    <p className="text-xs text-rose-600 dark:text-rose-400">{errors.email.message}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                      Password
                    </label>
                    <button
                      type="button"
                      onClick={() => {
                        setResetMode(true);
                        setError("");
                      }}
                      className="text-xs font-medium text-indigo-600 transition-colors hover:text-indigo-700 hover:underline dark:text-indigo-400 dark:hover:text-indigo-300"
                    >
                      Forgot password?
                    </button>
                  </div>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      type={showPassword ? "text" : "password"}
                      placeholder="••••••••"
                      className={`w-full rounded-xl border bg-white py-2.5 pr-10 pl-9 text-sm text-slate-900 shadow-2xs transition-all placeholder:text-slate-400 focus:outline-none focus:ring-2 dark:bg-slate-950 dark:text-slate-100 ${
                        errors.password
                          ? "border-rose-500 focus:border-rose-500 focus:ring-rose-500/15"
                          : "border-slate-200 focus:border-indigo-600 focus:ring-indigo-500/15 dark:border-slate-700 dark:focus:border-indigo-500"
                      }`}
                      {...register("password")}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((s) => !s)}
                      className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-300"
                      aria-label="Toggle password visibility"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {errors.password?.message && (
                    <p className="text-xs text-rose-600 dark:text-rose-400">{errors.password.message}</p>
                  )}
                </div>

                <Button
                  type="submit"
                  size="lg"
                  className="mt-1 w-full rounded-xl shadow-sm shadow-indigo-700/20"
                  disabled={isSubmitting}
                >
                  <KeyRound className="h-4 w-4" />
                  {isSubmitting ? "Signing in..." : "Sign In"}
                  {!isSubmitting && <ArrowRight className="h-4 w-4 opacity-80" />}
                </Button>

                {/* Demo Role Quick-Fill */}
                <div className="mt-5 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="mb-2.5 flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      <Sparkles className="h-3 w-3 text-indigo-500" />
                      Demo Role Quick-Fill
                    </span>
                    <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-500 ring-1 ring-slate-200/80 dark:bg-slate-900 dark:text-slate-400 dark:ring-slate-700">
                      Demo@1234
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {DEMO_ACCOUNTS.map((acc) => {
                      const active = selectedDemo === acc.email;
                      return (
                        <button
                          key={acc.email}
                          type="button"
                          onClick={() => handleDemoFill(acc)}
                          className={`group rounded-lg border px-2.5 py-2 text-left transition-all ${
                            active
                              ? "border-indigo-500 bg-indigo-50/80 ring-1 ring-indigo-500/30 dark:border-indigo-500 dark:bg-indigo-950/50"
                              : "border-slate-200/90 bg-white hover:border-indigo-300 hover:bg-indigo-50/40 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700 dark:hover:bg-slate-800/80"
                          }`}
                        >
                          <div className="flex items-center gap-1.5">
                            <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${acc.dot}`} />
                            <p className="truncate text-[11px] font-semibold text-slate-800 dark:text-slate-200">
                              {acc.label}
                            </p>
                          </div>
                          <p className="mt-0.5 truncate pl-3 text-[10px] text-slate-400">{acc.role}</p>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </form>
            ) : (
              <form onSubmit={handleResetRequest} className="mt-4 space-y-4">
                <Input
                  label="Account Email"
                  name="reset_email"
                  type="email"
                  required
                  placeholder="you@acmetech.io"
                />
                <Button type="submit" size="lg" className="w-full rounded-xl">
                  <Mail className="h-4 w-4" /> Send Reset Instructions
                </Button>
                <button
                  type="button"
                  onClick={() => {
                    setResetMode(false);
                    setResetMsg("");
                    setError("");
                  }}
                  className="w-full rounded-lg py-2 text-center text-xs font-medium text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                >
                  Back to Sign In
                </button>
              </form>
            )}
          </div>
        </div>

        {/* Bottom Security Note */}
        <div className="flex items-center justify-between text-[11px] text-slate-400">
          <span>JWT Session Protected · TLS Encrypted</span>
          <span>v2.0 Enterprise</span>
        </div>
      </div>

      {/* Right: Enterprise Showcase Panel */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-slate-950 via-indigo-950 to-slate-900 p-12 text-slate-100 lg:col-span-6 lg:flex">
        {/* Ambient Glows */}
        <div className="pointer-events-none absolute -top-24 -right-24 h-96 w-96 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-sky-500/10 blur-3xl" />

        <div className="relative z-10 flex items-center gap-2 self-start rounded-full border border-indigo-400/20 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-medium text-indigo-200 backdrop-blur-sm">
          <ShieldCheck className="h-4 w-4 text-indigo-300" />
          Role-Based Access Control · Encrypted Audit Trail
        </div>

        <div className="relative z-10 max-w-lg space-y-8">
          <div className="space-y-4">
            <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white xl:text-4xl">
              Unified People, Payroll &amp; Operations for Growing Tech Teams.
            </h2>
            <p className="text-sm leading-relaxed text-slate-300">
              Built for 50–500 person engineering and IT organizations with real-time attendance, holiday-aware leave workflows, and India-ready statutory payroll.
            </p>
          </div>

          {/* Glassmorphic Snapshot Cards */}
          <div className="grid grid-cols-3 gap-3">
            {[
              { label: "Payroll Engine", value: "EPF · TDS", sub: "Statutory Ready" },
              { label: "Attendance", value: "Real-Time", sub: "Office & WFH" },
              { label: "Approvals", value: "Multi-Stage", sub: "Audit Logged" },
            ].map((stat) => (
              <div
                key={stat.label}
                className="rounded-xl border border-white/10 bg-white/5 p-3.5 backdrop-blur-md"
              >
                <p className="text-[11px] font-medium text-indigo-200/80">{stat.label}</p>
                <p className="mt-1 text-base font-semibold tracking-tight text-white">{stat.value}</p>
                <p className="mt-0.5 text-[10px] text-slate-400">{stat.sub}</p>
              </div>
            ))}
          </div>

          <div className="space-y-3 pt-1">
            {[
              "Configurable EPF, ESI, Professional Tax, TDS & Gratuity Engine",
              "Manager & HR multi-stage approvals with immutable audit logs",
              "Candidate-to-employee onboarding, IT asset tracking & exit F&F",
            ].map((item) => (
              <div key={item} className="flex items-start gap-3">
                <div className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                </div>
                <span className="text-xs leading-relaxed text-slate-300">{item}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between border-t border-white/10 pt-5 text-xs text-slate-400">
          <span className="flex items-center gap-2">
            <Users className="h-3.5 w-3.5 text-indigo-400" />
            Acme Tech Solutions HRMS
          </span>
          <span>PostgreSQL · Django 5.2 LTS · React</span>
        </div>
      </div>
    </div>
  );
}
