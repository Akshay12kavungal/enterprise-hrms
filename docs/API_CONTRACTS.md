# API Contracts (`/api/v1/`)

All APIs are versioned under `/api/v1/`, accept and return JSON (plus multipart form-data for uploads and `application/pdf` / `text/csv` / `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` for downloads), and are documented interactively via OpenAPI/Swagger at `/api/schema/swagger-ui/`.

## Standard Response & Pagination Format

- **Pagination**: `?page=1&page_size=20` returns `{ "count": N, "next": "...", "previous": "...", "results": [...] }`.
- **Errors**: Consistent DRF validation/error payload `{ "detail": "...", "errors": { ... } }` or standard field errors with appropriate HTTP status (`400`, `401`, `403`, `404`, `409`, `429`).

## Endpoint Groups

### 1. Authentication & Accounts (`/api/v1/auth/`, `/api/v1/users/`)
- `POST /api/v1/auth/login/` — Email + password -> JWT access & refresh + user summary & permissions (rate-limited).
- `POST /api/v1/auth/logout/` — Blacklists refresh token.
- `POST /api/v1/auth/refresh/` — Rotates/refreshes access token.
- `POST /api/v1/auth/password-reset/` — Request reset token (rate-limited).
- `POST /api/v1/auth/password-reset/confirm/` — Confirm reset token & set new password.
- `POST /api/v1/auth/change-password/` — Authenticated password change.
- `GET/PATCH /api/v1/auth/me/` — Current user profile, roles, permissions, linked employee ID.
- `GET/POST/PATCH /api/v1/users/` — User account management (`SUPER_ADMIN`).
- `POST /api/v1/users/{id}/activate/` & `deactivate/` — Account status toggle.
- `GET/POST/PATCH /api/v1/roles/` — Role and permission management.

### 2. Organization (`/api/v1/organization/`)
- `GET/PATCH /api/v1/organization/settings/` — Company profile, working days, weekly offs, ID prefix.
- `CRUD /api/v1/organization/departments/`
- `CRUD /api/v1/organization/designations/`
- `CRUD /api/v1/organization/locations/`
- `CRUD /api/v1/organization/shifts/`
- `CRUD /api/v1/organization/holidays/`
- `CRUD /api/v1/organization/announcements/`
- `GET /api/v1/organization/org-chart/` — Hierarchical reporting tree.

### 3. Employees & Self-Service (`/api/v1/employees/`)
- `GET/POST /api/v1/employees/` — Searchable, filterable, paginated directory.
- `GET/PATCH /api/v1/employees/{id}/` — Employee profile.
- `GET/PATCH /api/v1/employees/{id}/sensitive/` — Restricted bank, PAN, Aadhaar, tax info.
- `CRUD /api/v1/employees/{id}/emergency-contacts/`
- `CRUD /api/v1/employees/{id}/documents/` — Upload/download employment docs & contracts.
- `GET/POST /api/v1/employees/{id}/history/` — Transfers, promotions, status changes.
- `CRUD /api/v1/hr-requests/` — Employee support tickets / HR requests.

### 4. Attendance (`/api/v1/attendance/`)
- `GET/POST /api/v1/attendance/records/` — Daily records + manual HR entry.
- `POST /api/v1/attendance/check-in/` — Employee check-in (Office/Remote/WFH).
- `POST /api/v1/attendance/check-out/` — Employee check-out & working-hour calculation.
- `GET /api/v1/attendance/calendar/` — Monthly calendar summary.
- `CRUD /api/v1/attendance/corrections/` — Missed-punch correction requests.
- `POST /api/v1/attendance/corrections/{id}/approve/` & `reject/`
- `CRUD /api/v1/attendance/wfh-requests/` & `approve/` / `reject/`
- `GET /api/v1/attendance/export/` — CSV export.

### 5. Leave Management (`/api/v1/leave/`)
- `CRUD /api/v1/leave/types/`
- `CRUD /api/v1/leave/policies/`
- `GET /api/v1/leave/balances/` & `POST /api/v1/leave/balances/accrue/`
- `GET/POST /api/v1/leave/requests/`
- `POST /api/v1/leave/requests/{id}/approve/`
- `POST /api/v1/leave/requests/{id}/reject/`
- `POST /api/v1/leave/requests/{id}/cancel/`
- `POST /api/v1/leave/requests/{id}/hr-override/`

### 6. Payroll (`/api/v1/payroll/`)
- `CRUD /api/v1/payroll/structures/` — Salary structures & components.
- `CRUD /api/v1/payroll/statutory-rules/` — Effective-date EPF, ESI, PT, TDS, Gratuity configurations.
- `CRUD /api/v1/payroll/employee-salaries/` — Salary assignments & revisions.
- `CRUD /api/v1/payroll/adjustments/` — Arrears & reimbursements.
- `GET/POST /api/v1/payroll/runs/` — Monthly payroll runs.
- `POST /api/v1/payroll/runs/{id}/process/` — Execute calculation engine inside DB transaction.
- `POST /api/v1/payroll/runs/{id}/approve/` — Approve payroll.
- `POST /api/v1/payroll/runs/{id}/lock/` — Lock payroll & publish payslips.
- `POST /api/v1/payroll/runs/{id}/reopen/` — Controlled reopen with audit reason.
- `GET /api/v1/payroll/payslips/` & `GET /api/v1/payroll/payslips/{id}/pdf/`

### 7. Recruitment & Onboarding (`/api/v1/recruitment/`, `/api/v1/onboarding/`)
- `CRUD /api/v1/recruitment/jobs/`
- `CRUD /api/v1/recruitment/candidates/` (supports resume upload)
- `POST /api/v1/recruitment/candidates/{id}/convert/` — Convert hired candidate to Employee + OnboardingChecklist.
- `CRUD /api/v1/recruitment/interviews/`
- `CRUD /api/v1/recruitment/offers/`
- `CRUD /api/v1/onboarding/checklists/` & `POST /api/v1/onboarding/tasks/{id}/toggle/`

### 8. Performance, Assets, Projects, Timesheets, Offboarding
- `/api/v1/performance/cycles/`, `/goals/`, `/reviews/`, `/pips/`
- `/api/v1/assets/items/`, `/assignments/`, `/maintenance/`
- `/api/v1/projects/projects/`, `/assignments/`
- `/api/v1/timesheets/entries/` + `submit/`, `approve/`, `reject/`
- `/api/v1/offboarding/resignations/` + `approve/`, `reject/`, `/checklists/`, `/exit-interviews/`, `/settlements/`, `/letters/`

### 9. Dashboards, Reports, Notifications & Audit
- `GET /api/v1/reports/dashboard/` — Role-aware dashboard aggregations.
- `GET /api/v1/reports/analytics/` — Workforce, attendance, leave, payroll, recruitment, performance, assets, timesheet analytics.
- `GET /api/v1/reports/export/{report_type}/` — CSV / XLSX exports.
- `GET/POST /api/v1/notifications/` & `mark-read/`
- `GET /api/v1/audit-logs/`
