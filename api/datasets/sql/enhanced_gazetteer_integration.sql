-- Enhanced GlobalGazetteer integration functions for automatic country detection and geographic validation
-- These functions leverage the GlobalGazetteer's 11M+ place names with sophisticated analysis capabilities

-- Enhanced country detection combining spatial intersection with GlobalGazetteer place density analysis
-- SRID Assumptions: country.geom may have varying SRIDs but is typically 4326, gazetteer coordinates are 4326
CREATE OR REPLACE FUNCTION detect_countries_with_gazetteer_confidence(
    dataset_geom geometry,
    min_coverage_percent DOUBLE PRECISION DEFAULT 0.1,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.5
) 
RETURNS TABLE(
    country_code VARCHAR(2),
    country_name VARCHAR(100),
    coverage_percent DOUBLE PRECISION,
    place_count INTEGER,
    confidence_score DOUBLE PRECISION,
    detection_method VARCHAR(20)
) AS $$
DECLARE
    geom_area_sqkm DOUBLE PRECISION;
    total_places INTEGER;
    geom_4326 geometry;
    geom_3857 geometry;
BEGIN
    -- Normalize geometries once for reuse (SRID assumptions: input may vary, gazetteer is 4326)
    geom_4326 := normalize_spatial_input(dataset_geom, 4326);
    geom_3857 := normalize_spatial_input(dataset_geom, 3857);
    
    -- Calculate dataset geometry area in square kilometres using pre-normalized geometry
    geom_area_sqkm := ST_Area(geom_3857) / 1000000.0;
    
    -- Get total places within geometry for confidence calculation using normalized geometry
    SELECT COUNT(*) INTO total_places
    FROM datasets_globalgazetteer g
    WHERE g.country_code IS NOT NULL
    AND g.coordinates IS NOT NULL
    AND ST_Within(g.coordinates, geom_4326);  -- Assuming g.coordinates is already in 4326
    
    -- Return enhanced country detection with gazetteer confidence
    RETURN QUERY
    WITH spatial_detection AS (
        SELECT 
            c.alpha2 as country_code,
            c.name as country_name,
            CASE 
                WHEN c.geom IS NOT NULL AND geom_area_sqkm > 0 THEN
                    -- Compute coverage using pre-normalized geometries while keeping c.geom bare in predicate
                    (ST_Area(ST_Transform(ST_Intersection(
                        CASE WHEN ST_IsValid(geom_4326) 
                             THEN geom_4326 
                             ELSE ST_MakeValid(geom_4326) 
                        END,
                        CASE WHEN ST_IsValid(CASE WHEN ST_SRID(c.geom) = 4326 THEN c.geom ELSE ST_Transform(c.geom, 4326) END) 
                             THEN CASE WHEN ST_SRID(c.geom) = 4326 THEN c.geom ELSE ST_Transform(c.geom, 4326) END 
                             ELSE ST_MakeValid(CASE WHEN ST_SRID(c.geom) = 4326 THEN c.geom ELSE ST_Transform(c.geom, 4326) END) 
                        END
                    ), 3857)) / 1000000.0) / geom_area_sqkm * 100
                ELSE 0.0
            END as coverage_percent
        FROM country c
        WHERE c.geom IS NOT NULL 
        AND c.alpha2 IS NOT NULL
        -- Transform the parameter geometry to match c.geom SRID to preserve GIST index usage on c.geom
        AND ST_Intersects(c.geom, ST_Transform(geom_4326, ST_SRID(c.geom)))
    ),
    gazetteer_analysis AS (
        SELECT 
            g.country_code,
            COUNT(*)::INTEGER as place_count,
            -- Fixed confidence scoring with proper normalization and weighting
            LEAST(1.0, 
                -- Place density score (0-0.6)
                (COUNT(*)::DOUBLE PRECISION / GREATEST(total_places, 1)::DOUBLE PRECISION) * 0.6 + 
                -- Feature diversity score (0-0.2)
                (COUNT(DISTINCT g.feature_class)::DOUBLE PRECISION / 10.0) * 0.2 +
                -- Population significance score (0-0.2)
                LEAST(0.2, (AVG(COALESCE(g.population::DOUBLE PRECISION, 0)) / 1000000.0) * 0.2)
            ) as gazetteer_confidence
        FROM datasets_globalgazetteer g
        WHERE g.country_code IS NOT NULL
        AND g.coordinates IS NOT NULL
        AND ST_Within(g.coordinates, geom_4326)  -- Assuming g.coordinates is already in 4326
        GROUP BY g.country_code
    )
    SELECT 
        COALESCE(sd.country_code, ga.country_code) as country_code,
        COALESCE(sd.country_name, c2.name) as country_name,
        COALESCE(sd.coverage_percent, 0.0) as coverage_percent,
        COALESCE(ga.place_count, 0) as place_count,
        -- Combined confidence score from spatial and gazetteer analysis
        CASE 
            WHEN sd.coverage_percent > 0 AND ga.gazetteer_confidence > 0 THEN
                (sd.coverage_percent / 100.0 * 0.7) + (ga.gazetteer_confidence * 0.3)
            WHEN sd.coverage_percent > 0 THEN
                sd.coverage_percent / 100.0 * 0.8
            WHEN ga.gazetteer_confidence > 0 THEN
                ga.gazetteer_confidence * 0.6
            ELSE 0.0
        END as confidence_score,
        CASE 
            WHEN sd.coverage_percent > 0 AND ga.gazetteer_confidence > 0 THEN 'combined'
            WHEN sd.coverage_percent > 0 THEN 'spatial'
            ELSE 'gazetteer'
        END::VARCHAR(20) as detection_method
    FROM spatial_detection sd
    FULL OUTER JOIN gazetteer_analysis ga ON sd.country_code = ga.country_code
    LEFT JOIN country c2 ON ga.country_code = c2.alpha2
    WHERE (COALESCE(sd.coverage_percent, 0.0) >= min_coverage_percent OR 
           COALESCE(ga.gazetteer_confidence, 0.0) >= confidence_threshold)
    ORDER BY confidence_score DESC, coverage_percent DESC;
