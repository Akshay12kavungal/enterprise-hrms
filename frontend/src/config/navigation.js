import {
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  Calendar,
  CalendarCheck,
  Clock,
  CreditCard,
  FileSpreadsheet,
  FileText,
  FolderKanban,
  Laptop,
  LayoutDashboard,
  Network,
  Receipt,
  Settings,
  ShieldCheck,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
} from "lucide-react";

export const NAV_GROUPS = [
  {
    title: null,
    items: [
      { label: "Dashboard", to: "/", icon: LayoutDashboard, roles: null },
      { label: "AI Assistant", to: "/ai/assistant", icon: Bot, roles: null },
      { label: "HR Knowledge Base", to: "/ai/documents", icon: BookOpen, roles: ["SUPER_ADMIN", "HR_ADMIN"] },
      { label: "My Profile & Tickets", to: "/self-service", icon: UserCheck, roles: null },
    ],
  },
  {
    title: "People",
    items: [
      { label: "Employee Directory", to: "/people/employees", icon: Users, roles: null },
      { label: "Departments", to: "/people/departments", icon: Building2, roles: null },
      { label: "Designations", to: "/people/designations", icon: Award, roles: null },
      { label: "Organization Chart", to: "/people/org-chart", icon: Network, roles: null },
    ],
  },
  {
    title: "Attendance",
    items: [
      { label: "Attendance Overview", to: "/attendance/overview", icon: CalendarCheck, roles: null },
      { label: "Attendance Records", to: "/attendance/records", icon: Clock, roles: null },
      { label: "Shifts", to: "/attendance/shifts", icon: Clock, roles: null },
      { label: "Work From Home", to: "/attendance/wfh", icon: Laptop, roles: null },
    ],
  },
  {
    title: "Leave",
    items: [
      { label: "Leave Dashboard", to: "/leave/dashboard", icon: Calendar, roles: null },
      { label: "Leave Requests", to: "/leave/requests", icon: FileText, roles: null },
      { label: "Leave Policies", to: "/leave/policies", icon: ShieldCheck, roles: null },
      { label: "Holiday Calendar", to: "/leave/holidays", icon: Calendar, roles: null },
    ],
  },
  {
    title: "Payroll",
    items: [
      { label: "Payroll Dashboard", to: "/payroll/dashboard", icon: CreditCard, roles: ["PAYROLL_ADMIN"] },
      { label: "Salary Structures", to: "/payroll/structures", icon: Receipt, roles: ["PAYROLL_ADMIN"] },
      { label: "Payroll Processing", to: "/payroll/processing", icon: CreditCard, roles: ["PAYROLL_ADMIN"] },
      { label: "Payslips", to: "/payroll/payslips", icon: FileText, roles: null },
    ],
  },
  {
    title: "Talent",
    items: [
      { label: "Recruitment", to: "/talent/recruitment", icon: Briefcase, roles: ["HR_ADMIN"] },
      { label: "Candidates", to: "/talent/candidates", icon: UserPlus, roles: ["HR_ADMIN"] },
      { label: "Interviews", to: "/talent/interviews", icon: Users, roles: ["HR_ADMIN", "MANAGER"] },
      { label: "Onboarding", to: "/talent/onboarding", icon: UserCheck, roles: ["HR_ADMIN", "EMPLOYEE"] },
    ],
  },
  {
    title: "Performance",
    items: [
      { label: "Goals", to: "/performance/goals", icon: Award, roles: null },
      { label: "Reviews", to: "/performance/reviews", icon: FileText, roles: null },
      { label: "Appraisals", to: "/performance/appraisals", icon: BarChart3, roles: ["HR_ADMIN", "MANAGER"] },
    ],
  },
  {
    title: "Operations",
    items: [
      { label: "Assets", to: "/operations/assets", icon: Laptop, roles: null },
      { label: "Projects", to: "/operations/projects", icon: FolderKanban, roles: null },
      { label: "Timesheets", to: "/operations/timesheets", icon: Clock, roles: null },
    ],
  },
  {
    title: "Employee Lifecycle",
    items: [
      { label: "Resignations", to: "/lifecycle/resignations", icon: UserMinus, roles: null },
      { label: "Exit Management", to: "/lifecycle/exits", icon: ShieldCheck, roles: ["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"] },
    ],
  },
  {
    title: "Reports",
    items: [
      { label: "Analytics", to: "/reports/analytics", icon: BarChart3, roles: ["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"] },
      { label: "Exports", to: "/reports/exports", icon: FileSpreadsheet, roles: ["HR_ADMIN", "PAYROLL_ADMIN", "MANAGER"] },
    ],
  },
  {
    title: "Settings",
    items: [
      { label: "Company Settings", to: "/settings/company", icon: Settings, roles: ["SUPER_ADMIN", "HR_ADMIN"] },
      { label: "Users & Permissions", to: "/settings/users", icon: ShieldCheck, roles: ["SUPER_ADMIN", "HR_ADMIN"] },
      { label: "Notifications", to: "/settings/notifications", icon: Bell, roles: null },
      { label: "Audit Logs", to: "/settings/audit-logs", icon: FileText, roles: ["SUPER_ADMIN", "HR_ADMIN", "PAYROLL_ADMIN"] },
    ],
  },
];
