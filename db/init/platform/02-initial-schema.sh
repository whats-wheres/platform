#!/bin/bash
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v "app_user=$APP_USER" -v "dbname=$POSTGRES_DB" <<'SQL'
COMMENT ON DATABASE :"dbname" IS 'GIS Platform database for multi-DB architecture';
-- Ensure app user has ability to create in public schema
GRANT USAGE, CREATE ON SCHEMA public TO :"app_user";
-- Default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO :"app_user";
SQL