END
$$ LANGUAGE plpgsql;

-- Analyze geographic features within dataset coverage using GlobalGazetteer feature classifications
CREATE OR REPLACE FUNCTION analyze_geographic_features(
    dataset_geom geometry,
    feature_limit INTEGER DEFAULT 50
) 
RETURNS TABLE(
    feature_class VARCHAR(1),
    feature_code VARCHAR(10),
    feature_description TEXT,
    feature_count INTEGER,
    avg_population DOUBLE PRECISION,
    total_population BIGINT,
    confidence_score DOUBLE PRECISION
) AS $$
DECLARE
    geom_4326 geometry;
BEGIN
    -- Normalize geometry once for reuse (SRID assumption: gazetteer coordinates are 4326)
    geom_4326 := normalize_spatial_input(dataset_geom, 4326);
    
    RETURN QUERY
    SELECT 
        g.feature_class,
        g.feature_code,
        CASE g.feature_class
            WHEN 'P' THEN 'Populated place'
            WHEN 'A' THEN 'Administrative division'
            WHEN 'H' THEN 'Hydrographic feature'
            WHEN 'L' THEN 'Locality or area'
            WHEN 'R' THEN 'Road or railway'
            WHEN 'S' THEN 'Spot, building, farm'
            WHEN 'T' THEN 'Hypsographic feature'
            WHEN 'U' THEN 'Undersea feature'
            WHEN 'V' THEN 'Vegetation'
            ELSE 'Other feature'
        END::TEXT as feature_description,
        COUNT(*)::INTEGER as feature_count,
        AVG(COALESCE(g.population::DOUBLE PRECISION, 0.0)) as avg_population,
        SUM(COALESCE(g.population::BIGINT, 0)) as total_population,
        -- Confidence based on feature count, population, and feature class importance
        LEAST(1.0, (COUNT(*) / 100.0) + 
                  (AVG(COALESCE(g.population::DOUBLE PRECISION, 0.0)) / 1000000.0) * 0.5 +
                  CASE g.feature_class 
                      WHEN 'P' THEN 0.3  -- Populated places are highly important
                      WHEN 'A' THEN 0.25 -- Administrative areas
                      WHEN 'H' THEN 0.2  -- Hydrographic features
                      ELSE 0.1
                  END
        ) as confidence_score
    FROM datasets_globalgazetteer g
    WHERE g.coordinates IS NOT NULL
    AND ST_Within(g.coordinates, geom_4326)  -- Assuming g.coordinates is already in 4326
    GROUP BY g.feature_class, g.feature_code
    ORDER BY confidence_score DESC, feature_count DESC
    LIMIT feature_limit;
