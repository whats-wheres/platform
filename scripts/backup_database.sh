#!/bin/bash

# Database Backup Script for GIS Data Platform
# Usage: ./backup_database.sh [backup_name]

set -e

# Configuration
CONTAINER_NAME="gis_data_platform-db_platform-1"
DB_USER="postgres"
DB_NAME="gis_platform"
BACKUP_DIR="./backups"
DATE=$(date +%Y%m%d_%H%M%S)

# Custom backup name or use timestamp
BACKUP_NAME=${1:-"backup_${DATE}"}
BACKUP_FILE="${BACKUP_DIR}/${BACKUP_NAME}.sql"

echo "=== GIS Data Platform Database Backup ==="
echo "Date: $(date)"
echo "Container: ${CONTAINER_NAME}"
echo "Database: ${DB_NAME}"
echo "Backup file: ${BACKUP_FILE}"
echo

# Create backup directory if it doesn't exist
mkdir -p "${BACKUP_DIR}"

# Check if container is running
if ! docker ps | grep -q "${CONTAINER_NAME}"; then
    echo "ERROR: Container ${CONTAINER_NAME} is not running!"
    exit 1
fi

# Check database connectivity
echo "Checking database connection..."
if ! docker exec "${CONTAINER_NAME}" pg_isready -U "${DB_USER}" -d "${DB_NAME}" >/dev/null; then
    echo "ERROR: Cannot connect to database!"
    exit 1
fi

# Show data statistics before backup
echo "Database statistics:"
docker exec "${CONTAINER_NAME}" psql -U "${DB_USER}" -d "${DB_NAME}" -c "
SELECT 
    schemaname,
    relname as table_name,
    n_live_tup as record_count
FROM pg_stat_user_tables 
WHERE n_live_tup > 0 
ORDER BY n_live_tup DESC;
"

# Perform backup
echo
echo "Creating backup..."
if docker exec "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" "${DB_NAME}" > "${BACKUP_FILE}"; then
    BACKUP_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
    echo "✅ Backup completed successfully!"
    echo "   File: ${BACKUP_FILE}"
    echo "   Size: ${BACKUP_SIZE}"
    echo
    echo "To restore this backup:"
    echo "   docker exec -i ${CONTAINER_NAME} psql -U ${DB_USER} ${DB_NAME} < ${BACKUP_FILE}"
else
    echo "❌ Backup failed!"
    rm -f "${BACKUP_FILE}" 2>/dev/null
    exit 1
fi

# Keep only last 10 backups
echo "Cleaning up old backups (keeping last 10)..."
cd "${BACKUP_DIR}" 2>/dev/null || exit 0
ls -t backup_*.sql 2>/dev/null | tail -n +11 | xargs rm -f 2>/dev/null || true

echo
echo "=== Backup Complete ==="