-- Optimized materialized view for dataset-to-major-city relationships using GlobalGazetteer
-- Provides pre-computed relationships for fast location-based dataset discovery

-- Function to create datasets_near_cities with configurable parameters
CREATE OR REPLACE FUNCTION create_datasets_near_cities_with_config(
    max_distance_m INTEGER DEFAULT 100000,  -- 100km radius
    min_population INTEGER DEFAULT 100000   -- Major cities only
)
RETURNS TEXT AS $$
DECLARE
    view_sql TEXT;
    index_sql TEXT;
BEGIN
    -- Build the full materialized view SQL with parameter substitution
    view_sql := format($view_sql$
        CREATE MATERIALIZED VIEW datasets_near_cities AS
        WITH spatial_calculations AS (
            SELECT 
                d.id as dataset_id,
                d.title as dataset_title,
                d.data_source,
                d.data_type,
                d.licensing,
                
                -- City information from GlobalGazetteer
                g.geonameid as city_id,
                COALESCE(g.asciiname, g.name) as city_name,
                g.country_code,
                c.name as country_name,
                g.admin1_code,
                g.admin2_code,
                g.coordinates as city_coordinates,
                COALESCE(g.population, 0) as city_population,
                g.feature_code as city_feature_code,
                
                -- Pre-computed transformed geometries to avoid multiple calls
                ST_Transform(dc.geometry, 3857) as dataset_geom_3857,
                ST_Transform(g.coordinates, 3857) as city_geom_3857,
                ST_Transform(dc.geometry, 4326) as dataset_geom_4326,
                ST_Transform(g.coordinates, 4326) as city_geom_4326,
                
                -- Original geometries for reference
                dc.geometry as dataset_geometry,
                g.coordinates as city_coordinates_orig
                
            FROM dataset d
            JOIN dataset_coverage dc ON d.id = dc.dataset_id
            JOIN datasets_globalgazetteer g ON ST_DWithin(
                ST_Transform(dc.geometry, 3857), 
                ST_Transform(g.coordinates, 3857), 
                %1$s  -- Configurable distance parameter
            )
            LEFT JOIN country c ON g.country_code = c.alpha2
            WHERE dc.geometry IS NOT NULL
            AND g.coordinates IS NOT NULL
            AND g.feature_class = 'P'  -- Populated places only
            AND g.feature_code IN ('PPL', 'PPLA', 'PPLA2', 'PPLA3', 'PPLA4', 'PPLC', 'PPLG', 'PPLR', 'PPLS', 'PPLX')
            AND COALESCE(g.population, 0) >= %2$s  -- Configurable population parameter
            AND ST_IsValid(dc.geometry)
            AND ST_IsValid(g.coordinates)
        ),
        distance_calculations AS (
            SELECT 
                *,
                -- Calculate distance once for reuse throughout the query
                ST_Distance(dataset_geom_3857, city_geom_3857) as distance_m_calc
            FROM spatial_calculations
        )
        SELECT 
            dataset_id,
            dataset_title,
            data_source,
            data_type,
            licensing,
            city_id,
            city_name,
            country_code,
            country_name,
            admin1_code,
            admin2_code,
            city_coordinates,
            city_population,
            city_feature_code,
            
            -- Use pre-calculated distance to avoid repeated ST_Distance calls
            distance_m_calc as distance_m,
            distance_m_calc / 1000.0 as distance_km,
            
            -- Distance band classification using pre-calculated distance
            CASE 
                WHEN distance_m_calc <= 10000 THEN '0-10km'
                WHEN distance_m_calc <= 25000 THEN '10-25km'
                WHEN distance_m_calc <= 50000 THEN '25-50km'
                ELSE '50-100km'
            END as distance_band,
            
            -- Relationship type using pre-calculated distance and normalized SRID geometries
            CASE 
                WHEN ST_Contains(dataset_geom_4326, city_geom_4326) THEN 'CONTAINS'
                WHEN distance_m_calc <= 5000 THEN 'ADJACENT'
                ELSE 'NEARBY'
            END as relationship_type,
            
            -- City importance weighting
            CASE 
                WHEN city_population >= 1000000 THEN 'MAJOR_CITY'
                WHEN city_population >= 500000 THEN 'LARGE_CITY'
                WHEN city_population >= 100000 THEN 'MEDIUM_CITY'
                WHEN city_population >= 50000 THEN 'SMALL_CITY'
                WHEN city_feature_code IN ('PPLC', 'PPLA') THEN 'CAPITAL_CITY'
                ELSE 'TOWN'
            END as city_importance,
            
            -- Regional context
            CASE 
                WHEN city_feature_code = 'PPLC' THEN 'NATIONAL_CAPITAL'
                WHEN city_feature_code = 'PPLA' THEN 'REGIONAL_CAPITAL'
                WHEN city_feature_code = 'PPLA2' THEN 'DISTRICT_CAPITAL'
                WHEN city_feature_code = 'PPL' AND city_population >= 100000 THEN 'MAJOR_POPULATION_CENTER'
                ELSE 'LOCAL_CENTER'
            END as regional_significance,
            
            -- Coverage analysis using pre-computed 3857 geometry
            ST_Area(dataset_geom_3857) / 1000000.0 as dataset_area_sqkm,
            
            -- Urban classification based on city proximity using pre-computed city geometry
            (SELECT COUNT(*)
             FROM datasets_globalgazetteer g2
             WHERE g2.coordinates IS NOT NULL
             AND g2.feature_class = 'P'
             AND COALESCE(g2.population, 0) >= 10000
             AND ST_DWithin(city_geom_3857, ST_Transform(g2.coordinates, 3857), 50000)) as nearby_urban_centers,
            
            -- Metropolitan area analysis using pre-computed city geometry
            CASE 
                WHEN (SELECT COUNT(*)
                      FROM datasets_globalgazetteer g2
                      WHERE g2.coordinates IS NOT NULL
                      AND g2.feature_class = 'P'
                      AND COALESCE(g2.population, 0) >= 50000
                      AND ST_DWithin(city_geom_3857, ST_Transform(g2.coordinates, 3857), 50000)) >= 3 THEN 'METROPOLITAN'
                WHEN (SELECT COUNT(*)
                      FROM datasets_globalgazetteer g2
                      WHERE g2.coordinates IS NOT NULL
                      AND g2.feature_class = 'P'
                      AND COALESCE(g2.population, 0) >= 20000
                      AND ST_DWithin(city_geom_3857, ST_Transform(g2.coordinates, 3857), 25000)) >= 2 THEN 'URBAN'
                ELSE 'SUBURBAN_RURAL'
            END as urban_context,
            
            -- Transportation hub proximity using pre-computed city geometry
            (SELECT COUNT(*)
             FROM datasets_globalgazetteer gh
             WHERE gh.coordinates IS NOT NULL
             AND gh.feature_code IN ('AIRP', 'AIRF', 'PORT', 'PRT')
             AND ST_DWithin(city_geom_3857, ST_Transform(gh.coordinates, 3857), 100000)) as nearby_transport_hubs,
            
            -- Economic importance indicators
            CASE 
                WHEN city_feature_code = 'PPLC' THEN 100
                WHEN city_feature_code = 'PPLA' THEN 80
                WHEN city_population >= 1000000 THEN 90
                WHEN city_population >= 500000 THEN 70
                WHEN city_population >= 100000 THEN 50
                WHEN city_population >= 50000 THEN 30
                ELSE 10
            END as economic_importance_score,
            
            -- Tourism and POI analysis using pre-computed city geometry
            (SELECT COUNT(*)
             FROM datasets_globalgazetteer gpoi
             WHERE gpoi.coordinates IS NOT NULL
             AND gpoi.feature_code IN ('MUS', 'UNIV', 'HSP', 'HTL', 'PAL', 'BLDG')
             AND ST_DWithin(city_geom_3857, ST_Transform(gpoi.coordinates, 3857), 25000)) as nearby_pois,
            
            -- Dataset geometry centroid for reference using original geometry
            ST_Centroid(dataset_geometry) as dataset_centroid,
            
            -- Quality scores using pre-calculated distance and normalized SRID containment
            CASE 
                WHEN ST_Contains(dataset_geom_4326, city_geom_4326) THEN 1.0
                WHEN distance_m_calc <= 10000 THEN 0.9
                WHEN distance_m_calc <= 25000 THEN 0.7
                WHEN distance_m_calc <= 50000 THEN 0.5
                ELSE 0.3
            END as proximity_relevance_score,
            
            -- Creation timestamp for refresh tracking
            CURRENT_TIMESTAMP as computed_at

        FROM distance_calculations;
    $view_sql$, max_distance_m, min_population);
    
    -- Drop existing view if it exists
    DROP MATERIALIZED VIEW IF EXISTS datasets_near_cities CASCADE;
    
    -- Execute the dynamic SQL to create the view
    EXECUTE view_sql;
    
    -- Dynamically create the same indexes with proper DDL
    index_sql := $index_sql$
        -- Unique index for primary key functionality
        CREATE UNIQUE INDEX idx_datasets_near_cities_unique 
        ON datasets_near_cities (dataset_id, city_id);
        
        -- Performance indexes for common queries
        CREATE INDEX idx_datasets_near_cities_dataset_id 
        ON datasets_near_cities (dataset_id);
        
        CREATE INDEX idx_datasets_near_cities_city_name 
        ON datasets_near_cities (city_name);
        
        CREATE INDEX idx_datasets_near_cities_country 
        ON datasets_near_cities (country_code, country_name);
        
        CREATE INDEX idx_datasets_near_cities_distance_band 
        ON datasets_near_cities (distance_band);
        
        CREATE INDEX idx_datasets_near_cities_city_importance 
        ON datasets_near_cities (city_importance);
        
        CREATE INDEX idx_datasets_near_cities_population 
        ON datasets_near_cities (city_population DESC);
        
        CREATE INDEX idx_datasets_near_cities_distance 
        ON datasets_near_cities (distance_km);
        
        CREATE INDEX idx_datasets_near_cities_data_source 
        ON datasets_near_cities (data_source);
        
        CREATE INDEX idx_datasets_near_cities_data_type 
        ON datasets_near_cities (data_type);
        
        CREATE INDEX idx_datasets_near_cities_licensing 
        ON datasets_near_cities (licensing);
        
        CREATE INDEX idx_datasets_near_cities_urban_context 
        ON datasets_near_cities (urban_context);
        
        CREATE INDEX idx_datasets_near_cities_regional_significance 
        ON datasets_near_cities (regional_significance);
        
        CREATE INDEX idx_datasets_near_cities_proximity_score 
        ON datasets_near_cities (proximity_relevance_score DESC);
        
        -- Spatial indexes
        CREATE INDEX idx_datasets_near_cities_city_coords 
        ON datasets_near_cities USING GIST (city_coordinates);
        
        CREATE INDEX idx_datasets_near_cities_dataset_centroid 
        ON datasets_near_cities USING GIST (dataset_centroid);
        
        -- Composite indexes for complex queries
        CREATE INDEX idx_datasets_near_cities_country_distance 
        ON datasets_near_cities (country_code, distance_km);
        
        CREATE INDEX idx_datasets_near_cities_importance_population 
        ON datasets_near_cities (city_importance, city_population DESC);
        
        CREATE INDEX idx_datasets_near_cities_type_licensing 
        ON datasets_near_cities (data_type, licensing);
        
        -- Partial indexes for high-value queries
        CREATE INDEX idx_datasets_near_cities_major_cities 
        ON datasets_near_cities (dataset_id, city_name, distance_km) 
        WHERE city_importance IN ('MAJOR_CITY', 'LARGE_CITY') AND distance_km <= 50;
        
        CREATE INDEX idx_datasets_near_cities_capitals 
        ON datasets_near_cities (dataset_id, city_name, country_name) 
        WHERE regional_significance IN ('NATIONAL_CAPITAL', 'REGIONAL_CAPITAL');
        
        CREATE INDEX idx_datasets_near_cities_contains 
        ON datasets_near_cities (dataset_id, city_name, city_population DESC) 
        WHERE relationship_type = 'CONTAINS';
    $index_sql$;
    
    -- Execute the index creation
    EXECUTE index_sql;
    
    RETURN format('Created datasets_near_cities with distance=%s, min_population=%s', max_distance_m, min_population);