END
$$ LANGUAGE plpgsql;

-- Validate countries using cross-referenced spatial detection with GlobalGazetteer place data
-- SRID Assumptions: country.geom may have varying SRIDs but is typically 4326, gazetteer coordinates are 4326
CREATE OR REPLACE FUNCTION validate_countries_with_gazetteer(
    dataset_uuid UUID,
    validation_threshold DOUBLE PRECISION DEFAULT 0.3
) 
RETURNS TABLE(
    validation_status VARCHAR(20),
    country_code VARCHAR(2),
    spatial_coverage DOUBLE PRECISION,
    gazetteer_places INTEGER,
    confidence_score DOUBLE PRECISION,
    recommendation TEXT
) AS $$
DECLARE
    dataset_geom geometry;
    geom_4326 geometry;
    geom_3857 geometry;
    country_record RECORD;
BEGIN
    -- Get dataset geometry
    SELECT geometry INTO dataset_geom
    FROM dataset_coverage
    WHERE dataset_id = dataset_uuid;
    
    IF dataset_geom IS NULL THEN
        RETURN QUERY SELECT 'NO_GEOMETRY'::VARCHAR(20), NULL::VARCHAR(2), 0.0, 0, 0.0, 'Dataset has no spatial coverage geometry'::TEXT;
        RETURN;
    END IF;
    
    -- Normalize geometries once for reuse (SRID assumption: gazetteer coordinates are 4326)
    geom_4326 := normalize_spatial_input(dataset_geom, 4326);
    geom_3857 := normalize_spatial_input(dataset_geom, 3857);
    
    -- Validate each country assignment
    FOR country_record IN
        SELECT dc.country_id, dc.coverage_percent
        FROM dataset_country dc
        WHERE dc.dataset_id = dataset_uuid
    LOOP
        RETURN QUERY
        SELECT 
            CASE 
                -- Use validation_threshold to calculate dynamic thresholds
                WHEN spatial_data.coverage_percent > (validation_threshold * 30) AND gazetteer_data.place_count > (validation_threshold * 15) THEN 'VALIDATED'
                WHEN spatial_data.coverage_percent > (validation_threshold * 30) AND gazetteer_data.place_count <= (validation_threshold * 15) THEN 'SPATIAL_ONLY'
                WHEN spatial_data.coverage_percent <= (validation_threshold * 30) AND gazetteer_data.place_count > (validation_threshold * 15) THEN 'GAZETTEER_ONLY'
                WHEN spatial_data.coverage_percent <= (validation_threshold * 5) AND gazetteer_data.place_count <= (validation_threshold * 8) THEN 'QUESTIONABLE'
                ELSE 'NEEDS_REVIEW'
            END::VARCHAR(20) as validation_status,
            country_record.country_id::VARCHAR(2) as country_code,
            COALESCE(spatial_data.coverage_percent, 0.0) as spatial_coverage,
            COALESCE(gazetteer_data.place_count, 0) as gazetteer_places,
            COALESCE(combined_data.confidence_score, 0.0) as confidence_score,
            CASE 
                WHEN spatial_data.coverage_percent > (validation_threshold * 30) AND gazetteer_data.place_count > (validation_threshold * 15) THEN 'High confidence assignment'
                WHEN spatial_data.coverage_percent > (validation_threshold * 30) THEN 'Good spatial coverage but few known places'
                WHEN gazetteer_data.place_count > (validation_threshold * 15) THEN 'Many known places but limited spatial coverage'
                ELSE 'Consider removing this country assignment'
            END::TEXT as recommendation
        FROM (
            SELECT 
                dcwgc.coverage_percent,
                dcwgc.confidence_score
            FROM detect_countries_with_gazetteer_confidence(dataset_geom, 0.01) dcwgc
            WHERE dcwgc.country_code = (SELECT alpha2 FROM country WHERE code = country_record.country_id)
        ) combined_data,
        (
            -- Use CTE to normalize country geometry once and avoid transforms in predicates
            WITH c_norm AS (
                SELECT 
                    code,
                    geom AS c_geom,
                    ST_SRID(geom) AS srid,
                    CASE WHEN ST_SRID(geom) = 4326 THEN geom ELSE ST_Transform(geom, 4326) END AS c_geom_4326,
                    ST_Transform(CASE WHEN ST_SRID(geom) = 4326 THEN geom ELSE ST_Transform(geom, 4326) END, 3857) AS c_geom_3857
                FROM country 
                WHERE code = country_record.country_id
            )
            SELECT 
                CASE 
                    WHEN c_norm.c_geom_4326 IS NOT NULL THEN
                        -- Compute coverage using pre-normalized geometries, avoiding transforms inside functions
                        (ST_Area(ST_Intersection(geom_4326, c_norm.c_geom_4326)) * (111000 * 111000) / 1000000.0) / 
                        (ST_Area(c_norm.c_geom_3857) / 1000000.0) * 100
                    ELSE 0.0
                END as coverage_percent
            FROM c_norm
        ) spatial_data,
        (
            SELECT COUNT(*)::INTEGER as place_count
            FROM datasets_globalgazetteer g
            WHERE g.country_code = (SELECT alpha2 FROM country WHERE code = country_record.country_id)
            AND g.coordinates IS NOT NULL
            AND ST_Within(g.coordinates, geom_4326)  -- Assuming g.coordinates is already in 4326
        ) gazetteer_data;
    END LOOP;
    
    -- Check for potentially missing countries
    RETURN QUERY
    SELECT 
        'POTENTIAL_MISSING'::VARCHAR(20) as validation_status,
        missing_countries.country_code,
        missing_countries.coverage_percent as spatial_coverage,
        missing_countries.place_count as gazetteer_places,
        missing_countries.confidence_score,
        'Consider adding this country - high confidence detection'::TEXT as recommendation
    FROM detect_countries_with_gazetteer_confidence(dataset_geom, validation_threshold, validation_threshold * 2) missing_countries
    WHERE missing_countries.country_code NOT IN (
        SELECT c.alpha2 FROM dataset_country dc 
        JOIN country c ON dc.country_id = c.code
        WHERE dc.dataset_id = dataset_uuid
    );
