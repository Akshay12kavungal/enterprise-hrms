# Role and Permission Matrix

The HRMS implements five canonical roles enforced at the Django REST Framework API layer via custom permission classes (`HasModulePermission`, `IsOwnerOrHR`, `IsManagerOfEmployee`, `CanAccessSensitiveEmployeeData`, etc.). Frontend navigation and action buttons reflect these permissions, while all security enforcement occurs server-side.

## 1. Roles Overview

| Role Code | Display Name | Intended Users | Scope |
| :--- | :--- | :--- | :--- |
| `SUPER_ADMIN` | Super Admin | IT / System Administrators, CTO/COO | Full system configuration, user/role management, audit logs, all modules |
| `HR_ADMIN` | HR Admin | HR Managers, HR Generalists, Talent Acquisition | Employees, organization, attendance, leave, recruitment, onboarding, performance, assets, offboarding |
| `PAYROLL_ADMIN` | Payroll / Finance Admin | Finance / Payroll Specialists | Salary structures, statutory rules, payroll runs, payslips, F&F financial settlement, payroll reports |
| `MANAGER` | Manager / Team Lead | Engineering Managers, Team Leads | View direct/reporting team, approve/reject team leave, attendance corrections, timesheets, reviews, resignations |
| `EMPLOYEE` | Employee | All Staff | Self-service profile, attendance check-in/out, leave requests, payslips, goals, timesheets, assigned assets, HR tickets |

## 2. Module Permission Matrix

Legend: **C** = Create, **R** = Read, **U** = Update, **D** = Delete, **A** = Approve/Action, **Self** = Own records only, **Team** = Direct reports only.

| Module / Resource | Super Admin | HR Admin | Payroll Admin | Manager | Employee |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Users & Roles** | CRUD | R | - | - | Self (profile/pw) |
| **Company Settings & Org** | CRUD | CRUD | R | R | R |
| **Employee Directory (Public Fields)** | CRUD | CRUD | R | R (All dir) / U(Team) | R (Public dir) / U(Self permitted) |
| **Employee Sensitive Data (Salary, Bank, PAN/Aadhaar, Docs)** | CRUD | CRUD (Docs/ID; Salary R) | CRUD (Salary/Bank) | - | R (Self) |
| **Attendance Records** | CRUD | CRUD | R (Summary) | R / A (Team corrections) | R / C (Self check-in/correction) |
| **Shifts & WFH** | CRUD | CRUD | R | R (Team) | R (Self) |
| **Leave Policies & Types** | CRUD | CRUD | R | R | R |
| **Leave Requests** | CRUD / A | CRUD / A (Override) | R | R / A (Team) | C / R / Cancel (Self) |
| **Salary Structures & Statutory Rules** | CRUD | R | CRUD | - | - |
| **Payroll Runs & Payslips** | CRUD / A | R (Summary) | CRUD / A / Lock | - | R / PDF (Self payslips) |
| **Recruitment & Candidates** | CRUD | CRUD | - | R / Feedback (Assigned interviews) | - |
| **Onboarding Checklists** | CRUD | CRUD | R | R (Team) | R / U (Self tasks) |
| **Performance Cycles & Reviews** | CRUD | CRUD | - | R / U / A (Team) | R / U (Self assessment & goals) |
| **Assets & Assignments** | CRUD | CRUD | R | R (Team) | R (Assigned) |
| **Projects & Timesheets** | CRUD | R | R (Billing) | CRUD (Projects) / A (Team timesheets) | R (Assigned) / C U (Self timesheets) |
| **Resignations & Exit Management** | CRUD / A | CRUD / A | U (F&F Settlement) | R / A (Team) | C / R (Self resignation) |
| **HR Support Tickets & Announcements** | CRUD | CRUD | R / U (Payroll tickets) | R | C / R (Self tickets & all announcements) |
| **Reports & Exports** | All | HR/Att/Leave/Talent/Assets | Payroll/Att/Leave | Team Att/Leave/Perf/Timesheets | - |
| **Audit Logs** | R | R (HR actions) | R (Payroll actions) | - | - |

## 3. Sensitive Data Protection Rules

1. **Bank Account, PAN, Aadhaar / National ID, Tax Declarations**:
   - Returned only to `SUPER_ADMIN`, `PAYROLL_ADMIN`, `HR_ADMIN` (for KYC documents), or the owning `EMPLOYEE` (with masked display options where appropriate).
   - Explicitly excluded from directory serializers and manager serializers.
2. **Salary & Compensation (`EmployeeSalary`, `PayrollItem`, `Payslip`)**:
   - Accessible only to `SUPER_ADMIN`, `PAYROLL_ADMIN`, and the owning `EMPLOYEE` (for their own finalized/published payslips and salary summary).
   - `HR_ADMIN` can view CTC summary during onboarding/revisions if configured, or `PAYROLL_ADMIN` manages salary components; managers cannot view compensation of peers or arbitrary employees.
3. **Audit Logging**:
   - All role changes, salary revisions, payroll locking/reopening, HR leave overrides, document downloads, and user deactivations write immutable entries to `AuditLog`.
