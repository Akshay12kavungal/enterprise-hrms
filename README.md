# Enterprise HRMS — Human Resource Management System

A modular, production-ready Human Resource Management System (HRMS) built for IT organizations (~50–500 employees). It provides end-to-end workflows for employee lifecycle, organization structure, attendance & WFH, leave management, configurable India-ready payroll (EPF, ESI, PT, TDS, Gratuity), recruitment & onboarding, performance reviews, IT asset management, projects & timesheets, offboarding, reports, role-based dashboards, and an RBAC-secured **AI HR Assistant** powered by RAG and authorized HRMS tool calling.

---

## Architecture & Documentation Index

- **Role & Permission Matrix**: [docs/ROLES_AND_PERMISSIONS.md](docs/ROLES_AND_PERMISSIONS.md)
- **Database Schema & ER Diagram**: [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- **REST API Contracts**: [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md)
- **Business Workflows**: [docs/BUSINESS_WORKFLOWS.md](docs/BUSINESS_WORKFLOWS.md)
- **Docker Architecture**: [docs/DOCKER_ARCHITECTURE.md](docs/DOCKER_ARCHITECTURE.md)

### Technology Stack

- **Frontend**: React 19 (JavaScript + JSX), Vite, React Router, Tailwind CSS v4, shadcn/ui-style components, Lucide React, TanStack Query, Axios (with JWT refresh interceptor), React Hook Form + Zod, Recharts, Vitest.
- **Backend**: Python 3.12+, Django 5.2 LTS, Django REST Framework, Simple JWT (with refresh rotation & blacklist), django-filter, drf-spectacular (OpenAPI / Swagger), Celery + Redis, ReportLab (PDF payslips), OpenPyXL (Excel exports), OpenAI-compatible AI SDK, `pgvector`, `pypdf`, `python-docx`.
- **Infrastructure**: Docker & Docker Compose, PostgreSQL 16 (`pgvector/pgvector:pg16`), Redis 7, Nginx reverse proxy, Gunicorn + Uvicorn workers, GitHub Actions CI/CD.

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
│   │   ├── reports/            # Role-aware Dashboards, Analytics, CSV/XLSX Exports
│   │   └── ai/                 # AI HR Assistant, RAG (pgvector), Authorized HRMS Tool Registry, SSE Chat
│   ├── tests/                  # Pytest integration, business logic & AI security test suite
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
│   │   ├── features/           # Domain-organized pages & modals (auth, dashboard, people, attendance, leave, payroll, talent, performance, operations, lifecycle, reports, settings, ai)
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

## AI HR Assistant & RAG Knowledge Base

The platform includes a built-in AI assistant available as a **floating chat widget** on every page, a full-screen view (`/ai/assistant`), and an HR document management page (`/ai/documents`).

### Key Capabilities
- **RAG Policy Assistant**: Upload company-approved PDF, DOCX, or TXT policy documents. Documents are extracted, chunked, embedded asynchronously via Celery, and queried using RBAC-filtered vector retrieval (`pgvector` on PostgreSQL with portable cosine fallback).
- **Employee Self-Service & Analytics**: Securely retrieves employee profiles, leave balances/history, attendance summaries (including late check-ins and missing records), published payslips, holidays, and role-gated HR/payroll analytics with inline Recharts visualizations.
- **Controlled Two-Step Actions**: Leave requests are validated against existing policies and presented as a confirmation card; nothing is submitted until the user explicitly confirms, and leave approvals/rejections are never automated.
- **Security & Memory**: Enforces JWT auth, role/department/employee isolation in Django, prompt-injection blocking, sensitive-field redaction, rolling conversation summaries, scoped rate limiting, and audit logging.

### AI Configuration (`.env`)
```env
AI_PROVIDER=openai
AI_API_KEY=                     # Optional; leave blank to use grounded local fallback
AI_LLM_BASE_URL=                # Optional; for Azure OpenAI, Gemini OpenAI-compat, or Ollama
AI_LLM_MODEL=gpt-4o-mini
AI_EMBEDDING_MODEL=text-embedding-3-small
AI_EMBEDDING_DIM=1536
AI_MAX_HISTORY_MESSAGES=12
AI_RAG_TOP_K=5
AI_RAG_MIN_SCORE=0.25
AI_MOCK_FALLBACK=True
```

### AI API Endpoints (`/api/v1/ai/`)
- `POST /api/v1/ai/chat/` — Send a chat message (JSON or SSE `text/event-stream`).
- `POST /api/v1/ai/actions/confirm/` — Confirm or cancel a pending draft action (e.g., leave request).
- `GET / POST /api/v1/ai/conversations/` — List or create user-isolated conversations.
- `GET / DELETE /api/v1/ai/conversations/{id}/` — Retrieve or delete a conversation.
- `GET /api/v1/ai/documents/` — List HR policy documents visible to the current user.
- `POST /api/v1/ai/documents/upload/` — Upload a PDF/DOCX/TXT document (HR/Super Admin only).
- `DELETE /api/v1/ai/documents/{id}/` — Delete a knowledge document (HR/Super Admin only).
- `POST /api/v1/ai/feedback/` — Submit thumbs up/down feedback on assistant responses.

---

## Essential Docker Commands

```bash
# Start development environment (detached)
docker compose up --build -d

# Generate & apply database migrations (including AI app on first run)
docker compose exec backend python manage.py makemigrations ai
docker compose exec backend python manage.py migrate

# Create a Django superuser
docker compose exec backend python manage.py createsuperuser

# Run backend tests (including AI security tests)
docker compose exec backend pytest
docker compose exec backend pytest tests/test_ai_assistant.py

# Build & test frontend inside Docker
docker compose exec frontend npm run build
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