END
$$ LANGUAGE plpgsql;

-- Create the default materialized view using the configurable function
-- Parameters: max_distance_m=100000 (100km), min_population=100000 (major cities only)
-- Note: Indexes are created automatically by the configurable function
DO $$
BEGIN
    -- Create default view with standard parameters
    PERFORM create_datasets_near_cities_with_config(100000, 100000);
END
$$;

-- Materialized view for city-centric analysis
CREATE MATERIALIZED VIEW IF NOT EXISTS cities_with_datasets AS
SELECT 
    city_id,
    city_name,
    country_code,
    country_name,
    city_coordinates,
    city_population,
    city_importance,
    regional_significance,
    urban_context,
    
    -- Dataset aggregations
    COUNT(DISTINCT dataset_id) as total_datasets,
    COUNT(DISTINCT CASE WHEN relationship_type = 'CONTAINS' THEN dataset_id END) as datasets_containing_city,
    COUNT(DISTINCT CASE WHEN distance_km <= 10 THEN dataset_id END) as datasets_within_10km,
    COUNT(DISTINCT CASE WHEN distance_km <= 25 THEN dataset_id END) as datasets_within_25km,
    COUNT(DISTINCT CASE WHEN distance_km <= 50 THEN dataset_id END) as datasets_within_50km,
    
    -- Data type analysis
    COUNT(DISTINCT CASE WHEN data_type = 'raster' THEN dataset_id END) as raster_datasets,
    COUNT(DISTINCT CASE WHEN data_type = 'vector' THEN dataset_id END) as vector_datasets,
    COUNT(DISTINCT CASE WHEN data_type = 'tabular' THEN dataset_id END) as tabular_datasets,
    
    -- Licensing analysis
    COUNT(DISTINCT CASE WHEN licensing = 'open' THEN dataset_id END) as open_datasets,
    COUNT(DISTINCT CASE WHEN licensing = 'commercial' THEN dataset_id END) as commercial_datasets,
    COUNT(DISTINCT CASE WHEN licensing = 'restricted' THEN dataset_id END) as restricted_datasets,
    
    -- Data source diversity
    COUNT(DISTINCT data_source) as unique_data_sources,
    
    -- Proximity scores
    AVG(proximity_relevance_score) as avg_proximity_relevance,
    MAX(proximity_relevance_score) as max_proximity_relevance,
    
    -- Geographic context
    AVG(dataset_area_sqkm) as avg_dataset_area_sqkm,
    MAX(dataset_area_sqkm) as max_dataset_area_sqkm,
    
    -- Transportation and infrastructure
    AVG(nearby_transport_hubs) as avg_nearby_transport_hubs,
    AVG(nearby_pois) as avg_nearby_pois,
    
    -- Economic indicators
    economic_importance_score,
    
    -- Update tracking
    MAX(computed_at) as last_computed
    
