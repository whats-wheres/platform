-- SQL functions and triggers for the normalized schema
-- These functions support automated data management and validation

-- Function to automatically subdivide complex geometries before storage
-- Prevents performance issues with overly complex polygons
CREATE OR REPLACE FUNCTION subdivide_complex_geometry() RETURNS trigger AS $$
DECLARE
    vertex_count INTEGER;
    new_vertex_count INTEGER;
BEGIN
    -- Count vertices in the geometry
    vertex_count := ST_NPoints(NEW.geometry);
    
    -- If geometry has more than 10,000 points, subdivide it
    IF vertex_count > 10000 THEN
        -- Create subdivided geometry with max 5000 vertices per part and collect the results
        NEW.geometry := ST_Collect(ST_Subdivide(NEW.geometry, 5000));
        
        -- Count vertices in the new geometry
        new_vertex_count := ST_NPoints(NEW.geometry);
        
        -- Log the subdivision for monitoring
        INSERT INTO processing_log (operation, dataset_id, message, created_at)
        VALUES ('geometry_subdivision', NEW.dataset_id, 
                format('Subdivided geometry from %s to %s vertices', 
                       vertex_count, new_vertex_count), 
                NOW());
    END IF;
    
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

-- Function to derive country coverage from spatial geometry
-- Automatically populates the dataset_country table based on spatial intersections
CREATE OR REPLACE FUNCTION derive_countries_from_coverage(dataset_uuid UUID) 
RETURNS INTEGER AS $$
DECLARE
    coverage_geom geometry;
    country_record RECORD;
    intersection_area DOUBLE PRECISION;
    country_area DOUBLE PRECISION;
    coverage_percent DOUBLE PRECISION;
    countries_added INTEGER := 0;
BEGIN
    -- Get the dataset's geometry
    SELECT geometry INTO coverage_geom 
    FROM dataset_coverage 
    WHERE dataset_id = dataset_uuid;
    
    IF coverage_geom IS NULL THEN
        RETURN 0;
    END IF;
    
    -- Clear existing country associations
    DELETE FROM dataset_country WHERE dataset_id = dataset_uuid;
    
    -- Find intersecting countries
    FOR country_record IN 
        SELECT c.code, c.bbox
        FROM country c
        WHERE c.bbox IS NOT NULL 
        AND ST_Intersects(coverage_geom, c.bbox)
    LOOP
        -- Calculate intersection area
        intersection_area := ST_Area(
            ST_Transform(
                ST_Intersection(coverage_geom, country_record.bbox), 
                6933  -- Use equal-area projection for accurate calculations
            )
        ) / 1000000.0; -- Convert to km²
        
        -- Calculate country area
        country_area := ST_Area(
            ST_Transform(country_record.bbox, 6933)
        ) / 1000000.0;
        
        -- Calculate coverage percentage
        coverage_percent := (intersection_area / country_area) * 100;
        
        -- Only include countries with meaningful coverage (>= 0.1%)
        IF coverage_percent >= 0.1 THEN
            INSERT INTO dataset_country (dataset_id, country_id, coverage_percent)
            VALUES (dataset_uuid, country_record.code, coverage_percent);
            countries_added := countries_added + 1;
        END IF;
    END LOOP;
    
    RETURN countries_added;
END
$$ LANGUAGE plpgsql;

-- Function to safely increment usage counters with conflict handling
-- Ensures atomic updates for high-concurrency usage tracking
CREATE OR REPLACE FUNCTION increment_usage_counter(
    dataset_uuid UUID,
    counter_type VARCHAR(20),
    increment_by INTEGER DEFAULT 1
) RETURNS BOOLEAN AS $$
DECLARE
    today_key TEXT;
    daily_stats_json JSONB;