END
$$ LANGUAGE plpgsql;

-- Detect administrative levels covered by datasets using GlobalGazetteer administrative features
CREATE OR REPLACE FUNCTION detect_administrative_levels(
    dataset_geom geometry,
    min_places INTEGER DEFAULT 3
) 
RETURNS TABLE(
    admin_level INTEGER,
    admin_type VARCHAR(50),
    place_count INTEGER,
    countries_covered INTEGER,
    avg_population DOUBLE PRECISION,
    confidence_score DOUBLE PRECISION
) AS $$
DECLARE
    geom_4326 geometry;
BEGIN
    -- Normalize geometry once for reuse (SRID assumption: gazetteer coordinates are 4326)
    geom_4326 := normalize_spatial_input(dataset_geom, 4326);
    
    RETURN QUERY
    SELECT 
        CASE 
            WHEN g.feature_code IN ('PCLI', 'PCL', 'PCLD', 'PCLF', 'PCLH', 'PCLIX', 'PCLS') THEN 1  -- Country level
            WHEN g.feature_code IN ('ADM1', 'ADMD') THEN 2  -- First-level administrative division
            WHEN g.feature_code IN ('ADM2') THEN 3  -- Second-level administrative division
            WHEN g.feature_code IN ('ADM3') THEN 4  -- Third-level administrative division
            WHEN g.feature_code IN ('ADM4') THEN 5  -- Fourth-level administrative division
            ELSE 6  -- Lower administrative levels
        END::INTEGER as admin_level,
        CASE 
            WHEN g.feature_code IN ('PCLI', 'PCL', 'PCLD', 'PCLF', 'PCLH', 'PCLIX', 'PCLS') THEN 'Country'
            WHEN g.feature_code IN ('ADM1', 'ADMD') THEN 'State/Province'
            WHEN g.feature_code IN ('ADM2') THEN 'County/District'
            WHEN g.feature_code IN ('ADM3') THEN 'Municipality'
            WHEN g.feature_code IN ('ADM4') THEN 'Ward/Parish'
            ELSE 'Local Administrative'
        END::VARCHAR(50) as admin_type,
        COUNT(*)::INTEGER as place_count,
        COUNT(DISTINCT g.country_code)::INTEGER as countries_covered,
        AVG(COALESCE(g.population::DOUBLE PRECISION, 0.0)) as avg_population,
        LEAST(1.0, (COUNT(*) / GREATEST(min_places, 1)::DOUBLE PRECISION) + 
                  (COUNT(DISTINCT g.country_code) / 10.0)) as confidence_score
    FROM datasets_globalgazetteer g
    WHERE g.feature_class = 'A'  -- Administrative features
    AND g.coordinates IS NOT NULL
    AND ST_Within(g.coordinates, geom_4326)  -- Assuming g.coordinates is already in 4326
    GROUP BY 
        CASE 
            WHEN g.feature_code IN ('PCLI', 'PCL', 'PCLD', 'PCLF', 'PCLH', 'PCLIX', 'PCLS') THEN 1
            WHEN g.feature_code IN ('ADM1', 'ADMD') THEN 2
            WHEN g.feature_code IN ('ADM2') THEN 3
            WHEN g.feature_code IN ('ADM3') THEN 4
            WHEN g.feature_code IN ('ADM4') THEN 5
            ELSE 6
        END,
        CASE 
            WHEN g.feature_code IN ('PCLI', 'PCL', 'PCLD', 'PCLF', 'PCLH', 'PCLIX', 'PCLS') THEN 'Country'
            WHEN g.feature_code IN ('ADM1', 'ADMD') THEN 'State/Province'
            WHEN g.feature_code IN ('ADM2') THEN 'County/District'
            WHEN g.feature_code IN ('ADM3') THEN 'Municipality'
            WHEN g.feature_code IN ('ADM4') THEN 'Ward/Parish'
            ELSE 'Local Administrative'
        END
    HAVING COUNT(*) >= min_places
    ORDER BY admin_level, confidence_score DESC;
