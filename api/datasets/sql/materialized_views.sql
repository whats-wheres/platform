-- Materialized views for optimising expensive spatial and aggregation queries
-- These views provide pre-computed results for common queries used in the application

-- Materialized view for dataset spatial coverage with country information
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_spatial_summary AS
SELECT 
    d.id as dataset_id,
    d.title,
    d.data_source,
    d.created_at,
    dc.geometry,
    ST_Area(geography(dc.geometry)) / 1000000.0 as area_sqkm,
    ST_Centroid(dc.geometry) as centroid,
    ST_Envelope(dc.geometry) as bbox,
    ARRAY_AGG(DISTINCT c.alpha2 ORDER BY c.alpha2) as country_codes,
    ARRAY_AGG(DISTINCT c.name ORDER BY c.name) as country_names,
    COUNT(DISTINCT dco.country_id) as country_count,
    MAX(dco.coverage_percent) as max_coverage_percent,
    AVG(dco.coverage_percent) as avg_coverage_percent,
    SUM(dco.coverage_percent) as total_coverage_percent
FROM dataset d
LEFT JOIN dataset_coverage dc ON d.id = dc.dataset_id
LEFT JOIN dataset_country dco ON d.id = dco.dataset_id
LEFT JOIN country c ON dco.country_id = c.code
WHERE dc.geometry IS NOT NULL
GROUP BY d.id, d.title, d.data_source, d.created_at, dc.geometry;

