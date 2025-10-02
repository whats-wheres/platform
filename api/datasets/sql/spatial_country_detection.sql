-- Advanced spatial country detection functions using GlobalGazetteer
-- These functions provide accurate geographic coverage detection for dataset migration

-- Function to detect countries from geometry using spatial intersection
-- Returns: country_code (alpha-2), country_name, coverage_percent, intersection_area_sqkm
CREATE OR REPLACE FUNCTION detect_countries_from_geometry(
    dataset_geom geometry,
    min_coverage_percent DOUBLE PRECISION DEFAULT 0.1
) 
RETURNS TABLE(
    country_code VARCHAR(2), 
    country_name VARCHAR(100),
    coverage_percent DOUBLE PRECISION,
    intersection_area_sqkm DOUBLE PRECISION
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
BEGIN
    -- Validate input geometry: check for null or empty geometries
    IF dataset_geom IS NULL OR ST_IsEmpty(dataset_geom) THEN
        RETURN;
    END IF;
    
    -- Calculate dataset geometry area in square kilometres
    geom_area_sqkm := ST_Area(ST_Transform(dataset_geom, 3857)) / 1000000.0;
    
    -- Return countries with meaningful intersection using optimized ST_Transform calls
    RETURN QUERY
    WITH spatial_calculations AS (
        SELECT 
            c.alpha2,
            c.name,
            -- Pre-compute transformed geometries to avoid multiple calls
            ST_Transform(dataset_geom, 4326) as dataset_geom_4326,
            ST_Transform(c.geom, 4326) as country_geom_4326,
            c.geom as country_geom_original
        FROM country c
        WHERE c.geom IS NOT NULL 
        AND c.alpha2 IS NOT NULL
    ),
    intersection_calculations AS (
        SELECT 
            sc.alpha2,
            sc.name,
            -- Single intersection calculation per country
            ST_Intersection(sc.dataset_geom_4326, sc.country_geom_4326) as intersection_geom_4326,
            -- Test intersection first to avoid expensive calculations
            ST_Intersects(sc.dataset_geom_4326, sc.country_geom_4326) as intersects
        FROM spatial_calculations sc
    )
    SELECT 
        ic.alpha2 as country_code,
        ic.name as country_name,
        CASE 
            WHEN ic.intersects AND geom_area_sqkm > 0 THEN
                (ST_Area(ST_Transform(ic.intersection_geom_4326, 3857)) / 1000000.0) / geom_area_sqkm * 100
            ELSE 0.0
        END as coverage_percent,
        CASE 
            WHEN ic.intersects THEN
                ST_Area(ST_Transform(ic.intersection_geom_4326, 3857)) / 1000000.0
            ELSE 0.0
        END as intersection_area_sqkm
    FROM intersection_calculations ic
    WHERE ic.intersects
    AND (
        geom_area_sqkm = 0 OR 
        (ST_Area(ST_Transform(ic.intersection_geom_4326, 3857)) / 1000000.0) / geom_area_sqkm * 100 >= min_coverage_percent
    )
    ORDER BY coverage_percent DESC, intersection_area_sqkm DESC;
END
$$ LANGUAGE plpgsql;

-- Function to detect countries using GlobalGazetteer for more detailed analysis
-- Returns: country_code (alpha-2), place_count, confidence_score
CREATE OR REPLACE FUNCTION detect_countries_from_gazetteer(
    dataset_geom geometry,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.5
) 
RETURNS TABLE(
    country_code VARCHAR(2), 
    place_count INTEGER,
    confidence_score DOUBLE PRECISION
) AS $$
BEGIN
    -- Use GlobalGazetteer to find places within the geometry
    RETURN QUERY
    SELECT 
        g.country_code,
        COUNT(*)::INTEGER as place_count,
        LEAST(1.0, COUNT(*) / 10.0) as confidence_score  -- Normalize based on place count
    FROM datasets_globalgazetteer g
    WHERE g.country_code IS NOT NULL
    AND g.coordinates IS NOT NULL
    AND ST_Within(ST_Transform(g.coordinates, 4326), ST_Transform(dataset_geom, 4326))
    GROUP BY g.country_code
    HAVING COUNT(*) > 0 AND LEAST(1.0, COUNT(*) / 10.0) >= confidence_threshold
    ORDER BY confidence_score DESC, place_count DESC;
END
$$ LANGUAGE plpgsql;

-- Function to handle antimeridian crossing geometries
CREATE OR REPLACE FUNCTION detect_countries_antimeridian_safe(
    dataset_geom geometry,
    min_coverage_percent DOUBLE PRECISION DEFAULT 0.1
) 
RETURNS TABLE(
    country_code VARCHAR(2), 
    country_name VARCHAR(100),
    coverage_percent DOUBLE PRECISION
) AS $$
DECLARE
    geom_bbox box2d;
    crosses_antimeridian BOOLEAN;
    west_geom geometry;
    east_geom geometry;
    normalized_geom geometry;
BEGIN
    -- Get geometry bounding box
    geom_bbox := box2d(ST_Envelope(dataset_geom));
    
    -- Robust crossing test: check if longitude spans more than 180 degrees
    -- or if max longitude is greater than 180 or min longitude is less than -180
    crosses_antimeridian := (
        ST_XMax(geom_bbox) - ST_XMin(geom_bbox) > 180 OR 
        ST_XMax(geom_bbox) > 180 OR 
        ST_XMin(geom_bbox) < -180
    );
    
    IF crosses_antimeridian THEN
        -- Use ST_ShiftLongitude to normalize geometries crossing antimeridian
        normalized_geom := ST_ShiftLongitude(dataset_geom);
        
        -- Run standard detection on normalized geometry
        RETURN QUERY
        SELECT 
            dc.country_code,
            dc.country_name,
            dc.coverage_percent
        FROM detect_countries_from_geometry(normalized_geom, min_coverage_percent) dc;
    ELSE
        -- Normal processing for geometries that don't cross antimeridian
        RETURN QUERY
        SELECT 
            dc.country_code,
            dc.country_name,
            dc.coverage_percent
        FROM detect_countries_from_geometry(dataset_geom, min_coverage_percent) dc;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Function for centroid-based fallback detection
CREATE OR REPLACE FUNCTION detect_countries_centroid_fallback(
    dataset_geom geometry
) 
RETURNS TABLE(
    country_code VARCHAR(2), 
    country_name VARCHAR(100),
    confidence_score DOUBLE PRECISION
) AS $$
DECLARE
    centroid_point geometry;
BEGIN
    -- Get geometry centroid
    centroid_point := ST_Centroid(dataset_geom);
    
    -- Find countries containing the centroid using optimized transformations
    RETURN QUERY
    WITH transformed_geometries AS (
        SELECT 
            c.alpha2,
            c.name,
            ST_Transform(c.geom, 4326) as country_geom_4326
        FROM country c
        WHERE c.geom IS NOT NULL 
        AND c.alpha2 IS NOT NULL
    )
    SELECT 
        tg.alpha2 as country_code,
        tg.name as country_name,
        0.5::DOUBLE PRECISION as confidence_score  -- Medium confidence for centroid-based detection
    FROM transformed_geometries tg
    WHERE ST_Contains(tg.country_geom_4326, ST_Transform(centroid_point, 4326))
    ORDER BY tg.name;
END
$$ LANGUAGE plpgsql;

-- Comprehensive country detection function that combines all methods  
-- Returns: country_code (alpha-2), country_name, coverage_percent, detection_method, confidence_score
CREATE OR REPLACE FUNCTION detect_countries_comprehensive(
    dataset_geom geometry,
    min_coverage_percent DOUBLE PRECISION DEFAULT 0.1
) 
RETURNS TABLE(
    country_code VARCHAR(2), 
    country_name VARCHAR(100),
    coverage_percent DOUBLE PRECISION,
    detection_method VARCHAR(20),
    confidence_score DOUBLE PRECISION
) AS $$
BEGIN
    -- First try spatial intersection
    RETURN QUERY
    SELECT 
        dc.country_code,
        dc.country_name,
        dc.coverage_percent,
        'spatial'::VARCHAR(20) as detection_method,
        CASE 
            WHEN dc.coverage_percent >= 50 THEN 1.0
            WHEN dc.coverage_percent >= 10 THEN 0.9
            WHEN dc.coverage_percent >= 1 THEN 0.8
            ELSE 0.7
        END as confidence_score
    FROM detect_countries_antimeridian_safe(dataset_geom, min_coverage_percent) dc;
    
    -- If no results from spatial intersection, try gazetteer-based detection
    IF NOT FOUND THEN
        RETURN QUERY
        SELECT 
            c.alpha2 as country_code,
            c.name as country_name,
            0.0 as coverage_percent,
            'gazetteer'::VARCHAR(20) as detection_method,
            g.confidence_score
        FROM detect_countries_from_gazetteer(dataset_geom, 0.3) g
        JOIN country c ON c.alpha2 = g.country_code;
    END IF;
    
    -- If still no results, try centroid fallback
    IF NOT FOUND THEN
        RETURN QUERY
        SELECT 
            cf.country_code,
            cf.country_name,
            0.0 as coverage_percent,
            'centroid'::VARCHAR(20) as detection_method,
            cf.confidence_score
        FROM detect_countries_centroid_fallback(dataset_geom) cf;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Batch processing function for efficient migration
CREATE OR REPLACE FUNCTION populate_dataset_countries_batch(
    batch_size INTEGER DEFAULT 1000,
    offset_value INTEGER DEFAULT 0
) 
RETURNS TABLE(
    datasets_processed INTEGER,
    countries_added INTEGER,
    errors_encountered INTEGER
) AS $$
DECLARE
    dataset_record RECORD;
    country_record RECORD;
    datasets_count INTEGER := 0;
    countries_count INTEGER := 0;
    errors_count INTEGER := 0;
    coverage_geom geometry;
BEGIN
    -- Process datasets in batch
    FOR dataset_record IN 
        SELECT d.id, dc.geometry
        FROM dataset d
        JOIN dataset_coverage dc ON d.id = dc.dataset_id
        WHERE dc.geometry IS NOT NULL
        ORDER BY d.id
        LIMIT batch_size OFFSET offset_value
    LOOP
        BEGIN
            datasets_count := datasets_count + 1;
            coverage_geom := dataset_record.geometry;
            
            -- Clear existing country assignments for this dataset
            DELETE FROM dataset_country WHERE dataset_id = dataset_record.id;
            
            -- Detect and insert country relationships
            FOR country_record IN 
                SELECT 
                    dc.country_code,
                    dc.coverage_percent,
                    c.code as country_alpha3_code
                FROM detect_countries_comprehensive(coverage_geom, 0.1) dc
                JOIN country c ON c.alpha2 = dc.country_code
            LOOP
                INSERT INTO dataset_country (dataset_id, country_id, coverage_percent)
                VALUES (
                    dataset_record.id, 
                    country_record.country_alpha3_code, 
                    GREATEST(country_record.coverage_percent, 0.1)
                )
                ON CONFLICT (dataset_id, country_id) DO UPDATE SET
                    coverage_percent = GREATEST(EXCLUDED.coverage_percent, dataset_country.coverage_percent);
                
                countries_count := countries_count + 1;
            END LOOP;
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details (safely handle missing log table)
                BEGIN
                    INSERT INTO processing_log (operation, dataset_id, message, created_at)
                    VALUES ('country_detection_error', dataset_record.id, SQLERRM, NOW());
                EXCEPTION
                    WHEN undefined_table THEN
                        RAISE NOTICE 'country_detection_error: % (dataset_id=%)', SQLERRM, dataset_record.id;
                END;
        END;
    END LOOP;
    
    -- Return statistics
    RETURN QUERY
    SELECT datasets_count, countries_count, errors_count;
END
$$ LANGUAGE plpgsql;

-- Function to validate country assignments against existing data
CREATE OR REPLACE FUNCTION validate_country_assignments(dataset_uuid UUID)
RETURNS TABLE(
    validation_result VARCHAR(20),
    country_code VARCHAR(2),
    spatial_coverage DOUBLE PRECISION,
    existing_in_array BOOLEAN,
    recommendation VARCHAR(100)
) AS $$
DECLARE
    old_countries TEXT[];
    dataset_geom geometry;
BEGIN
    -- Get original countries_covered array (if migration hasn't removed it yet)
    SELECT 
        COALESCE(dd.countries_covered, ARRAY[]::TEXT[]),
        dc.geometry
    INTO old_countries, dataset_geom
    FROM dataset_coverage dc
    LEFT JOIN datasets_dataset dd ON dd.id::text = (SELECT external_id FROM dataset WHERE id = dataset_uuid)
    WHERE dc.dataset_id = dataset_uuid;
    
    -- Validate spatial detection results
    RETURN QUERY
    SELECT 
        CASE 
            WHEN sdc.coverage_percent > 10 AND sdc.country_code = ANY(old_countries) THEN 'MATCH'
            WHEN sdc.coverage_percent > 10 AND NOT (sdc.country_code = ANY(old_countries)) THEN 'NEW_FOUND'
            WHEN sdc.coverage_percent <= 10 AND sdc.country_code = ANY(old_countries) THEN 'LOW_COVERAGE'
            ELSE 'UNKNOWN'
        END::VARCHAR(20) as validation_result,
        sdc.country_code,
        sdc.coverage_percent as spatial_coverage,
        (sdc.country_code = ANY(old_countries)) as existing_in_array,
        CASE 
            WHEN sdc.coverage_percent > 50 THEN 'HIGH_CONFIDENCE'
            WHEN sdc.coverage_percent > 10 THEN 'MEDIUM_CONFIDENCE'
            WHEN sdc.coverage_percent > 1 THEN 'LOW_CONFIDENCE'
            ELSE 'VERY_LOW_CONFIDENCE'
        END::VARCHAR(100) as recommendation
    FROM detect_countries_comprehensive(dataset_geom, 0.05) sdc
    ORDER BY sdc.coverage_percent DESC;
    
    -- Also check for countries in original array not found by spatial detection
    RETURN QUERY
    SELECT 
        'MISSING_SPATIAL'::VARCHAR(20) as validation_result,
        old_country::VARCHAR(2) as country_code,
        0.0 as spatial_coverage,
        true as existing_in_array,
        'INVESTIGATE_GEOMETRY'::VARCHAR(100) as recommendation
    FROM unnest(old_countries) old_country
    WHERE old_country NOT IN (
        SELECT sdc.country_code 
        FROM detect_countries_comprehensive(dataset_geom, 0.05) sdc
    );
END
$$ LANGUAGE plpgsql;

-- Function to get country detection statistics
CREATE OR REPLACE FUNCTION get_country_detection_stats()
RETURNS TABLE(
    total_datasets INTEGER,
    datasets_with_geometry INTEGER,
    datasets_with_countries INTEGER,
    avg_countries_per_dataset DOUBLE PRECISION,
    countries_coverage_distribution JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        (SELECT COUNT(*)::INTEGER FROM dataset) as total_datasets,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as datasets_with_geometry,
        (SELECT COUNT(DISTINCT dataset_id)::INTEGER FROM dataset_country) as datasets_with_countries,
        (SELECT AVG(country_count) FROM (
            SELECT COUNT(*) as country_count 
            FROM dataset_country 
            GROUP BY dataset_id
        ) cc) as avg_countries_per_dataset,
        (SELECT jsonb_object_agg(
            coverage_range, 
            dataset_count
        ) FROM (
            SELECT 
                CASE 
                    WHEN coverage_percent >= 50 THEN 'high_coverage_50_plus'
                    WHEN coverage_percent >= 10 THEN 'medium_coverage_10_to_50'
                    WHEN coverage_percent >= 1 THEN 'low_coverage_1_to_10'
                    ELSE 'minimal_coverage_under_1'
                END as coverage_range,
                COUNT(*) as dataset_count
            FROM dataset_country
            GROUP BY 1
        ) ranges) as countries_coverage_distribution;
END
$$ LANGUAGE plpgsql;

-- Utility function to refresh spatial indexes for optimal performance
CREATE OR REPLACE FUNCTION refresh_spatial_indexes() 
RETURNS VOID AS $$
BEGIN
    -- Refresh statistics on spatial tables
    ANALYZE country;
    ANALYZE dataset_coverage;
    ANALYZE datasets_globalgazetteer;
    
    -- Reindex spatial indexes if needed (uncomment for major updates)
    -- REINDEX INDEX CONCURRENTLY idx_country_geom_gist;
    -- REINDEX INDEX CONCURRENTLY idx_dataset_coverage_geometry_gist;
    -- REINDEX INDEX CONCURRENTLY idx_globalgazetteer_coordinates_gist;
    
    RAISE NOTICE 'Spatial indexes refreshed successfully';
END
$$ LANGUAGE plpgsql;

-- Create view for monitoring country detection performance
CREATE OR REPLACE VIEW country_detection_performance AS
SELECT 
    'Countries by Detection Method' as metric_name,
    jsonb_build_object(
        'spatial_detection', (
            SELECT COUNT(*) FROM dataset_country dc
            JOIN dataset_coverage dcov ON dc.dataset_id = dcov.dataset_id
            WHERE dcov.geometry IS NOT NULL AND dc.coverage_percent > 0
        ),
        'fallback_methods', (
            SELECT COUNT(*) FROM dataset_country dc
            WHERE dc.coverage_percent = 0
        ),
        'total_relationships', (SELECT COUNT(*) FROM dataset_country)
    ) as metrics
UNION ALL
SELECT 
    'Coverage Distribution' as metric_name,
    (SELECT get_country_detection_stats()).countries_coverage_distribution as metrics;

-- Create indexes for optimal performance
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_country_coverage_percent 
ON dataset_country (coverage_percent) 
WHERE coverage_percent > 0;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_country_coords 
ON datasets_globalgazetteer (country_code, coordinates) 
WHERE country_code IS NOT NULL AND coordinates IS NOT NULL;

-- Performance optimization: Create partial indexes for common queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_alpha2_geom 
ON country (alpha2, geom) 
WHERE alpha2 IS NOT NULL AND geom IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_geom_gist 
ON country USING GIST (geom) 
WHERE geom IS NOT NULL;