BEGIN
    today_key := TO_CHAR(NOW(), 'YYYY-MM-DD');
    
    -- Attempt to insert or update usage record
    INSERT INTO dataset_usage (dataset_id, view_count, download_count, api_call_count, last_accessed, daily_stats)
    VALUES (
        dataset_uuid,
        CASE WHEN counter_type = 'view' THEN increment_by ELSE 0 END,
        CASE WHEN counter_type = 'download' THEN increment_by ELSE 0 END,
        CASE WHEN counter_type = 'api_call' THEN increment_by ELSE 0 END,
        NOW(),
        jsonb_build_object(today_key, jsonb_build_object(counter_type, increment_by))
    )
    ON CONFLICT (dataset_id) DO UPDATE SET
        view_count = dataset_usage.view_count + 
            CASE WHEN counter_type = 'view' THEN increment_by ELSE 0 END,
        download_count = dataset_usage.download_count + 
            CASE WHEN counter_type = 'download' THEN increment_by ELSE 0 END,
        api_call_count = dataset_usage.api_call_count + 
            CASE WHEN counter_type = 'api_call' THEN increment_by ELSE 0 END,
        last_accessed = NOW(),
        daily_stats = COALESCE(dataset_usage.daily_stats, '{}'::jsonb) || 
            jsonb_build_object(
                today_key, 
                COALESCE(dataset_usage.daily_stats->today_key, '{}'::jsonb) || 
                jsonb_build_object(
                    counter_type, 
                    COALESCE((dataset_usage.daily_stats->today_key->>counter_type)::INTEGER, 0) + increment_by
                )
            );
    
    RETURN TRUE;
EXCEPTION 
    WHEN OTHERS THEN
        -- Log error but don't fail the main operation
        INSERT INTO processing_log (operation, dataset_id, message, created_at)
        VALUES ('usage_counter_error', dataset_uuid, SQLERRM, NOW());
        RETURN FALSE;
END
$$ LANGUAGE plpgsql;

-- Function to validate dataset country assignments against geometry
-- Ensures data quality by checking spatial relationships
CREATE OR REPLACE FUNCTION validate_dataset_countries(dataset_uuid UUID) 
RETURNS TABLE(country_id CHAR(3), expected_coverage DOUBLE PRECISION, actual_coverage DOUBLE PRECISION) AS $$
DECLARE
    coverage_geom geometry;
BEGIN
    -- Get the dataset's geometry
    SELECT geometry INTO coverage_geom 
    FROM dataset_coverage 
    WHERE dataset_id = dataset_uuid;
    
    IF coverage_geom IS NULL THEN
        RETURN;
    END IF;
    
    RETURN QUERY
    SELECT 
        dc.country_id,
        dc.coverage_percent as expected_coverage,
        CASE 
            WHEN c.bbox IS NOT NULL AND ST_Intersects(coverage_geom, c.bbox) THEN
                (ST_Area(ST_Transform(ST_Intersection(coverage_geom, c.bbox), 6933)) / 
                 ST_Area(ST_Transform(c.bbox, 6933))) * 100
            ELSE 0.0
        END as actual_coverage
    FROM dataset_country dc
    JOIN country c ON dc.country_id = c.code
    WHERE dc.dataset_id = dataset_uuid;
END
$$ LANGUAGE plpgsql;

-- Function to clean up old daily statistics to prevent JSONB growth
-- Keeps only the last 30 days of daily stats
CREATE OR REPLACE FUNCTION cleanup_old_daily_stats() RETURNS INTEGER AS $$
DECLARE
    cutoff_date DATE;
    updated_count INTEGER := 0;
    usage_record RECORD;
    cleaned_stats JSONB;
    stat_key TEXT;
BEGIN
    cutoff_date := CURRENT_DATE - INTERVAL '30 days';
    
    FOR usage_record IN SELECT dataset_id, daily_stats FROM dataset_usage WHERE daily_stats != '{}'::jsonb
    LOOP
        cleaned_stats := '{}'::jsonb;
        
        -- Keep only stats from the last 30 days
        FOR stat_key IN SELECT jsonb_object_keys(usage_record.daily_stats)
        LOOP
            IF stat_key::DATE >= cutoff_date THEN
                cleaned_stats := cleaned_stats || jsonb_build_object(stat_key, usage_record.daily_stats->stat_key);
            END IF;
        END LOOP;
        
        -- Update if stats were changed
        IF cleaned_stats != usage_record.daily_stats THEN
            UPDATE dataset_usage 
            SET daily_stats = cleaned_stats 
            WHERE dataset_id = usage_record.dataset_id;
            updated_count := updated_count + 1;
        END IF;
    END LOOP;
    
    RETURN updated_count;
END
$$ LANGUAGE plpgsql;