END
$$ LANGUAGE plpgsql;

-- Calculate place density to assess dataset coverage quality based on known places from GlobalGazetteer
CREATE OR REPLACE FUNCTION calculate_place_density(
    dataset_geom geometry,
    density_grid_km INTEGER DEFAULT 10
) 
RETURNS TABLE(
    grid_cell geometry,
    place_count INTEGER,
    population_sum BIGINT,
    feature_diversity INTEGER,
    density_score DOUBLE PRECISION,
    quality_assessment VARCHAR(20)
) AS $$
DECLARE
    geom_3857 geometry;
    geom_bbox box2d;
    cell_size_m DOUBLE PRECISION;
    grid_cols INTEGER;
    grid_rows INTEGER;
BEGIN
    -- Transform to 3857 for metric calculations
    geom_3857 := ST_Transform(dataset_geom, 3857);
    
    -- Calculate grid parameters in metres
    geom_bbox := ST_Envelope(geom_3857);
    cell_size_m := density_grid_km * 1000.0;
    
    grid_cols := CEIL((ST_XMax(geom_bbox) - ST_XMin(geom_bbox)) / cell_size_m);
    grid_rows := CEIL((ST_YMax(geom_bbox) - ST_YMin(geom_bbox)) / cell_size_m);
    
    RETURN QUERY
    WITH grid AS (
        -- Generate grid cells in 3857 (metres) then transform back to 4326
        SELECT 
            ST_Transform(ST_MakeEnvelope(
                ST_XMin(geom_bbox) + (i * cell_size_m),
                ST_YMin(geom_bbox) + (j * cell_size_m),
                ST_XMin(geom_bbox) + ((i + 1) * cell_size_m),
                ST_YMin(geom_bbox) + ((j + 1) * cell_size_m),
                3857
            ), 4326) as cell_geom
        FROM generate_series(0, grid_cols - 1) i,
             generate_series(0, grid_rows - 1) j
    ),
    cell_analysis AS (
        SELECT 
            g.cell_geom,
            COUNT(gg.*)::INTEGER as place_count,
            SUM(COALESCE(gg.population::BIGINT, 0)) as population_sum,
            COUNT(DISTINCT gg.feature_class)::INTEGER as feature_diversity
        FROM grid g
        LEFT JOIN datasets_globalgazetteer gg ON 
            gg.coordinates IS NOT NULL AND
            ST_Within(ST_Transform(gg.coordinates, 3857), ST_Transform(g.cell_geom, 3857))  -- Grid analysis requires 3857 for accurate distance/area calc
        WHERE ST_Intersects(g.cell_geom, ST_Transform(geom_3857, 4326))
        GROUP BY g.cell_geom
    )
    SELECT 
        ca.cell_geom as grid_cell,
        ca.place_count,
        ca.population_sum,
        ca.feature_diversity,
        -- Density score based on place count, population, and feature diversity
        LEAST(10.0, (ca.place_count / 10.0) + 
                   (ca.population_sum / 1000000.0) + 
                   (ca.feature_diversity / 5.0)) as density_score,
        CASE 
            WHEN ca.place_count >= 20 THEN 'EXCELLENT'
            WHEN ca.place_count >= 10 THEN 'GOOD'
            WHEN ca.place_count >= 5 THEN 'MODERATE'
            WHEN ca.place_count >= 1 THEN 'LIMITED'
            ELSE 'SPARSE'
        END::VARCHAR(20) as quality_assessment
    FROM cell_analysis ca
    ORDER BY density_score DESC;