FROM datasets_near_cities
GROUP BY city_id, city_name, country_code, country_name, city_coordinates, 
         city_population, city_importance, regional_significance, urban_context, economic_importance_score;

-- Indexes for city-centric view
CREATE UNIQUE INDEX IF NOT EXISTS idx_cities_with_datasets_city_id 
ON cities_with_datasets (city_id);

CREATE INDEX IF NOT EXISTS idx_cities_with_datasets_city_name 
ON cities_with_datasets (city_name);

CREATE INDEX IF NOT EXISTS idx_cities_with_datasets_country 
ON cities_with_datasets (country_code, country_name);

CREATE INDEX IF NOT EXISTS idx_cities_with_datasets_total_datasets 
ON cities_with_datasets (total_datasets DESC);

CREATE INDEX IF NOT EXISTS idx_cities_with_datasets_population 
ON cities_with_datasets (city_population DESC);

CREATE INDEX IF NOT EXISTS idx_cities_with_datasets_importance 
ON cities_with_datasets (city_importance, economic_importance_score DESC);

-- Partitioning strategy for large deployments (commented for reference)
-- CREATE TABLE datasets_near_cities_partitioned (LIKE datasets_near_cities) PARTITION BY HASH (dataset_id);
-- CREATE TABLE datasets_near_cities_part_0 PARTITION OF datasets_near_cities_partitioned FOR VALUES WITH (modulus 4, remainder 0);
-- CREATE TABLE datasets_near_cities_part_1 PARTITION OF datasets_near_cities_partitioned FOR VALUES WITH (modulus 4, remainder 1);
-- CREATE TABLE datasets_near_cities_part_2 PARTITION OF datasets_near_cities_partitioned FOR VALUES WITH (modulus 4, remainder 2);
-- CREATE TABLE datasets_near_cities_part_3 PARTITION OF datasets_near_cities_partitioned FOR VALUES WITH (modulus 4, remainder 3);

