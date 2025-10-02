-- Core migration functions for orchestrated migration
-- These functions match the expected signatures in run_complete_migration.py

-- Function to migrate core dataset records
CREATE OR REPLACE FUNCTION migrate_core_datasets(
    batch_size INTEGER DEFAULT 1000,
    offset_value INTEGER DEFAULT 0
)
RETURNS TABLE(
    datasets_migrated INTEGER,
    errors_encountered INTEGER
) AS $$
DECLARE
    dataset_record RECORD;
    datasets_count INTEGER := 0;
    errors_count INTEGER := 0;
BEGIN
    -- Process datasets in batch
    FOR dataset_record IN 
        SELECT 
            id::TEXT as old_id,
            title,
            abstract,
            publisher_name,
            publisher_email,
            bbox,
            created,
            modified,
            COALESCE(access_rights, 'unknown') as access_rights,
            COALESCE(resource_locator, '') as resource_locator
        FROM datasets_dataset
        ORDER BY id
        LIMIT batch_size OFFSET offset_value
    LOOP
        BEGIN
            datasets_count := datasets_count + 1;
            
            -- Insert into normalized dataset table
            INSERT INTO dataset (
                id,
                title,
                abstract,
                data_source,
                data_type,
                licensing,
                created_at,
                updated_at
            ) VALUES (
                gen_random_uuid(),
                COALESCE(dataset_record.title, 'Untitled Dataset'),
                dataset_record.abstract,
                COALESCE(dataset_record.publisher_name, 'Unknown'),
                'geospatial', -- Default data type
                dataset_record.access_rights,
                COALESCE(dataset_record.created, NOW()),
                COALESCE(dataset_record.modified, NOW())
            );
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details
                INSERT INTO processing_log (operation, dataset_id, message, created_at)
                VALUES ('core_dataset_migration_error', dataset_record.old_id, SQLERRM, NOW());
        END;
    END LOOP;
    
    -- Return statistics
    RETURN QUERY SELECT datasets_count, errors_count;
END
$$ LANGUAGE plpgsql;

-- Function to migrate dataset coverage data
CREATE OR REPLACE FUNCTION migrate_dataset_coverage(
    batch_size INTEGER DEFAULT 1000,
    offset_value INTEGER DEFAULT 0
)
RETURNS TABLE(
    coverage_migrated INTEGER,
    errors_encountered INTEGER
) AS $$
DECLARE
    coverage_record RECORD;
    coverage_count INTEGER := 0;
    errors_count INTEGER := 0;
    dataset_uuid UUID;
    coverage_geom geometry;
BEGIN
    -- Process dataset coverage in batch
    FOR coverage_record IN 
        SELECT 
            dd.id::TEXT as old_dataset_id,
            dd.title,
            dd.bbox,
            dd.north_bound_latitude,
            dd.south_bound_latitude,
            dd.east_bound_longitude,
            dd.west_bound_longitude
        FROM datasets_dataset dd
        WHERE dd.bbox IS NOT NULL 
           OR (dd.north_bound_latitude IS NOT NULL 
               AND dd.south_bound_latitude IS NOT NULL
               AND dd.east_bound_longitude IS NOT NULL
               AND dd.west_bound_longitude IS NOT NULL)
        ORDER BY dd.id
        LIMIT batch_size OFFSET offset_value
    LOOP
        BEGIN
            coverage_count := coverage_count + 1;
            
            -- Find the corresponding UUID in the new dataset table
            SELECT d.id INTO dataset_uuid
            FROM dataset d
            WHERE d.title = coverage_record.title
            LIMIT 1;
            
            IF dataset_uuid IS NULL THEN
                CONTINUE; -- Skip if no matching dataset found
            END IF;
            
            -- Create geometry from bbox or coordinate bounds
            IF coverage_record.bbox IS NOT NULL THEN
                coverage_geom := coverage_record.bbox;
            ELSIF coverage_record.north_bound_latitude IS NOT NULL THEN
                coverage_geom := ST_MakeEnvelope(
                    coverage_record.west_bound_longitude,
                    coverage_record.south_bound_latitude,
                    coverage_record.east_bound_longitude,
                    coverage_record.north_bound_latitude,
                    4326
                );
            ELSE
                CONTINUE; -- Skip if no spatial data
            END IF;
            
            -- Insert into dataset_coverage
            INSERT INTO dataset_coverage (
                id,
                dataset_id,
                geometry,
                created_at,
                updated_at
            ) VALUES (
                gen_random_uuid(),
                dataset_uuid,
                coverage_geom,
                NOW(),
                NOW()
            );
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details
                INSERT INTO processing_log (operation, dataset_id, message, created_at)
                VALUES ('coverage_migration_error', coverage_record.old_dataset_id, SQLERRM, NOW());
        END;
    END LOOP;
    
    -- Return statistics
    RETURN QUERY SELECT coverage_count, errors_count;