-- Function to monitor migration progress between old and new schemas
-- Provides visibility into data migration status
CREATE OR REPLACE FUNCTION monitor_migration_progress() 
RETURNS TABLE(
    table_name TEXT,
    old_schema_count BIGINT,
    new_schema_count BIGINT,
    migration_percent DOUBLE PRECISION
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'Datasets'::TEXT as table_name,
        (SELECT COUNT(*) FROM datasets_dataset) as old_schema_count,
        (SELECT COUNT(*) FROM dataset) as new_schema_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset) > 0 THEN
                ((SELECT COUNT(*) FROM dataset)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset)::DOUBLE PRECISION) * 100
            ELSE 0.0
        END as migration_percent
    
    UNION ALL
    
    SELECT 
        'Dataset Coverage'::TEXT as table_name,
        (SELECT COUNT(*) FROM datasets_dataset WHERE bbox IS NOT NULL) as old_schema_count,
        (SELECT COUNT(*) FROM dataset_coverage) as new_schema_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset WHERE bbox IS NOT NULL) > 0 THEN
                ((SELECT COUNT(*) FROM dataset_coverage)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset WHERE bbox IS NOT NULL)::DOUBLE PRECISION) * 100
            ELSE 0.0
        END as migration_percent;
END
$$ LANGUAGE plpgsql;

-- Function for emergency rollback capability (development/testing only)  
-- WARNING: This will drop the normalized schema tables
CREATE OR REPLACE FUNCTION rollback_to_old_structure(include_country BOOLEAN DEFAULT FALSE) RETURNS BOOLEAN AS $$
DECLARE
    table_names TEXT[] := ARRAY[
        'dataset_metadata', 'dataset_usage', 'dataset_classification', 
        'dataset_country', 'dataset_endpoint', 'dataset_coverage', 
        'dataset', 'classification'
    ];
    table_name TEXT;
    app_env TEXT;
BEGIN
    -- Hardened safety check: require development environment setting
    app_env := current_setting('app.env', true);
    IF app_env IS NULL OR app_env != 'dev' THEN
        RAISE EXCEPTION 'Rollback only allowed when app.env is set to ''dev''';
    END IF;
    
    -- Drop tables in reverse dependency order
    FOREACH table_name IN ARRAY table_names
    LOOP
        EXECUTE format('DROP TABLE IF EXISTS %I CASCADE', table_name);
    END LOOP;
    
    -- Drop country table only if explicitly requested
    IF include_country THEN
        DROP TABLE IF EXISTS country CASCADE;
    END IF;
    
    -- Drop functions and triggers
    DROP FUNCTION IF EXISTS subdivide_complex_geometry() CASCADE;
    DROP FUNCTION IF EXISTS derive_countries_from_coverage(UUID) CASCADE;
    DROP FUNCTION IF EXISTS increment_usage_counter(UUID, VARCHAR(20), INTEGER) CASCADE;
    DROP FUNCTION IF EXISTS validate_dataset_countries(UUID) CASCADE;
    DROP FUNCTION IF EXISTS cleanup_old_daily_stats() CASCADE;
    DROP FUNCTION IF EXISTS monitor_migration_progress() CASCADE;
    DROP FUNCTION IF EXISTS update_search_vector() CASCADE;
    DROP FUNCTION IF EXISTS generate_bbox_from_geometry() CASCADE;
    
    RETURN TRUE;
EXCEPTION
    WHEN OTHERS THEN
        RAISE EXCEPTION 'Rollback failed: %', SQLERRM;
END
$$ LANGUAGE plpgsql;

-- Processing log table is now managed by Django migration 0010_create_normalized_schema
-- Indexes are automatically created by Django for the ProcessingLog model

-- Create triggers for the subdivide_complex_geometry function
CREATE TRIGGER subdivide_geometry_trigger
    BEFORE INSERT OR UPDATE OF geometry ON dataset_coverage
    FOR EACH ROW EXECUTE FUNCTION subdivide_complex_geometry();

-- Create a daily cleanup job (requires pg_cron extension or external scheduler)
-- This would typically be set up separately:
-- SELECT cron.schedule('cleanup-daily-stats', '0 2 * * *', 'SELECT cleanup_old_daily_stats();');