-- Create indexes on materialized view
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_spatial_summary_id ON dataset_spatial_summary (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_geometry ON dataset_spatial_summary USING GIST (geometry);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_bbox ON dataset_spatial_summary USING GIST (bbox);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_centroid ON dataset_spatial_summary USING GIST (centroid);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_area ON dataset_spatial_summary (area_sqkm);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_country_count ON dataset_spatial_summary (country_count);
CREATE INDEX IF NOT EXISTS idx_dataset_spatial_summary_data_source ON dataset_spatial_summary (data_source);

-- Materialized view for classification aggregations
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_classification_summary AS
SELECT 
    d.id as dataset_id,
    d.title,
    d.data_source,
    d.licensing,
    COUNT(DISTINCT dc.classification_id) as total_classifications,
    
    -- Topic category aggregations
    COUNT(DISTINCT CASE WHEN c.scheme = 'iso19115' THEN dc.classification_id END) as topic_category_count,
    ARRAY_AGG(DISTINCT c.label ORDER BY c.label) 
        FILTER (WHERE c.scheme = 'iso19115') as topic_categories,
    ARRAY_AGG(DISTINCT c.code ORDER BY c.code) 
        FILTER (WHERE c.scheme = 'iso19115') as topic_category_codes,
        
    -- INSPIRE theme aggregations
    COUNT(DISTINCT CASE WHEN c.scheme = 'inspire' THEN dc.classification_id END) as inspire_theme_count,
    ARRAY_AGG(DISTINCT c.label ORDER BY c.label) 
        FILTER (WHERE c.scheme = 'inspire') as inspire_themes,
    ARRAY_AGG(DISTINCT c.code ORDER BY c.code) 
        FILTER (WHERE c.scheme = 'inspire') as inspire_theme_codes,
        
    -- Semantic theme aggregations
    COUNT(DISTINCT CASE WHEN c.scheme = 'theme' THEN dc.classification_id END) as semantic_theme_count,
    ARRAY_AGG(DISTINCT c.label ORDER BY c.label) 
        FILTER (WHERE c.scheme = 'theme') as semantic_themes,
        
    -- Keyword tag aggregations
    COUNT(DISTINCT CASE WHEN c.scheme = 'tag' THEN dc.classification_id END) as keyword_tag_count,
    ARRAY_AGG(DISTINCT c.label ORDER BY c.label) 
        FILTER (WHERE c.scheme = 'tag') as keyword_tags,
        
    -- Confidence metrics
    AVG(dc.confidence) as avg_confidence,
    MIN(dc.confidence) as min_confidence,
    MAX(dc.confidence) as max_confidence,
    
    -- High confidence classifications only
    COUNT(DISTINCT CASE WHEN dc.confidence >= 0.8 THEN dc.classification_id END) as high_confidence_count,
    ARRAY_AGG(DISTINCT c.label ORDER BY c.label) 
        FILTER (WHERE dc.confidence >= 0.8) as high_confidence_classifications
        
FROM dataset d
LEFT JOIN dataset_classification dc ON d.id = dc.dataset_id
LEFT JOIN classification c ON dc.classification_id = c.id
GROUP BY d.id, d.title, d.data_source, d.licensing;

-- Create indexes on classification summary view
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_classification_summary_id ON dataset_classification_summary (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_data_source ON dataset_classification_summary (data_source);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_licensing ON dataset_classification_summary (licensing);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_total_count ON dataset_classification_summary (total_classifications);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_topic_count ON dataset_classification_summary (topic_category_count);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_inspire_count ON dataset_classification_summary (inspire_theme_count);
CREATE INDEX IF NOT EXISTS idx_dataset_classification_summary_avg_confidence ON dataset_classification_summary (avg_confidence);

-- Materialized view for endpoint statistics and health monitoring
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_endpoint_health AS
SELECT 
    d.id as dataset_id,
    d.title,
    d.data_source,
    COUNT(de.id) as total_endpoints,
    COUNT(CASE WHEN de.method = 'wms' THEN 1 END) as wms_count,
    COUNT(CASE WHEN de.method = 'wfs' THEN 1 END) as wfs_count,
    COUNT(CASE WHEN de.method = 'wcs' THEN 1 END) as wcs_count,
    COUNT(CASE WHEN de.method = 'api' THEN 1 END) as api_count,
    COUNT(CASE WHEN de.method = 'download' THEN 1 END) as download_count,
    COUNT(CASE WHEN de.method = 'ftp' THEN 1 END) as ftp_count,
    
    -- Primary endpoint information
    COUNT(CASE WHEN de.is_primary = true THEN 1 END) as primary_endpoints,
    COUNT(CASE WHEN de.is_primary = false THEN 1 END) as secondary_endpoints,
    CASE 
        WHEN COUNT(de.id) > 0 
        THEN COUNT(CASE WHEN de.is_primary = true THEN 1 END)::DOUBLE PRECISION / COUNT(de.id) * 100
        ELSE 0 
    END as primary_endpoint_percent,
    
    -- Format information
    (SELECT COUNT(DISTINCT f.format) 
     FROM dataset_endpoint de2 
     LEFT JOIN LATERAL unnest(de2.formats_available) f(format) ON true 
     WHERE de2.dataset_id = d.id) as unique_formats,
    
    -- URLs for reference
    ARRAY_AGG(DISTINCT de.url ORDER BY de.url) FILTER (WHERE de.url IS NOT NULL) as endpoint_urls,
    ARRAY_AGG(DISTINCT de.method ORDER BY de.method) as endpoint_methods
    
FROM dataset d
LEFT JOIN dataset_endpoint de ON d.id = de.dataset_id
GROUP BY d.id, d.title, d.data_source;

-- Create indexes on endpoint health view
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_endpoint_health_id ON dataset_endpoint_health (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_endpoint_health_data_source ON dataset_endpoint_health (data_source);
CREATE INDEX IF NOT EXISTS idx_dataset_endpoint_health_total_endpoints ON dataset_endpoint_health (total_endpoints);
CREATE INDEX IF NOT EXISTS idx_dataset_endpoint_health_primary_percent ON dataset_endpoint_health (primary_endpoint_percent);
CREATE INDEX IF NOT EXISTS idx_dataset_endpoint_health_primary_endpoints ON dataset_endpoint_health (primary_endpoints);

-- Materialized view for usage analytics and trends
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_usage_analytics AS
SELECT 
    d.id as dataset_id,
    d.title,
    d.data_source,
    d.created_at,
    
    -- Usage statistics from the usage table (one-to-one relationship)
    COALESCE(du.download_count, 0) as total_downloads,
    COALESCE(du.view_count, 0) as total_views,
    COALESCE(du.api_call_count, 0) as total_api_requests,
    
    -- Last access information
    du.last_accessed,
    
    -- Combined usage score
    COALESCE(du.download_count, 0) + COALESCE(du.view_count, 0) + COALESCE(du.api_call_count, 0) as total_usage_score,
    
    -- Activity indicator based on last access
    CASE 
        WHEN du.last_accessed >= CURRENT_DATE - INTERVAL '30 days' THEN 'active'
        WHEN du.last_accessed >= CURRENT_DATE - INTERVAL '90 days' THEN 'moderate'
        WHEN du.last_accessed IS NOT NULL THEN 'inactive'
        ELSE 'no_usage'
    END as activity_level
    
FROM dataset d
LEFT JOIN dataset_usage du ON d.id = du.dataset_id;

-- Create indexes on usage analytics view
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_usage_analytics_id ON dataset_usage_analytics (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_usage_analytics_data_source ON dataset_usage_analytics (data_source);
CREATE INDEX IF NOT EXISTS idx_dataset_usage_analytics_total_downloads ON dataset_usage_analytics (total_downloads DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_usage_analytics_last_accessed ON dataset_usage_analytics (last_accessed DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_usage_analytics_activity_level ON dataset_usage_analytics (activity_level);
CREATE INDEX IF NOT EXISTS idx_dataset_usage_analytics_total_usage_score ON dataset_usage_analytics (total_usage_score DESC);

-- Comprehensive dataset overview combining all materialized views
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_comprehensive_overview AS
SELECT 
    d.id as dataset_id,
    d.title,
    d.description,
    d.data_source,
    d.data_type,
    d.licensing,
    d.created_at,
    d.updated_at,
    
    -- Spatial information
    COALESCE(dss.area_sqkm, 0) as area_sqkm,
    dss.country_codes,
    dss.country_names,
    COALESCE(dss.country_count, 0) as country_count,
    dss.max_coverage_percent,
    dss.centroid,
    dss.bbox,
    
    -- Classification information
    COALESCE(dcs.total_classifications, 0) as total_classifications,
    dcs.topic_categories,
    dcs.inspire_themes,
    dcs.semantic_themes,
    dcs.keyword_tags,
    COALESCE(dcs.avg_confidence, 0) as avg_classification_confidence,
    
    -- Endpoint information
    COALESCE(deh.total_endpoints, 0) as total_endpoints,
    COALESCE(deh.primary_endpoints, 0) as primary_endpoints,
    COALESCE(deh.primary_endpoint_percent, 0) as primary_endpoint_percent,
    deh.endpoint_methods,
    COALESCE(deh.unique_formats, 0) as unique_formats,
    
    -- Usage information
    COALESCE(dua.total_downloads, 0) as total_downloads,
    COALESCE(dua.total_views, 0) as total_views,
    COALESCE(dua.total_api_requests, 0) as total_api_requests,
    dua.last_accessed,
    COALESCE(dua.total_usage_score, 0) as total_usage_score,
    dua.activity_level,
    
    -- Dataset completeness score (0-100)
    (
        -- Basic information (20 points)
        CASE WHEN d.title IS NOT NULL AND LENGTH(TRIM(d.title)) > 0 THEN 5 ELSE 0 END +
        CASE WHEN d.description IS NOT NULL AND LENGTH(TRIM(d.description)) > 20 THEN 5 ELSE 0 END +
        CASE WHEN d.data_source IS NOT NULL THEN 5 ELSE 0 END +
        CASE WHEN d.data_type IS NOT NULL THEN 5 ELSE 0 END +
        
        -- Spatial coverage (25 points)
        CASE WHEN dss.geometry IS NOT NULL THEN 15 ELSE 0 END +
        CASE WHEN COALESCE(dss.country_count, 0) > 0 THEN 10 ELSE 0 END +
        
        -- Classifications (25 points)
        CASE WHEN COALESCE(dcs.topic_category_count, 0) > 0 THEN 10 ELSE 0 END +
        CASE WHEN COALESCE(dcs.inspire_theme_count, 0) > 0 THEN 10 ELSE 0 END +
        CASE WHEN COALESCE(dcs.semantic_theme_count, 0) > 0 THEN 5 ELSE 0 END +
        
        -- Endpoints (20 points)
        CASE WHEN COALESCE(deh.primary_endpoints, 0) > 0 THEN 15 ELSE 0 END +
        CASE WHEN COALESCE(deh.unique_formats, 0) >= 2 THEN 5 ELSE 0 END +
        
        -- Usage activity (10 points)
        CASE WHEN COALESCE(dua.total_usage_score, 0) > 0 THEN 5 ELSE 0 END +
        CASE WHEN dua.last_accessed >= CURRENT_DATE - INTERVAL '90 days' THEN 5 ELSE 0 END
    ) as completeness_score
    
FROM dataset d
LEFT JOIN dataset_spatial_summary dss ON d.id = dss.dataset_id
LEFT JOIN dataset_classification_summary dcs ON d.id = dcs.dataset_id
LEFT JOIN dataset_endpoint_health deh ON d.id = deh.dataset_id
LEFT JOIN dataset_usage_analytics dua ON d.id = dua.dataset_id;

-- Create indexes on comprehensive overview
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_id ON dataset_comprehensive_overview (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_data_source ON dataset_comprehensive_overview (data_source);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_completeness ON dataset_comprehensive_overview (completeness_score DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_area ON dataset_comprehensive_overview (area_sqkm DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_downloads ON dataset_comprehensive_overview (total_downloads DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_updated ON dataset_comprehensive_overview (updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_comprehensive_overview_country_count ON dataset_comprehensive_overview (country_count DESC);

-- Enhanced materialized view for datasets near major cities with multi-distance analysis
-- Leverages GlobalGazetteer for comprehensive city relationship mapping
CREATE MATERIALIZED VIEW IF NOT EXISTS dataset_near_cities AS
WITH city_importance AS (
    -- Calculate city importance weighting based on population and administrative level
    SELECT 
        id,
        name,
        country_code,
        admin1_code,
        admin2_code,
        coordinates,
        population,
        feature_class,
        feature_code,
        -- City importance score (0-100)
        CASE 
            -- Major metropolitan areas (>5M population)
            WHEN population >= 5000000 THEN 100
            -- Large cities (1M-5M population)
            WHEN population >= 1000000 THEN 85
            -- Medium cities (500K-1M population)  
            WHEN population >= 500000 THEN 70
            -- Small cities (100K-500K population)
            WHEN population >= 100000 THEN 55
            -- Administrative capitals (even if smaller)
            WHEN feature_code IN ('PPLC', 'PPLA', 'PPLA2') THEN 
                GREATEST(40, LEAST(60, (population / 10000)::INTEGER))
            -- Default for other populated places
            ELSE GREATEST(25, LEAST(40, (population / 5000)::INTEGER))
        END as importance_score,
        -- Urban classification
        CASE
            WHEN population >= 1000000 THEN 'metropolitan'
            WHEN population >= 500000 THEN 'major_city'
            WHEN population >= 100000 THEN 'city'
            WHEN feature_code IN ('PPLC', 'PPLA', 'PPLA2') THEN 'administrative_centre'
            ELSE 'town'
        END as urban_classification
    FROM datasets_globalgazetteer
    WHERE feature_class = 'P'  -- Populated places
    AND population >= 50000    -- Minimum threshold for inclusion
    AND coordinates IS NOT NULL
),
multi_distance_analysis AS (
    -- Calculate relationships at multiple distance thresholds
    SELECT 
        dss.dataset_id,
        dss.title,
        dss.data_source,
        dss.area_sqkm,
        dss.country_codes,
        ci.id as city_id,
        ci.name as city_name,
        ci.country_code,
        ci.admin1_code,
        ci.admin2_code,
        ci.population,
        ci.importance_score,
        ci.urban_classification,
        ci.feature_code,
        ST_Distance(geography(dss.centroid), geography(ci.coordinates)) / 1000.0 as distance_km,
        dss.centroid as dataset_centroid,
        ci.coordinates as city_coordinates,
        -- Multi-distance boolean flags
        ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 10000) as within_10km,
        ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 25000) as within_25km,
        ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 50000) as within_50km,
        ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 100000) as within_100km,
        -- Relationship strength based on distance and importance
        CASE 
            WHEN ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 10000) THEN 
                ci.importance_score * 1.0
            WHEN ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 25000) THEN 
                ci.importance_score * 0.8
            WHEN ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 50000) THEN 
                ci.importance_score * 0.6
            WHEN ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 100000) THEN 
                ci.importance_score * 0.4
            ELSE 0
        END as relationship_strength,
        -- Administrative relationship indicator
        CASE 
            WHEN ci.country_code = ANY(dss.country_codes) THEN 'same_country'
            WHEN ST_DWithin(geography(dss.centroid), geography(ci.coordinates), 50000) THEN 'cross_border_near'
            ELSE 'cross_border_far'
        END as administrative_relationship
    FROM dataset_spatial_summary dss
    CROSS JOIN city_importance ci
    WHERE ST_DWithin(
        geography(dss.centroid), 
        geography(ci.coordinates), 
        100000  -- Maximum 100km radius for analysis
    )
    AND dss.centroid IS NOT NULL
),
ranked_relationships AS (
    -- Rank cities by relationship strength for each dataset
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY dataset_id 
            ORDER BY relationship_strength DESC, distance_km ASC
        ) as city_rank,
        -- Calculate percentile rank for relationship strength
        PERCENT_RANK() OVER (
            PARTITION BY dataset_id 
            ORDER BY relationship_strength
        ) as relationship_percentile
    FROM multi_distance_analysis
    WHERE relationship_strength > 0
)
SELECT 
    dataset_id,
    title,
    data_source,
    area_sqkm,
    country_codes,
    city_id,
    city_name,
    country_code,
    admin1_code,
    admin2_code,
    population,
    importance_score,
    urban_classification,
    feature_code,
    distance_km,
    within_10km,
    within_25km,
    within_50km,
    within_100km,
    relationship_strength,
    administrative_relationship,
    city_rank,
    relationship_percentile,
    dataset_centroid,
    city_coordinates,
    -- Contextual indicators
    CASE 
        WHEN city_rank <= 3 THEN 'primary_city'
        WHEN city_rank <= 10 THEN 'secondary_city'
        ELSE 'peripheral_city'
    END as city_context,
    -- Regional classification
    CASE 
        WHEN within_10km THEN 'urban_core'
        WHEN within_25km THEN 'urban_area'
        WHEN within_50km THEN 'metropolitan_area'
        ELSE 'regional_influence'
    END as regional_context
FROM ranked_relationships
WHERE city_rank <= 20  -- Limit to top 20 most relevant cities per dataset
ORDER BY dataset_id, relationship_strength DESC;

-- Enhanced indexes for optimized dataset_near_cities view performance
CREATE UNIQUE INDEX IF NOT EXISTS idx_dataset_near_cities_unique 
ON dataset_near_cities (dataset_id, city_id);

-- Primary access patterns
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_dataset_id 
ON dataset_near_cities (dataset_id);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_city_id 
ON dataset_near_cities (city_id);

-- Distance and relationship analysis indexes
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_distance 
ON dataset_near_cities (distance_km);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_relationship_strength 
ON dataset_near_cities (relationship_strength DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_city_rank 
ON dataset_near_cities (city_rank);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_importance 
ON dataset_near_cities (importance_score DESC);

-- Multi-distance filtering indexes
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_within_10km 
ON dataset_near_cities (within_10km) WHERE within_10km = true;
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_within_25km 
ON dataset_near_cities (within_25km) WHERE within_25km = true;
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_within_50km 
ON dataset_near_cities (within_50km) WHERE within_50km = true;
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_within_100km 
ON dataset_near_cities (within_100km) WHERE within_100km = true;

-- Classification and context indexes
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_urban_classification 
ON dataset_near_cities (urban_classification);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_city_context 
ON dataset_near_cities (city_context);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_regional_context 
ON dataset_near_cities (regional_context);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_admin_relationship 
ON dataset_near_cities (administrative_relationship);

-- Geographic and administrative filtering
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_country 
ON dataset_near_cities (country_code);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_admin1 
ON dataset_near_cities (admin1_code);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_population 
ON dataset_near_cities (population DESC);

-- Spatial indexes for geographic operations
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_geometry 
ON dataset_near_cities USING GIST (dataset_centroid);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_city_coords 
ON dataset_near_cities USING GIST (city_coordinates);

-- Composite indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_dataset_rank 
ON dataset_near_cities (dataset_id, city_rank);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_dataset_distance 
ON dataset_near_cities (dataset_id, distance_km);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_dataset_strength 
ON dataset_near_cities (dataset_id, relationship_strength DESC);
CREATE INDEX IF NOT EXISTS idx_dataset_near_cities_city_importance 
ON dataset_near_cities (city_id, importance_score DESC);

-- View for monitoring materialized view freshness
CREATE OR REPLACE VIEW materialized_view_status AS
SELECT 
    schemaname,
    matviewname as view_name,
    hasindexes,
    ispopulated,
    -- Estimate staleness (this is approximate)
    CASE 
        WHEN matviewname = 'dataset_spatial_summary' THEN
            EXTRACT(EPOCH FROM (NOW() - (
                SELECT MAX(d.updated_at)
                FROM dataset d
                LEFT JOIN dataset_coverage dc ON d.id = dc.dataset_id
                WHERE dc.geometry IS NOT NULL
            ))) / 3600
        WHEN matviewname = 'dataset_classification_summary' THEN
            EXTRACT(EPOCH FROM (NOW() - (
                SELECT MAX(d.updated_at)
                FROM dataset d
                JOIN dataset_classification dc ON d.id = dc.dataset_id
            ))) / 3600
        ELSE NULL
    END as estimated_staleness_hours,
    
    -- Size information
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||matviewname)) as size
FROM pg_matviews 
WHERE schemaname = 'public' 
AND matviewname IN (
    'dataset_spatial_summary',
    'dataset_classification_summary', 
    'dataset_endpoint_health',
    'dataset_usage_analytics',
    'dataset_near_cities',
    'dataset_comprehensive_overview'
)
ORDER BY matviewname;

-- Function to refresh all materialized views in dependency order
CREATE OR REPLACE FUNCTION refresh_all_materialized_views(concurrent_refresh BOOLEAN DEFAULT false) 
RETURNS TABLE(
    view_name TEXT,
    refresh_start_time TIMESTAMP,
    refresh_duration INTERVAL,
    refresh_status TEXT
) AS $$
DECLARE
    view_names TEXT[] := ARRAY[
        'dataset_spatial_summary',
        'dataset_classification_summary',
        'dataset_endpoint_health', 
        'dataset_usage_analytics',
        'dataset_near_cities',
        'dataset_comprehensive_overview'
    ];
    view_name_item TEXT;
    start_time TIMESTAMP;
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
            
            RETURN QUERY SELECT 
                view_name_item, 
                start_time, 
                clock_timestamp() - start_time,
                'SUCCESS'::TEXT;
                
        EXCEPTION 
            WHEN OTHERS THEN
                RETURN QUERY SELECT 
                    view_name_item, 
                    start_time, 
                    clock_timestamp() - start_time,
                    'ERROR: ' || SQLERRM;
        END;
    END LOOP;
END
$$ LANGUAGE plpgsql;

-- Function to get materialized view statistics with enhanced city analytics
CREATE OR REPLACE FUNCTION get_materialized_view_stats()
RETURNS TABLE(
    view_name TEXT,
    row_count BIGINT,
    size_bytes BIGINT,
    size_pretty TEXT,
    last_refresh_estimate TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'dataset_spatial_summary'::TEXT,
        (SELECT COUNT(*) FROM dataset_spatial_summary),
        pg_total_relation_size('dataset_spatial_summary'),
        pg_size_pretty(pg_total_relation_size('dataset_spatial_summary')),
        'Based on dataset/coverage updates'::TEXT
    UNION ALL
    SELECT 
        'dataset_classification_summary'::TEXT,
        (SELECT COUNT(*) FROM dataset_classification_summary),
        pg_total_relation_size('dataset_classification_summary'),
        pg_size_pretty(pg_total_relation_size('dataset_classification_summary')),
        'Based on classification updates'::TEXT
    UNION ALL
    SELECT 
        'dataset_endpoint_health'::TEXT,
        (SELECT COUNT(*) FROM dataset_endpoint_health),
        pg_total_relation_size('dataset_endpoint_health'),
        pg_size_pretty(pg_total_relation_size('dataset_endpoint_health')),
        'Based on endpoint updates'::TEXT
    UNION ALL
    SELECT 
        'dataset_usage_analytics'::TEXT,
        (SELECT COUNT(*) FROM dataset_usage_analytics),
        pg_total_relation_size('dataset_usage_analytics'),
        pg_size_pretty(pg_total_relation_size('dataset_usage_analytics')),
        'Based on usage data updates'::TEXT
    UNION ALL
    SELECT 
        'dataset_near_cities'::TEXT,
        (SELECT COUNT(*) FROM dataset_near_cities),
        pg_total_relation_size('dataset_near_cities'),
        pg_size_pretty(pg_total_relation_size('dataset_near_cities')),
        'Based on spatial summary and GlobalGazetteer updates'::TEXT
    UNION ALL
    SELECT 
        'dataset_comprehensive_overview'::TEXT,
        (SELECT COUNT(*) FROM dataset_comprehensive_overview),
        pg_total_relation_size('dataset_comprehensive_overview'),
        pg_size_pretty(pg_total_relation_size('dataset_comprehensive_overview')),
        'Based on all source table updates'::TEXT;
END
$$ LANGUAGE plpgsql;

-- Function for intelligent refresh strategy for dataset_near_cities
CREATE OR REPLACE FUNCTION should_refresh_dataset_near_cities()
RETURNS BOOLEAN AS $$
DECLARE
    last_spatial_update TIMESTAMP;
    last_gazetteer_update TIMESTAMP;
    view_record_count BIGINT;
    expected_record_count BIGINT;
BEGIN
    -- Get last update times from source tables
    SELECT MAX(updated_at) INTO last_spatial_update
    FROM dataset d
    JOIN dataset_coverage dc ON d.id = dc.dataset_id
    WHERE dc.geometry IS NOT NULL;
    
    -- Check if GlobalGazetteer has been updated (using a proxy check)
    SELECT MAX(created_at) INTO last_gazetteer_update
    FROM datasets_globalgazetteer
    WHERE feature_class = 'P' AND population >= 50000;
    
    -- Get current view record count
    SELECT COUNT(*) INTO view_record_count FROM dataset_near_cities;
    
    -- Estimate expected record count (rough calculation)
    SELECT COUNT(dss.dataset_id) * 5 INTO expected_record_count  -- Average 5 cities per dataset
    FROM dataset_spatial_summary dss
    WHERE dss.centroid IS NOT NULL;
    
    -- Determine if refresh is needed
    RETURN (
        -- Spatial data updated recently
        last_spatial_update > CURRENT_TIMESTAMP - INTERVAL '1 hour' OR
        -- Gazetteer data updated recently  
        last_gazetteer_update > CURRENT_TIMESTAMP - INTERVAL '1 day' OR
        -- Significant difference in record count
        ABS(view_record_count - expected_record_count) > (expected_record_count * 0.1) OR
        -- View is empty
        view_record_count = 0
    );
END
$$ LANGUAGE plpgsql;

-- Function to analyze dataset-city relationships and provide insights
CREATE OR REPLACE FUNCTION analyze_dataset_city_relationships()
RETURNS TABLE(
    metric_name TEXT,
    metric_value NUMERIC,
    description TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'total_relationships'::TEXT,
        COUNT(*)::NUMERIC,
        'Total dataset-city relationships in view'::TEXT
    FROM dataset_near_cities
    
    UNION ALL
    
    SELECT 
        'unique_datasets'::TEXT,
        COUNT(DISTINCT dataset_id)::NUMERIC,
        'Unique datasets with city relationships'::TEXT
    FROM dataset_near_cities
    
    UNION ALL
    
    SELECT 
        'unique_cities'::TEXT,
        COUNT(DISTINCT city_id)::NUMERIC,
        'Unique cities referenced in relationships'::TEXT
    FROM dataset_near_cities
    
    UNION ALL
    
    SELECT 
        'avg_cities_per_dataset'::TEXT,
        ROUND(COUNT(*)::NUMERIC / NULLIF(COUNT(DISTINCT dataset_id), 0), 2),
        'Average number of cities per dataset'::TEXT
    FROM dataset_near_cities
    
    UNION ALL
    
    SELECT 
        'metropolitan_relationships'::TEXT,
        COUNT(*)::NUMERIC,
        'Relationships with metropolitan areas'::TEXT
    FROM dataset_near_cities
    WHERE urban_classification = 'metropolitan'
    
    UNION ALL
    
    SELECT 
        'primary_city_relationships'::TEXT,
        COUNT(*)::NUMERIC,
        'Relationships where city is primary for dataset'::TEXT
    FROM dataset_near_cities
    WHERE city_context = 'primary_city'
    
    UNION ALL
    
    SELECT 
        'urban_core_datasets'::TEXT,
        COUNT(DISTINCT dataset_id)::NUMERIC,
        'Datasets in urban core areas (within 10km)'::TEXT
    FROM dataset_near_cities
    WHERE regional_context = 'urban_core'
    
    UNION ALL
    
    SELECT 
        'cross_border_relationships'::TEXT,
        COUNT(*)::NUMERIC,
        'Cross-border dataset-city relationships'::TEXT
    FROM dataset_near_cities
    WHERE administrative_relationship LIKE 'cross_border%'
    
    UNION ALL
    
    SELECT 
        'avg_relationship_strength'::TEXT,
        ROUND(AVG(relationship_strength), 2),
        'Average relationship strength score'::TEXT
    FROM dataset_near_cities
    
    UNION ALL
    
    SELECT 
        'high_strength_relationships'::TEXT,
        COUNT(*)::NUMERIC,
        'High strength relationships (>70 score)'::TEXT
    FROM dataset_near_cities
    WHERE relationship_strength > 70;
END
$$ LANGUAGE plpgsql;