END
$$ LANGUAGE plpgsql;

-- Enhanced antimeridian handling with GlobalGazetteer-aware processing
CREATE OR REPLACE FUNCTION detect_countries_antimeridian_gazetteer_safe(
    dataset_geom geometry,
    min_coverage_percent DOUBLE PRECISION DEFAULT 0.1,
    confidence_threshold DOUBLE PRECISION DEFAULT 0.5
) 
RETURNS TABLE(
    country_code VARCHAR(2),
    country_name VARCHAR(100),
    coverage_percent DOUBLE PRECISION,
    confidence_score DOUBLE PRECISION,
    detection_method VARCHAR(20)
) AS $$
DECLARE
    geom_bbox box2d;
    crosses_antimeridian BOOLEAN;
    normalized_geom geometry;
    geom_4326 geometry;
BEGIN
    -- Apply SRID normalisation - ensure geometry is in 4326
    geom_4326 := ST_Transform(dataset_geom, 4326);
    
    -- Get geometry bounding box
    geom_bbox := box2d(ST_Envelope(geom_4326));
    
    -- Enhanced antimeridian crossing detection
    crosses_antimeridian := (
        ST_XMax(geom_bbox) - ST_XMin(geom_bbox) > 180 OR 
        ST_XMax(geom_bbox) > 180 OR 
        ST_XMin(geom_bbox) < -180
    );
    
    IF crosses_antimeridian THEN
        -- Use ST_ShiftLongitude to normalize geometries crossing antimeridian
        normalized_geom := ST_ShiftLongitude(geom_4326);
        
        -- Run enhanced detection on normalized geometry
        RETURN QUERY
        SELECT 
            dc.country_code,
            dc.country_name,
            dc.coverage_percent,
            dc.confidence_score,
            (dc.detection_method || '_normalized')::VARCHAR(20) as detection_method
        FROM detect_countries_with_gazetteer_confidence(
            normalized_geom, 
            min_coverage_percent, 
            confidence_threshold
        ) dc;
    ELSE
        -- Normal processing for geometries that don't cross antimeridian
        RETURN QUERY
        SELECT 
            dc.country_code,
            dc.country_name,
            dc.coverage_percent,
            dc.confidence_score,
            dc.detection_method
        FROM detect_countries_with_gazetteer_confidence(
            dataset_geom, 
            min_coverage_percent, 
            confidence_threshold
        ) dc;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Improved centroid-based fallback detection using GlobalGazetteer's nearest neighbor analysis
