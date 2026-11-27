# Enterprise HRMS — Human Resource Management System

A modular, production-ready Human Resource Management System (HRMS) built for IT organizations (~50–500 employees). It provides end-to-end workflows for employee lifecycle, organization structure, attendance & WFH, leave management, configurable India-ready payroll (EPF, ESI, PT, TDS, Gratuity), recruitment & onboarding, performance reviews, IT asset management, projects & timesheets, offboarding, reports, and role-based dashboards.

---

## Architecture & Documentation Index

- **Role & Permission Matrix**: [docs/ROLES_AND_PERMISSIONS.md](docs/ROLES_AND_PERMISSIONS.md)
- **Database Schema & ER Diagram**: [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- **REST API Contracts**: [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md)
- **Business Workflows**: [docs/BUSINESS_WORKFLOWS.md](docs/BUSINESS_WORKFLOWS.md)
- **Docker Architecture**: [docs/DOCKER_ARCHITECTURE.md](docs/DOCKER_ARCHITECTURE.md)

### Technology Stack

- **Frontend**: React 19 (JavaScript + JSX), Vite, React Router, Tailwind CSS v4, shadcn/ui-style components, Lucide React, TanStack Query, Axios (with JWT refresh interceptor), React Hook Form + Zod, Recharts, Vitest.
- **Backend**: Python 3.12+, Django 5.2 LTS, Django REST Framework, Simple JWT (with refresh rotation & blacklist), django-filter, drf-spectacular (OpenAPI / Swagger), Celery + Redis, ReportLab (PDF payslips), OpenPyXL (Excel exports).
- **Infrastructure**: Docker & Docker Compose, PostgreSQL 16, Redis 7, Nginx reverse proxy, Gunicorn + Uvicorn workers, GitHub Actions CI/CD.

---

## Project Structure

```text
my-hrms/
├── backend/
│   ├── config/                 # Settings (base/dev/prod/testing), Celery, URLs
│   ├── apps/
│   │   ├── accounts/           # Custom email User, RBAC Roles/Permissions, JWT Auth, seed_demo
│   │   ├── audit/              # Immutable AuditLog service & API
│   │   ├── organization/       # CompanySettings, Departments, Designations, Locations, Shifts, Holidays
│   │   ├── employees/          # Directory, SensitiveProfile, Documents, History, HR Tickets
│   │   ├── attendance/         # Check-in/out, Shift metrics, Corrections, WFH, CSV export
│   │   ├── leave_management/   # Types, Policies, Balances, Accrual, Holiday exclusion, HR Override
│   │   ├── payroll/            # Structures, StatutoryRuleConfig (EPF/ESI/PT/TDS/Gratuity), Runs, PDF Payslips
│   │   ├── recruitment/        # Jobs, Candidates, Interviews, Offers, Convert-to-Employee
│   │   ├── onboarding/         # OnboardingChecklists & interactive tasks
│   │   ├── performance/        # Cycles, Goals/KPIs, Self & Manager Reviews, PIPs
│   │   ├── assets/             # Inventory, Assignments, Returns, Maintenance
│   │   ├── projects/           # Projects & employee allocations
│   │   ├── timesheets/         # Daily logs, billable/non-billable, approvals
│   │   ├── offboarding/        # Resignations, Exit Checklists, F&F Settlements, Letters
│   │   ├── notifications/      # In-app notifications
│   │   └── reports/            # Role-aware Dashboards, Analytics, CSV/XLSX Exports
│   ├── tests/                  # Pytest integration & business logic test suite
│   ├── requirements/           # base.txt, dev.txt, prod.txt
│   ├── Dockerfile
│   └── entrypoint.sh
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/         # AppLayout, Sidebar, Topbar, ProtectedRoute
│   │   │   └── ui/             # Reusable Button, Card, Modal, DataTable, TabBar, SearchFilterBar, etc.
│   │   ├── config/             # Navigation & role menu config
│   │   ├── context/            # AuthContext, ThemeContext, ToastContext
│   │   ├── features/           # Domain-organized pages & modals (auth, dashboard, people, attendance, leave, payroll, talent, performance, operations, lifecycle, reports, settings)
│   │   └── lib/                # Axios API client, file download helper, formatting utils
│   ├── Dockerfile
│   └── vite.config.js
├── nginx/nginx.conf            # Production reverse proxy & SPA delivery
├── scripts/                    # backup_db.sh & restore_db.sh
├── docs/                       # Architecture, ER Diagram, API & Workflow docs
├── docker-compose.yml          # Development stack
├── docker-compose.prod.yml     # Production overrides
└── .env.example
```

---

## Quick Start (Docker Compose — Development)

1. **Create environment file**:
   ```bash
   cp .env.example .env
   ```
2. **Start all services** (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`):
   ```bash
   docker compose up --build
   ```
3. **Run migrations and seed realistic demo data**:
   ```bash
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py seed_demo
   ```
4. **Access the application**:
   - **Frontend**: http://localhost:5173
   - **Backend API**: http://localhost:8000/api/v1/
   - **Swagger / OpenAPI Docs**: http://localhost:8000/api/schema/swagger-ui/

### Demo Accounts (`seed_demo` password: `Demo@1234`)
- **Super Admin**: `admin@acmetech.io`
- **HR Admin**: `hr@acmetech.io`
- **Payroll Admin**: `payroll@acmetech.io`
- **Manager**: `manager@acmetech.io`
- **Employee**: `employee@acmetech.io`

---

## Essential Docker Commands

```bash
# Start development environment
docker compose up --build

# Run database migrations
docker compose exec backend python manage.py migrate

# Create a Django superuser
docker compose exec backend python manage.py createsuperuser

# Run backend tests
docker compose exec backend pytest

# Run frontend tests
docker compose exec frontend npm run test

# View application logs
docker compose logs -f

# Stop containers (preserves database volume)
docker compose down
```

> **WARNING**: `docker compose down -v` **permanently deletes** the PostgreSQL and Redis volumes and all stored database data. Never run `down -v` casually in staging or production.

---

## Local Non-Docker Setup

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements/dev.txt
python manage.py migrate --settings=config.settings.development
python manage.py seed_demo --settings=config.settings.development
python manage.py runserver 0.0.0.0:8000 --settings=config.settings.development
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Testing

- **Backend (Pytest + Django)**:
  ```bash
  cd backend && .venv/bin/pytest
  ```
- **Frontend (Vitest + Testing Library)**:
  ```bash
  cd frontend && npm run test
  ```

---

## Production Deployment

1. Prepare `.env` with strong production secrets (`DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`). Never commit `.env`.
2. Start the production stack (uses Gunicorn + Uvicorn workers, compiled React bundle, Nginx reverse proxy, and isolates PostgreSQL & Redis on the internal Docker network with no public ports):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
3. Create an initial Super Admin if not seeded:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml exec backend python manage.py createsuperuser
   ```

---

## Database Backup & Restore

- **Backup** (writes timestamped gzipped SQL dump into `./backups/`):
  ```bash
  chmod +x scripts/backup_db.sh scripts/restore_db.sh
  ./scripts/backup_db.sh
  ```
- **Restore**:
  ```bash
  ./scripts/restore_db.sh ./backups/hrms_hrms_db_YYYYMMDD_HHMMSS.sql.gz
  ```

---

## Troubleshooting

1. **Database connection refused on startup**: Wait for the `db` health check to turn `healthy`. `backend` waits on `condition: service_healthy` automatically.
2. **401 Unauthorized after idle period**: The Axios interceptor automatically refreshes expired access tokens using the stored refresh token; if the refresh token also expired or was blacklisted on logout, sign in again.
3. **Payroll statutory deduction shows ₹0**: Verify an active `StatutoryRuleConfig` row exists for the payroll run's period end date (`effective_from <= period_end`). Statutory rates are intentionally database-driven and never hardcoded.
4. **Exit completion blocked**: Ensure all `AssetAssignment` records for the exiting employee have been returned (`status = RETURNED`).
