import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import { AppLayout } from "./components/layout/AppLayout";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";

import { LoginPage } from "./features/auth/LoginPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { SelfServicePage } from "./features/self-service/SelfServicePage";
import { EmployeeDirectoryPage } from "./features/people/EmployeeDirectoryPage";
import { DepartmentsPage } from "./features/people/DepartmentsPage";
import { DesignationsPage } from "./features/people/DesignationsPage";
import { OrgChartPage } from "./features/people/OrgChartPage";
import { AttendanceOverviewPage } from "./features/attendance/AttendanceOverviewPage";
import { AttendanceRecordsPage } from "./features/attendance/AttendanceRecordsPage";
import { ShiftsPage } from "./features/attendance/ShiftsPage";
import { WFHPage } from "./features/attendance/WFHPage";
import { LeaveDashboardPage } from "./features/leave/LeaveDashboardPage";
import { LeaveRequestsPage } from "./features/leave/LeaveRequestsPage";
import { LeavePoliciesPage } from "./features/leave/LeavePoliciesPage";
import { HolidaysPage } from "./features/leave/HolidaysPage";
import { PayrollDashboardPage } from "./features/payroll/PayrollDashboardPage";
import { SalaryStructuresPage } from "./features/payroll/SalaryStructuresPage";
import { PayrollProcessingPage } from "./features/payroll/PayrollProcessingPage";
import { PayslipsPage } from "./features/payroll/PayslipsPage";
import { RecruitmentPage } from "./features/talent/RecruitmentPage";
import { CandidatesPage } from "./features/talent/CandidatesPage";
import { InterviewsPage } from "./features/talent/InterviewsPage";
import { OnboardingPage } from "./features/talent/OnboardingPage";
import { GoalsPage } from "./features/performance/GoalsPage";
import { ReviewsPage } from "./features/performance/ReviewsPage";
import { AppraisalsPage } from "./features/performance/AppraisalsPage";
import { AssetsPage } from "./features/operations/AssetsPage";
import { ProjectsPage } from "./features/operations/ProjectsPage";
import { TimesheetsPage } from "./features/operations/TimesheetsPage";
import { ResignationsPage } from "./features/lifecycle/ResignationsPage";
import { ExitManagementPage } from "./features/lifecycle/ExitManagementPage";
import { AnalyticsPage } from "./features/reports/AnalyticsPage";
import { ExportsPage } from "./features/reports/ExportsPage";
import { CompanySettingsPage } from "./features/settings/CompanySettingsPage";
import { UsersPermissionsPage } from "./features/settings/UsersPermissionsPage";
import { NotificationsPage } from "./features/settings/NotificationsPage";
import { AuditLogsPage } from "./features/settings/AuditLogsPage";
import { AIAssistantPage } from "./features/ai/AIAssistantPage";
import { KnowledgeDocumentsPage } from "./features/ai/KnowledgeDocumentsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/self-service" element={<SelfServicePage />} />

        <Route path="/people/employees" element={<EmployeeDirectoryPage />} />
        <Route path="/people/departments" element={<DepartmentsPage />} />
        <Route path="/people/designations" element={<DesignationsPage />} />
        <Route path="/people/org-chart" element={<OrgChartPage />} />

        <Route path="/attendance/overview" element={<AttendanceOverviewPage />} />
        <Route path="/attendance/records" element={<AttendanceRecordsPage />} />
        <Route path="/attendance/shifts" element={<ShiftsPage />} />
        <Route path="/attendance/wfh" element={<WFHPage />} />

        <Route path="/leave/dashboard" element={<LeaveDashboardPage />} />
        <Route path="/leave/requests" element={<LeaveRequestsPage />} />
        <Route path="/leave/policies" element={<LeavePoliciesPage />} />
        <Route path="/leave/holidays" element={<HolidaysPage />} />

        <Route path="/payroll/dashboard" element={<ProtectedRoute roles={["PAYROLL_ADMIN"]}><PayrollDashboardPage /></ProtectedRoute>} />
        <Route path="/payroll/structures" element={<ProtectedRoute roles={["PAYROLL_ADMIN"]}><SalaryStructuresPage /></ProtectedRoute>} />
        <Route path="/payroll/processing" element={<ProtectedRoute roles={["PAYROLL_ADMIN"]}><PayrollProcessingPage /></ProtectedRoute>} />
        <Route path="/payroll/payslips" element={<PayslipsPage />} />

        <Route path="/talent/recruitment" element={<ProtectedRoute roles={["HR_ADMIN"]}><RecruitmentPage /></ProtectedRoute>} />
        <Route path="/talent/candidates" element={<ProtectedRoute roles={["HR_ADMIN"]}><CandidatesPage /></ProtectedRoute>} />
        <Route path="/talent/interviews" element={<ProtectedRoute roles={["HR_ADMIN", "MANAGER"]}><InterviewsPage /></ProtectedRoute>} />
        <Route path="/talent/onboarding" element={<OnboardingPage />} />

        <Route path="/performance/goals" element={<GoalsPage />} />
        <Route path="/performance/reviews" element={<ReviewsPage />} />
        <Route path="/performance/appraisals" element={<ProtectedRoute roles={["HR_ADMIN", "MANAGER"]}><AppraisalsPage /></ProtectedRoute>} />

        <Route path="/operations/assets" element={<AssetsPage />} />
        <Route path="/operations/projects" element={<ProjectsPage />} />
        <Route path="/operations/timesheets" element={<TimesheetsPage />} />

        <Route path="/lifecycle/resignations" element={<ResignationsPage />} />
        <Route path="/lifecycle/exits" element={<ProtectedRoute roles={["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"]}><ExitManagementPage /></ProtectedRoute>} />

        <Route path="/reports/analytics" element={<ProtectedRoute roles={["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"]}><AnalyticsPage /></ProtectedRoute>} />
        <Route path="/reports/exports" element={<ProtectedRoute roles={["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"]}><ExportsPage /></ProtectedRoute>} />

        <Route path="/settings/company" element={<ProtectedRoute roles={["SUPER_ADMIN", "HR_ADMIN"]}><CompanySettingsPage /></ProtectedRoute>} />
        <Route path="/settings/users" element={<ProtectedRoute roles={["SUPER_ADMIN", "HR_ADMIN"]}><UsersPermissionsPage /></ProtectedRoute>} />
        <Route path="/settings/notifications" element={<NotificationsPage />} />
        <Route path="/settings/audit-logs" element={<ProtectedRoute roles={["SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN"]}><AuditLogsPage /></ProtectedRoute>} />

        <Route path="/ai/assistant" element={<AIAssistantPage />} />
        <Route path="/ai/documents" element={<ProtectedRoute roles={["SUPER_ADMIN", "HR_ADMIN"]}><KnowledgeDocumentsPage /></ProtectedRoute>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
