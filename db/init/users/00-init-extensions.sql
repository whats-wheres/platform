-- Extensions for Users Database
-- Extensions guarded with availability checks

-- Enable UUID generation for user IDs (required)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable cryptographic functions for password hashing and encryption (required)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Enable fuzzy string matching for user searches (optional)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_trgm') THEN
    CREATE EXTENSION IF NOT EXISTS pg_trgm;
  ELSE
    RAISE NOTICE 'pg_trgm not available; skipping';
  END IF;
END $$;

-- Enable additional indexing capabilities (optional)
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
SELECT 'UUID extension installed: ' || (SELECT extname FROM pg_extension WHERE extname = 'uuid-ossp') AS uuid_info;
SELECT 'pgcrypto extension installed: ' || (SELECT extname FROM pg_extension WHERE extname = 'pgcrypto') AS crypto_info;