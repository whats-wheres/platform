#!/bin/bash
set -e

# Optional PostGIS extensions that may not be available in all base images
# Enable via ENABLE_POSTGIS_TIGER_GEOCODER=true environment variable

if [ "${ENABLE_POSTGIS_TIGER_GEOCODER:-false}" = "true" ]; then
    echo "Installing optional PostGIS Tiger geocoder extensions..."
    
    # Check if extensions are available before attempting to create them
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<SQL
DO \$\$
DECLARE
    ext_available BOOLEAN;
    extensions_to_check TEXT[] := ARRAY['fuzzystrmatch', 'address_standardizer', 'address_standardizer_data_us', 'postgis_tiger_geocoder'];
    ext_name TEXT;
BEGIN
    FOREACH ext_name IN ARRAY extensions_to_check LOOP
        SELECT EXISTS(
            SELECT 1 FROM pg_available_extensions 
            WHERE name = ext_name
        ) INTO ext_available;
        
        IF ext_available THEN
            EXECUTE format('CREATE EXTENSION IF NOT EXISTS %I', ext_name);
            RAISE NOTICE 'Extension % created successfully', ext_name;
        ELSE
            RAISE WARNING 'Extension % is not available in this PostgreSQL installation', ext_name;
        END IF;
    END LOOP;
    
    -- Check if all required extensions were created
    IF EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'postgis_tiger_geocoder') THEN
        RAISE NOTICE 'PostGIS Tiger geocoder extensions installed successfully';
    ELSE
        RAISE WARNING 'PostGIS Tiger geocoder not available - some extensions may be missing from base image';
    END IF;
END\$\$;
SQL

    echo "PostGIS Tiger geocoder extension installation completed (check logs for availability)"
else
    echo "PostGIS Tiger geocoder extensions skipped (set ENABLE_POSTGIS_TIGER_GEOCODER=true to enable)"
fi