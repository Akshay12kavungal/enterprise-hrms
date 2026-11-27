#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
POSTGRES_DB="${POSTGRES_DB:-hrms_db}"
POSTGRES_USER="${POSTGRES_USER:-hrms_user}"

mkdir -p "$BACKUP_DIR"
OUT_FILE="${BACKUP_DIR}/hrms_${POSTGRES_DB}_${TIMESTAMP}.sql.gz"

echo "Creating PostgreSQL backup -> ${OUT_FILE}"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "$OUT_FILE"
echo "Backup completed: ${OUT_FILE}"
