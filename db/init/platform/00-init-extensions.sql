-- PostGIS and pgvector extensions for GIS Platform Database
-- Extensions guarded with availability checks

-- Create PostGIS extension (required)
CREATE EXTENSION IF NOT EXISTS postgis;

-- Create PostGIS topology extension (optional)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'postgis_topology') THEN
    CREATE EXTENSION IF NOT EXISTS postgis_topology;
  ELSE
    RAISE NOTICE 'postgis_topology not available; skipping';
  END IF;
END $$;

-- Note: PostGIS Tiger geocoder and address standardizer extensions
-- have been moved to 10-extensions-optional.sql due to availability
-- variations across different PostGIS base images

-- Vector extension (optional)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
    CREATE EXTENSION IF NOT EXISTS vector;
  ELSE
    RAISE NOTICE 'pgvector not available; skipping';
  END IF;
END $$;

-- Create additional useful extensions (most should be available)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Optional extensions with guards
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_trgm') THEN
    CREATE EXTENSION IF NOT EXISTS pg_trgm;
  ELSE
    RAISE NOTICE 'pg_trgm not available; skipping';
  END IF;
END $$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'btree_gin') THEN
    CREATE EXTENSION IF NOT EXISTS btree_gin;
  ELSE
    RAISE NOTICE 'btree_gin not available; skipping';
  END IF;
END $$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'btree_gist') THEN
    CREATE EXTENSION IF NOT EXISTS btree_gist;
  ELSE
    RAISE NOTICE 'btree_gist not available; skipping';
  END IF;
END $$;

-- Log extensions creation
SELECT 'PostGIS version: ' || postgis_version() AS postgis_info;