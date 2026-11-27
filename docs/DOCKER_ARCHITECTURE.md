# Docker Architecture

## Service Topology

```mermaid
flowchart LR
    Client["Browser / API Client"] --> Nginx["nginx (Port 80/443)"]
    Nginx -->|"/api/*, /admin/*, /media/*"| Backend["backend (Gunicorn + Uvicorn)"]
    Nginx -->|"/* (SPA Static Assets)"| FrontendBuild["frontend (Vite Build)"]

    Backend --> Postgres[("db: PostgreSQL 16")]
    Backend --> Redis[("redis: Redis 7")]
    CeleryWorker["celery_worker"] --> Redis
    CeleryWorker --> Postgres
    CeleryBeat["celery_beat"] --> Redis
    CeleryBeat --> Postgres
```

## Development vs Production

- **Development (`docker-compose.yml`)**:
  - `frontend`: Runs Vite dev server on port `5173` with hot module reload and proxies `/api` to `backend:8000`.
  - `backend`: Runs Django dev server (`runserver 0.0.0.0:8000`) with live code mount.
  - `db`: PostgreSQL 16 with persistent volume `postgres_data`.
  - `redis`: Redis 7 with persistent volume `redis_data`.
  - `celery_worker` & `celery_beat`: Background tasks and scheduled accrual/reminders.
- **Production (`docker-compose.yml` + `docker-compose.prod.yml`)**:
  - `frontend`: Multi-stage build outputs static assets; not exposed publicly.
  - `nginx`: Serves static React bundle and reverse-proxies `/api/`, `/api/schema/`, and `/media/` to `backend`.
  - `backend`: Runs `gunicorn config.asgi:application -k uvicorn.workers.UvicornWorker` with non-root user.
  - `db` and `redis`: Bound exclusively to the internal Docker network (`hrms_internal`), never exposed to host ports.
