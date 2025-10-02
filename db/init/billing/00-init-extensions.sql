-- Extensions for Billing Database
-- Extensions guarded with availability checks

-- Enable UUID generation for billing record IDs (required)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable cryptographic functions for secure data handling (required)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Enable JSON operations for metadata storage (optional)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'btree_gin') THEN
    CREATE EXTENSION IF NOT EXISTS btree_gin;
  ELSE
    RAISE NOTICE 'btree_gin not available; skipping';
  END IF;
END $$;

-- Enable advanced indexing for billing queries (optional)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'btree_gist') THEN
    CREATE EXTENSION IF NOT EXISTS btree_gist;
  ELSE
    RAISE NOTICE 'btree_gist not available; skipping';
  END IF;
END $$;

-- Log extensions creation for billing operations
SELECT 'UUID extension installed for billing: ' || (SELECT extname FROM pg_extension WHERE extname = 'uuid-ossp') AS uuid_info;
SELECT 'pgcrypto extension installed for billing: ' || (SELECT extname FROM pg_extension WHERE extname = 'pgcrypto') AS crypto_info;