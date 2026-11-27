# Database Schema & ER Diagram

The database uses PostgreSQL with normalized relational models, `DecimalField` for monetary values, `DateField` for business dates, timezone-aware `DateTimeField` for timestamps, and database-level unique/check constraints.

```mermaid
erDiagram
    User ||--o{ UserRole : has
    Role ||--o{ UserRole : assigned_to
    Role ||--o{ RolePermission : grants
    Permission ||--o{ RolePermission : mapped_in

    User ||--o| Employee : links_to
    Department ||--o{ Employee : contains
    Designation ||--o{ Employee : classifies
    WorkLocation ||--o{ Employee : stationed_at
    Shift ||--o{ Employee : scheduled_on
    Employee ||--o{ Employee : reports_to

    Employee ||--o{ EmploymentHistory : tracks
    Employee ||--o{ EmployeeDocument : owns
    Employee ||--o{ EmergencyContact : has

    Employee ||--o{ AttendanceRecord : logs
    Employee ||--o{ AttendanceCorrectionRequest : submits
    Employee ||--o{ LeaveBalance : holds
    LeaveType ||--o{ LeavePolicy : configured_by
    LeaveType ||--o{ LeaveRequest : categorizes
    Employee ||--o{ LeaveRequest : requests

    SalaryStructure ||--o{ SalaryComponent : comprises
    Employee ||--o{ EmployeeSalary : assigned
    SalaryStructure ||--o{ EmployeeSalary : uses
    PayrollRun ||--o{ PayrollItem : generates
    Employee ||--o{ PayrollItem : receives
    PayrollItem ||--o| Payslip : issues

    JobOpening ||--o{ Candidate : attracts
    Candidate ||--o{ Interview : attends
    Candidate ||--o| OnboardingChecklist : converts_to

    PerformanceCycle ||--o{ PerformanceReview : spans
    Employee ||--o{ PerformanceReview : evaluated_in
    Employee ||--o{ Goal : sets

    Asset ||--o{ AssetAssignment : allocated_via
    Employee ||--o{ AssetAssignment : holds
    Project ||--o{ ProjectAssignment : staffs
    Employee ||--o{ ProjectAssignment : works_on
    Employee ||--o{ Timesheet : logs
    Project ||--o{ Timesheet : billed_to

    Employee ||--o| Resignation : submits
    Resignation ||--o{ ExitChecklistItem : requires
```

## Core Tables & Constraints

- **accounts**: `User` (custom email-based auth user), `Role`, `Permission`, `UserRole`, `PasswordResetToken`.
- **organization**: `CompanySettings` (singleton config, employee ID prefix, fiscal year), `Department`, `Designation`, `WorkLocation`, `Shift`, `Holiday`, `Announcement`.
- **employees**: `Employee` (`employee_id` unique, `user` OneToOne, `reporting_manager` self-FK), `EmployeeSensitiveProfile` (bank, PAN, Aadhaar/SSN encrypted/restricted), `EmergencyContact`, `EmployeeDocument`, `EmploymentHistory`, `HRRequest` (employee tickets).
- **attendance**: `AttendanceRecord` (`UniqueConstraint(employee, date)`), `AttendanceCorrectionRequest`, `WFHRequest`.
- **leave_management**: `LeaveType`, `LeavePolicy`, `LeaveBalance` (`UniqueConstraint(employee, leave_type, year)`), `LeaveRequest` (with overlap validation and holiday/weekly-off exclusion), `LeaveAuditLog`.
- **payroll**: `SalaryStructure`, `SalaryComponent`, `StatutoryRuleConfig` (effective-date based EPF, ESI, PT, TDS slabs, Gratuity rates — zero hardcoded statutory constants), `EmployeeSalary`, `SalaryArrearOrReimbursement`, `PayrollRun` (`UniqueConstraint(month, year)`), `PayrollItem` (`UniqueConstraint(payroll_run, employee)`), `Payslip`.
- **recruitment & onboarding**: `JobOpening`, `Candidate`, `Interview`, `OfferLetter`, `OnboardingChecklist`, `OnboardingTask`.
- **performance**: `PerformanceCycle`, `Goal`, `PerformanceReview`, `PerformanceImprovementPlan`.
- **assets**: `Asset` (`asset_tag` unique, `serial_number` unique), `AssetAssignment`, `AssetMaintenanceLog`.
- **projects & timesheets**: `Project`, `ProjectAssignment`, `Timesheet` (`UniqueConstraint(employee, project, date)`).
- **offboarding**: `Resignation`, `ExitChecklistItem`, `ExitInterview`, `FullAndFinalSettlement`.
- **notifications & audit**: `Notification`, `AuditLog`.