-- Function to refresh materialized views with dependency handling
-- Works for any chosen configuration of datasets_near_cities materialized view
-- Parameters:
--   concurrent_refresh: Use REFRESH MATERIALIZED VIEW CONCURRENTLY (requires UNIQUE index)
CREATE OR REPLACE FUNCTION refresh_datasets_near_cities_views(
    concurrent_refresh BOOLEAN DEFAULT false
) 
RETURNS TABLE(
    view_name TEXT,
    refresh_start_time TIMESTAMP,
    refresh_duration INTERVAL,
    rows_affected BIGINT,
    refresh_status TEXT
) AS $$
DECLARE
    view_names TEXT[] := ARRAY['datasets_near_cities', 'cities_with_datasets'];
    view_name_item TEXT;
    start_time TIMESTAMP;
    rows_count BIGINT;
    refresh_command TEXT;
BEGIN
    FOREACH view_name_item IN ARRAY view_names
    LOOP
        start_time := clock_timestamp();
        
        BEGIN
            IF concurrent_refresh THEN
                refresh_command := 'REFRESH MATERIALIZED VIEW CONCURRENTLY ' || view_name_item;
            ELSE
                refresh_command := 'REFRESH MATERIALIZED VIEW ' || view_name_item;
            END IF;
            
            EXECUTE refresh_command;
            
            -- Get row count
            EXECUTE 'SELECT COUNT(*) FROM ' || view_name_item INTO rows_count;
            
            RETURN QUERY SELECT 
                view_name_item, 
                start_time, 
                clock_timestamp() - start_time,
                rows_count,
                'SUCCESS'::TEXT;
                
        EXCEPTION 
            WHEN OTHERS THEN
                RETURN QUERY SELECT 
                    view_name_item, 
                    start_time, 
                    clock_timestamp() - start_time,
                    0::BIGINT,
                    'ERROR: ' || SQLERRM;
        END;
    END LOOP;