END
$$ LANGUAGE plpgsql;

-- Function to migrate dataset endpoints
CREATE OR REPLACE FUNCTION migrate_dataset_endpoints(
    batch_size INTEGER DEFAULT 1000,
    offset_value INTEGER DEFAULT 0
)
RETURNS TABLE(
    endpoints_migrated INTEGER,
    errors_encountered INTEGER
) AS $$
DECLARE
    endpoint_record RECORD;
    endpoints_count INTEGER := 0;
    errors_count INTEGER := 0;
    dataset_uuid UUID;
BEGIN
    -- Process dataset endpoints in batch
    FOR endpoint_record IN 
        SELECT 
            dd.id::TEXT as old_dataset_id,
            dd.title,
            dd.resource_locator,
            dd.online_resource,
            dd.protocol
        FROM datasets_dataset dd
        WHERE dd.resource_locator IS NOT NULL 
           OR dd.online_resource IS NOT NULL
        ORDER BY dd.id
        LIMIT batch_size OFFSET offset_value
    LOOP
        BEGIN
            endpoints_count := endpoints_count + 1;
            
            -- Find the corresponding UUID in the new dataset table
            SELECT d.id INTO dataset_uuid
            FROM dataset d
            WHERE d.title = endpoint_record.title
            LIMIT 1;
            
            IF dataset_uuid IS NULL THEN
                CONTINUE; -- Skip if no matching dataset found
            END IF;
            
            -- Insert primary endpoint from resource_locator
            IF endpoint_record.resource_locator IS NOT NULL AND endpoint_record.resource_locator != '' THEN
                INSERT INTO dataset_endpoint (
                    id,
                    dataset_id,
                    method,
                    url,
                    is_primary,
                    formats_available,
                    created_at,
                    updated_at
                ) VALUES (
                    gen_random_uuid(),
                    dataset_uuid,
                    COALESCE(endpoint_record.protocol, 'HTTP'),
                    endpoint_record.resource_locator,
                    true,
                    ARRAY['unknown']::TEXT[],
                    NOW(),
                    NOW()
                );
            END IF;
            
            -- Insert secondary endpoint from online_resource if different
            IF endpoint_record.online_resource IS NOT NULL 
               AND endpoint_record.online_resource != '' 
               AND endpoint_record.online_resource != endpoint_record.resource_locator THEN
                INSERT INTO dataset_endpoint (
                    id,
                    dataset_id,
                    method,
                    url,
                    is_primary,
                    formats_available,
                    created_at,
                    updated_at
                ) VALUES (
                    gen_random_uuid(),
                    dataset_uuid,
                    COALESCE(endpoint_record.protocol, 'HTTP'),
                    endpoint_record.online_resource,
                    false,
                    ARRAY['unknown']::TEXT[],
                    NOW(),
                    NOW()
                );
            END IF;
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details
                INSERT INTO processing_log (operation, dataset_id, message, created_at)
                VALUES ('endpoint_migration_error', endpoint_record.old_dataset_id, SQLERRM, NOW());
        END;
    END LOOP;
    
    -- Return statistics
    RETURN QUERY SELECT endpoints_count, errors_count;
END
$$ LANGUAGE plpgsql;

-- Create processing_log table if it doesn't exist
CREATE TABLE IF NOT EXISTS processing_log (
    id SERIAL PRIMARY KEY,
    operation VARCHAR(100),
    dataset_id TEXT,
    message TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);