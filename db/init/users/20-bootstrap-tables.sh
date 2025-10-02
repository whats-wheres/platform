#!/bin/bash
set -e

# Bootstrap table creation (optional, can be disabled to avoid conflicts with Django migrations)
if [ "${ENABLE_BOOTSTRAP_TABLES:-true}" = "true" ]; then
    echo "Creating bootstrap tables for Users database..."
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /docker-entrypoint-initdb.d/20-bootstrap-tables-content.sql
    echo "Users bootstrap tables created successfully"
else
    echo "Bootstrap table creation disabled for Users database (ENABLE_BOOTSTRAP_TABLES=false)"
fi