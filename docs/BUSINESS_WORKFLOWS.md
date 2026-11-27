# Business Workflows

## 1. Employee Lifecycle & Onboarding Workflow
1. HR creates a `JobOpening` and tracks `Candidate` applications through stages (`APPLIED` -> `SCREENING` -> `INTERVIEW` -> `OFFERED` -> `HIRED`).
2. When hired, HR triggers **Convert to Employee**:
   - Generates next sequential `employee_id` (e.g. `EMP-0001`, configured via `CompanySettings`).
   - Creates `User` account (with `EMPLOYEE` role), `Employee` record, initial `EmploymentHistory`, default `LeaveBalance` entries per active `LeavePolicy`, and an `OnboardingChecklist` with default tasks (IT setup, KYC verification, policy acknowledgement).
3. HR & Manager verify onboarding documents and complete checklist items.

## 2. Attendance & Correction Workflow
1. Employee checks in (`OFFICE`, `REMOTE`, or `WFH`) against their assigned `Shift`.
2. System evaluates check-in time vs. shift `start_time + grace_period_minutes` to flag `is_late` and calculates `working_hours` and `early_departure` on check-out.
3. For missed punches, the employee submits an `AttendanceCorrectionRequest`.
4. Reporting manager or HR approves/rejects; approval atomically updates/creates the `AttendanceRecord` and logs an audit entry.

## 3. Leave Management & Holiday Calculation Workflow
1. When applying for leave, the service validates:
   - `end_date >= start_date` (half-day leaves require single day).
   - No overlapping `PENDING` or `APPROVED` leave requests for the employee.
   - Excludes company `Holiday` dates and configured weekly-off days when computing `total_days` (half-day = `0.5`).
   - Verifies available balance (`allocated + carried_forward - used - pending >= requested_days`, unless `allow_negative_balance` or unpaid leave).
2. Pending balance is reserved immediately on submission.
3. Manager approves (moves from `pending` to `used`) or rejects/cancels (releases `pending`).
4. HR can override leave decisions with mandatory reason, creating a `LeaveAuditLog` and `AuditLog` entry.

## 4. Configurable India-Ready Payroll Calculation Workflow
1. Statutory rates are stored in `StatutoryRuleConfig` rows with `effective_from` / `effective_to` dates and JSON rule payloads (EPF employee/employer % & wage ceiling, ESI employee/employer % & gross ceiling, Professional Tax state/monthly slabs, TDS annual income tax slabs & standard deduction, Gratuity eligibility years & factor). **No statutory numbers are hardcoded in Python code.**
2. When Payroll Admin runs `POST /api/v1/payroll/runs/{id}/process/`:
   - Pulls active `EmployeeSalary` as of the payroll period end date.
   - Computes Loss of Pay (LOP) days from approved `UNPAID` leaves + unapproved absences (`absent_days`).
   - Prorates earnings based on `payable_days / total_calendar_days_in_month`.
   - Applies approved arrears & reimbursements.
   - Evaluates active `StatutoryRuleConfig` for EPF, ESI, PT, TDS (monthly annualized projection), and Gratuity accrual.
   - Generates `PayrollItem` and draft `Payslip` records inside a database transaction.
3. Payroll Admin approves -> locks the `PayrollRun`. Locked runs cannot be modified unless explicitly reopened by `SUPER_ADMIN`/`PAYROLL_ADMIN` with a mandatory audit reason.

## 5. Exit & Offboarding Workflow
1. Employee submits `Resignation` with proposed last working day (calculated against notice period days).
2. Manager approves -> HR approves -> creates `ExitChecklistItem` rows (IT asset return, KT handover, finance clearance).
3. Assets assigned to the employee must be returned (`AssetAssignment.status = RETURNED`) before final clearance.
4. Payroll Admin records `FullAndFinalSettlement`; HR generates Experience/Relieving letter data and deactivates the user account on exit completion.