END
$$ LANGUAGE plpgsql;

-- Function to get view statistics and freshness
CREATE OR REPLACE FUNCTION get_datasets_near_cities_stats()
RETURNS TABLE(
    view_name TEXT,
    row_count BIGINT,
    size_bytes BIGINT,
    size_pretty TEXT,
    last_refresh_estimate TIMESTAMP,
    data_freshness_hours DOUBLE PRECISION
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'datasets_near_cities'::TEXT,
        (SELECT COUNT(*) FROM datasets_near_cities),
        pg_total_relation_size('datasets_near_cities'),
        pg_size_pretty(pg_total_relation_size('datasets_near_cities')),
        (SELECT MAX(computed_at) FROM datasets_near_cities),
        EXTRACT(EPOCH FROM (NOW() - (SELECT MAX(computed_at) FROM datasets_near_cities))) / 3600.0
    UNION ALL
    SELECT 
        'cities_with_datasets'::TEXT,
        (SELECT COUNT(*) FROM cities_with_datasets),
        pg_total_relation_size('cities_with_datasets'),
        pg_size_pretty(pg_total_relation_size('cities_with_datasets')),
        (SELECT MAX(last_computed) FROM cities_with_datasets),
        EXTRACT(EPOCH FROM (NOW() - (SELECT MAX(last_computed) FROM cities_with_datasets))) / 3600.0;
END
$$ LANGUAGE plpgsql;

-- Function for intelligent refresh based on data changes
CREATE OR REPLACE FUNCTION smart_refresh_datasets_near_cities(
    max_staleness_hours DOUBLE PRECISION DEFAULT 24.0,
    force_refresh BOOLEAN DEFAULT false
) 
RETURNS TABLE(
    refresh_needed BOOLEAN,
    refresh_reason TEXT,
    last_refresh TIMESTAMP,
    staleness_hours DOUBLE PRECISION,
    refresh_performed BOOLEAN
) AS $$
DECLARE
    last_refresh_time TIMESTAMP;
    current_staleness DOUBLE PRECISION;
    needs_refresh BOOLEAN := false;
    refresh_reason TEXT := '';
BEGIN
    -- Check current freshness
    SELECT MAX(computed_at), EXTRACT(EPOCH FROM (NOW() - MAX(computed_at))) / 3600.0
    INTO last_refresh_time, current_staleness
    FROM datasets_near_cities;
    
    -- Determine if refresh is needed
    IF force_refresh THEN
        needs_refresh := true;
        refresh_reason := 'Force refresh requested';
    ELSIF last_refresh_time IS NULL THEN
        needs_refresh := true;
        refresh_reason := 'View never populated';
    ELSIF current_staleness > max_staleness_hours THEN
        needs_refresh := true;
        refresh_reason := 'Data staleness exceeds threshold';
    END IF;
    
    -- Perform refresh if needed
    IF needs_refresh THEN
        PERFORM refresh_datasets_near_cities_views(true);
        
        RETURN QUERY SELECT 
            true as refresh_needed,
            refresh_reason,
            last_refresh_time,
            current_staleness,
            true as refresh_performed;
    ELSE
        RETURN QUERY SELECT 
            false as refresh_needed,
            'Data is fresh' as refresh_reason,
            last_refresh_time,
            current_staleness,
            false as refresh_performed;
    END IF;
END
$$ LANGUAGE plpgsql;

-- Monitoring view for performance tracking
CREATE OR REPLACE VIEW datasets_near_cities_monitoring AS
SELECT 
    'View Performance' as metric_category,
    jsonb_build_object(
        'total_relationships', (SELECT COUNT(*) FROM datasets_near_cities),
        'unique_datasets', (SELECT COUNT(DISTINCT dataset_id) FROM datasets_near_cities),
        'unique_cities', (SELECT COUNT(DISTINCT city_id) FROM datasets_near_cities),
        'avg_relationships_per_dataset', (
            SELECT ROUND(AVG(relationship_count), 2)
            FROM (
                SELECT COUNT(*) as relationship_count 
                FROM datasets_near_cities 
                GROUP BY dataset_id
            ) rc
        ),
        'distance_distribution', (
            SELECT jsonb_object_agg(distance_band, count)
            FROM (
                SELECT distance_band, COUNT(*) as count
                FROM datasets_near_cities
                GROUP BY distance_band
                ORDER BY distance_band
            ) dd
        ),
        'city_importance_distribution', (
            SELECT jsonb_object_agg(city_importance, count)
            FROM (
                SELECT city_importance, COUNT(*) as count
                FROM datasets_near_cities
                GROUP BY city_importance
                ORDER BY count DESC
            ) ci
        ),
        'data_freshness', (
            SELECT jsonb_build_object(
                'last_refresh', MAX(computed_at),
                'hours_since_refresh', ROUND(EXTRACT(EPOCH FROM (NOW() - MAX(computed_at))) / 3600.0, 2)
            )
            FROM datasets_near_cities
        )
    ) as performance_metrics;

-- Create summary statistics table for monitoring
CREATE TABLE IF NOT EXISTS datasets_near_cities_stats_history (
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_relationships BIGINT,
    unique_datasets INTEGER,
    unique_cities INTEGER,
    avg_distance_km DOUBLE PRECISION,
    refresh_duration_seconds DOUBLE PRECISION,
    PRIMARY KEY (recorded_at)
);

-- Function to record performance statistics
CREATE OR REPLACE FUNCTION record_datasets_near_cities_stats()
RETURNS VOID AS $$
BEGIN
    INSERT INTO datasets_near_cities_stats_history (
        total_relationships,
        unique_datasets,
        unique_cities,
        avg_distance_km
    )
    SELECT 
        COUNT(*),
        COUNT(DISTINCT dataset_id),
        COUNT(DISTINCT city_id),
        AVG(distance_km)
    FROM datasets_near_cities;
END
$$ LANGUAGE plpgsql;