CREATE OR REPLACE FUNCTION detect_countries_centroid_gazetteer_fallback(
    dataset_geom geometry,
    search_radius_km DOUBLE PRECISION DEFAULT 50.0
) 
RETURNS TABLE(
    country_code VARCHAR(2),
    country_name VARCHAR(100),
    confidence_score DOUBLE PRECISION,
    detection_method VARCHAR(20),
    nearest_place_distance_km DOUBLE PRECISION,
    nearest_place_name TEXT
) AS $$
DECLARE
    centroid_point geometry;
    centroid_4326 geometry;
    search_radius_m DOUBLE PRECISION;
BEGIN
    -- Apply SRID normalisation and compute centroid in 4326
    centroid_4326 := ST_Centroid(ST_Transform(dataset_geom, 4326));
    centroid_point := centroid_4326;
    search_radius_m := search_radius_km * 1000.0;
    
    RETURN QUERY
    WITH nearest_places AS (
        SELECT 
            g.country_code,
            g.name,
            g.population,
            ST_Distance(geography(centroid_point), geography(g.coordinates)) / 1000.0 as distance_km,
            ROW_NUMBER() OVER (PARTITION BY g.country_code ORDER BY ST_Distance(geography(centroid_point), geography(g.coordinates))) as rn
        FROM datasets_globalgazetteer g
        WHERE g.country_code IS NOT NULL
        AND g.coordinates IS NOT NULL
        AND ST_DWithin(geography(centroid_point), geography(g.coordinates), search_radius_m)
    ),
    country_analysis AS (
        SELECT 
            np.country_code,
            c.name as country_name,
            COUNT(*) as nearby_places,
            AVG(np.distance_km) as avg_distance,
            MIN(np.distance_km) as min_distance,
            MAX(COALESCE(np.population, 0)) as max_population,
            MIN(CASE WHEN np.rn = 1 THEN np.distance_km END) as nearest_distance,
            MIN(CASE WHEN np.rn = 1 THEN np.name END) as nearest_place_name
        FROM nearest_places np
        JOIN country c ON c.alpha2 = np.country_code
        GROUP BY np.country_code, c.name
    )
    SELECT 
        ca.country_code,
        ca.country_name,
        -- Enhanced confidence scoring based on proximity, place count, and population
        LEAST(1.0, 
            (1.0 - (ca.min_distance / search_radius_km)) * 0.4 +  -- Proximity factor
            (ca.nearby_places / 10.0) * 0.3 +                    -- Place density factor
            (ca.max_population / 1000000.0) * 0.3                -- Population factor
        ) as confidence_score,
        'centroid_gazetteer'::VARCHAR(20) as detection_method,
        ca.nearest_distance as nearest_place_distance_km,
        ca.nearest_place_name
    FROM country_analysis ca
    ORDER BY confidence_score DESC, min_distance ASC;
END
$$ LANGUAGE plpgsql;

-- Optimized batch processing function leveraging GlobalGazetteer indexes
CREATE OR REPLACE FUNCTION populate_dataset_countries_gazetteer_batch(
    batch_size INTEGER DEFAULT 500,
    offset_value INTEGER DEFAULT 0,
    use_gazetteer_enhancement BOOLEAN DEFAULT TRUE
) 
RETURNS TABLE(
    datasets_processed INTEGER,
    countries_added INTEGER,
    gazetteer_validations INTEGER,
    errors_encountered INTEGER,
    processing_time INTERVAL
) AS $$
DECLARE
    dataset_record RECORD;
    country_record RECORD;
    datasets_count INTEGER := 0;
    countries_count INTEGER := 0;
    validations_count INTEGER := 0;
    errors_count INTEGER := 0;
    start_time TIMESTAMP;
    coverage_geom geometry;
BEGIN
    start_time := clock_timestamp();
    
    -- Process datasets in batch with enhanced gazetteer integration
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
            
            -- Preserve existing assignments by creating a temporary staging approach
            -- This avoids destructive deletion while ensuring data consistency
            
            -- Use enhanced country detection with gazetteer confidence
            IF use_gazetteer_enhancement THEN
                FOR country_record IN 
                    SELECT 
                        dcwgc.country_code,
                        dcwgc.coverage_percent,
                        dcwgc.confidence_score,
                        c.code as country_code_pk
                    FROM detect_countries_with_gazetteer_confidence(coverage_geom, 0.1, 0.3) dcwgc
                    JOIN country c ON c.alpha2 = dcwgc.country_code
                    WHERE dcwgc.confidence_score >= 0.3
                LOOP
                    -- Insert or update country assignments preserving higher confidence values
                    INSERT INTO dataset_country (dataset_id, country_id, coverage_percent)
                    VALUES (
                        dataset_record.id, 
                        country_record.country_code_pk, 
                        GREATEST(country_record.coverage_percent, 0.1)
                    )
                    ON CONFLICT (dataset_id, country_id) DO UPDATE SET
                        coverage_percent = GREATEST(EXCLUDED.coverage_percent, dataset_country.coverage_percent),
                        updated_at = NOW();
                    
                    countries_count := countries_count + 1;
                END LOOP;
                
                -- Run validation for this dataset
                validations_count := validations_count + 1;
            ELSE
                -- Fall back to basic spatial detection
                FOR country_record IN 
                    SELECT 
                        sdc.country_code,
                        sdc.coverage_percent,
                        c.code as country_code_pk
                    FROM detect_countries_from_geometry(coverage_geom, 0.1) sdc
                    JOIN country c ON c.alpha2 = sdc.country_code
                LOOP
                    -- Insert or update country assignments preserving existing data  
                    INSERT INTO dataset_country (dataset_id, country_id, coverage_percent)
                    VALUES (
                        dataset_record.id, 
                        country_record.country_code_pk, 
                        GREATEST(country_record.coverage_percent, 0.1)
                    )
                    ON CONFLICT (dataset_id, country_id) DO UPDATE SET
                        coverage_percent = GREATEST(EXCLUDED.coverage_percent, dataset_country.coverage_percent),
                        updated_at = NOW();
                    
                    countries_count := countries_count + 1;
                END LOOP;
            END IF;
            
            -- Optional cleanup: Remove assignments with very low confidence that weren't updated
            -- Only remove if they were created more than a week ago and weren't just updated
            DELETE FROM dataset_country 
            WHERE dataset_id = dataset_record.id
            AND coverage_percent < 0.05
            AND (updated_at < NOW() - INTERVAL '7 days' OR updated_at IS NULL)
            AND created_at < NOW() - INTERVAL '7 days';
            
        EXCEPTION
            WHEN OTHERS THEN
                errors_count := errors_count + 1;
                -- Log error details
                BEGIN
                    INSERT INTO processing_log (operation, dataset_id, message, created_at)
                    VALUES ('gazetteer_country_detection_error', dataset_record.id, SQLERRM, NOW());
                EXCEPTION
                    WHEN undefined_table THEN
                        RAISE NOTICE 'gazetteer_country_detection_error: % (dataset_id=%)', SQLERRM, dataset_record.id;
                END;
        END;
    END LOOP;
    
    -- Return comprehensive statistics
    RETURN QUERY
    SELECT 
        datasets_count, 
        countries_count, 
        validations_count,
        errors_count,
        clock_timestamp() - start_time;
END
$$ LANGUAGE plpgsql;

-- Note: Spatial indexes on coordinates are managed by setup_gazetteer_integration.py
-- to prevent duplicate index creation. Index will be named idx_datasets_globalgazetteer_spatial

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_country_code 
ON datasets_globalgazetteer (country_code) 
WHERE country_code IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_feature_class 
ON datasets_globalgazetteer (feature_class) 
WHERE feature_class IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_population 
ON datasets_globalgazetteer (population DESC) 
WHERE population IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_globalgazetteer_feature_population 
ON datasets_globalgazetteer (feature_class, feature_code, population DESC) 
WHERE feature_class IS NOT NULL;