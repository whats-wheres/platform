/*
Comprehensive monitoring views for the normalized database schema.

These views provide monitoring and analytics capabilities for the new
8-table normalized structure, including performance metrics, data quality
tracking, and operational insights.

Usage:
    \i api/datasets/sql/monitoring_views.sql
    SELECT * FROM v_schema_health;
*/

-- =============================================================================
-- SCHEMA HEALTH DASHBOARD VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_schema_health AS
SELECT 
    'normalized_schema' as schema_name,
    NOW() as check_timestamp,
    
    -- Table counts
    (SELECT COUNT(*) FROM dataset_dataset) as dataset_count,
    (SELECT COUNT(*) FROM dataset_coverage) as coverage_count,
    (SELECT COUNT(*) FROM dataset_endpoint) as endpoint_count,
    (SELECT COUNT(*) FROM dataset_usage) as usage_count,
    (SELECT COUNT(*) FROM dataset_metadata) as metadata_count,
    (SELECT COUNT(*) FROM dataset_classification) as classification_link_count,
    (SELECT COUNT(*) FROM dataset_country) as country_link_count,
    (SELECT COUNT(*) FROM datasets_classification) as classification_count,
    (SELECT COUNT(*) FROM datasets_country) as country_count,
    
    -- Schema integrity checks
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) as datasets_without_coverage,
    
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_usage u WHERE u.dataset_id = d.id)) as datasets_without_usage,
     
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_metadata m WHERE m.dataset_id = d.id)) as datasets_without_metadata,
    
    -- Data quality indicators
    ROUND(
        (SELECT COUNT(*) FROM dataset_dataset WHERE title IS NOT NULL AND title != '') * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as title_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_dataset WHERE description IS NOT NULL AND description != '') * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as description_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_coverage), 1), 2
    ) as geometry_completeness_pct,
    
    -- Database size metrics
    ROUND(pg_database_size(current_database()) / 1024.0 / 1024.0, 2) as database_size_mb,
    
    ROUND(
        (SELECT SUM(pg_total_relation_size(schemaname||'.'||tablename)) 
         FROM pg_tables 
         WHERE tablename LIKE 'dataset_%') / 1024.0 / 1024.0, 2
    ) as normalized_schema_size_mb,
    
    -- Performance indicators
    (SELECT ROUND(
        sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2
     )
     FROM pg_statio_user_tables 
     WHERE relname LIKE 'dataset_%') as cache_hit_ratio_pct,
     
    -- Health status
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) > 0 THEN 'WARNING'
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_usage u WHERE u.dataset_id = d.id)) > 0 THEN 'WARNING'
        ELSE 'HEALTHY'
    END as overall_health_status;

-- =============================================================================
-- TABLE STATISTICS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_table_statistics AS
SELECT 
    t.schemaname,
    t.tablename,
    c.reltuples::bigint as estimated_rows,
    ROUND(pg_total_relation_size(c.oid) / 1024.0 / 1024.0, 2) as total_size_mb,
    ROUND(pg_relation_size(c.oid) / 1024.0 / 1024.0, 2) as table_size_mb,
    ROUND((pg_total_relation_size(c.oid) - pg_relation_size(c.oid)) / 1024.0 / 1024.0, 2) as index_size_mb,
    
    -- Fragmentation analysis
    ROUND(
        (c.relpages - c.relallvisible) * 100.0 / GREATEST(c.relpages, 1), 2
    ) as fragmentation_pct,
    
    -- Growth analysis (requires pg_stat_user_tables)
    s.n_tup_ins as inserts_since_analyze,
    s.n_tup_upd as updates_since_analyze,
    s.n_tup_del as deletes_since_analyze,
    s.n_live_tup as live_tuples,
    s.n_dead_tup as dead_tuples,
    
    -- Maintenance indicators
    CASE 
        WHEN s.last_vacuum IS NULL THEN 'NEVER'
        WHEN s.last_vacuum < NOW() - INTERVAL '7 days' THEN 'OVERDUE'
        WHEN s.last_vacuum < NOW() - INTERVAL '1 day' THEN 'DUE'
        ELSE 'RECENT'
    END as vacuum_status,
    
    CASE 
        WHEN s.last_analyze IS NULL THEN 'NEVER'
        WHEN s.last_analyze < NOW() - INTERVAL '7 days' THEN 'OVERDUE'
        WHEN s.last_analyze < NOW() - INTERVAL '1 day' THEN 'DUE'
        ELSE 'RECENT'
    END as analyze_status,
    
    s.last_vacuum,
    s.last_analyze,
    
    -- Performance category
    CASE 
        WHEN pg_total_relation_size(c.oid) > 1024*1024*1024 THEN 'LARGE'  -- > 1GB
        WHEN pg_total_relation_size(c.oid) > 100*1024*1024 THEN 'MEDIUM'  -- > 100MB
        ELSE 'SMALL'
    END as size_category,
    
    -- Recommendations
    CASE 
        WHEN (c.relpages - c.relallvisible) * 100.0 / GREATEST(c.relpages, 1) > 30 THEN 'VACUUM FULL RECOMMENDED'
        WHEN (c.relpages - c.relallvisible) * 100.0 / GREATEST(c.relpages, 1) > 10 THEN 'VACUUM RECOMMENDED'
        WHEN s.n_dead_tup > s.n_live_tup * 0.1 THEN 'VACUUM RECOMMENDED'
        ELSE 'OPTIMAL'
    END as maintenance_recommendation

FROM pg_tables t
JOIN pg_class c ON c.relname = t.tablename
LEFT JOIN pg_stat_user_tables s ON s.relname = t.tablename
WHERE t.schemaname = 'public' 
AND t.tablename LIKE 'dataset_%'
ORDER BY pg_total_relation_size(c.oid) DESC;

-- =============================================================================
-- INDEX PERFORMANCE VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_index_performance AS
SELECT 
    i.schemaname,
    i.tablename,
    i.indexname,
    s.idx_scan as scans,
    s.idx_tup_read as tuples_read,
    s.idx_tup_fetch as tuples_fetched,
    
    -- Index efficiency
    CASE 
        WHEN s.idx_tup_read = 0 THEN 0
        ELSE ROUND(s.idx_tup_fetch * 100.0 / s.idx_tup_read, 2)
    END as efficiency_pct,
    
    -- Index size
    ROUND(pg_relation_size(c.oid) / 1024.0 / 1024.0, 2) as size_mb,
    
    -- Usage classification
    CASE 
        WHEN s.idx_scan = 0 THEN 'UNUSED'
        WHEN s.idx_scan < 10 THEN 'RARELY_USED'
        WHEN s.idx_scan < 100 THEN 'MODERATELY_USED'
        ELSE 'FREQUENTLY_USED'
    END as usage_classification,
    
    -- Index type and properties
    am.amname as index_type,
    
    -- Maintenance status
    CASE 
        WHEN s.idx_scan = 0 AND pg_relation_size(c.oid) > 10*1024*1024 THEN 'CONSIDER_DROPPING'  -- Unused and > 10MB
        WHEN s.idx_scan > 0 AND s.idx_tup_fetch * 100.0 / GREATEST(s.idx_tup_read, 1) < 50 THEN 'INEFFICIENT'
        ELSE 'OPTIMAL'
    END as maintenance_recommendation,
    
    -- Index definition
    pg_get_indexdef(c.oid) as index_definition

FROM pg_indexes i
JOIN pg_class c ON c.relname = i.indexname
JOIN pg_am am ON am.oid = c.relam
LEFT JOIN pg_stat_user_indexes s ON s.indexrelname = i.indexname
WHERE i.schemaname = 'public' 
AND i.tablename LIKE 'dataset_%'
ORDER BY s.idx_scan DESC NULLS LAST, pg_relation_size(c.oid) DESC;

-- =============================================================================
-- QUERY PERFORMANCE VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_query_performance AS
SELECT 
    query,
    calls,
    ROUND(total_time::numeric / 1000.0, 3) as total_time_sec,
    ROUND(mean_time::numeric, 3) as mean_time_ms,
    ROUND(min_time::numeric, 3) as min_time_ms,
    ROUND(max_time::numeric, 3) as max_time_ms,
    ROUND(stddev_time::numeric, 3) as stddev_time_ms,
    rows,
    ROUND((100.0 * shared_blks_hit / GREATEST(shared_blks_hit + shared_blks_read, 1)), 2) as hit_percent,
    
    -- Performance classification
    CASE 
        WHEN mean_time > 1000 THEN 'SLOW'        -- > 1 second
        WHEN mean_time > 100 THEN 'MODERATE'     -- > 100ms
        ELSE 'FAST'
    END as performance_class,
    
    -- Frequency classification
    CASE 
        WHEN calls > 1000 THEN 'VERY_FREQUENT'
        WHEN calls > 100 THEN 'FREQUENT'
        WHEN calls > 10 THEN 'OCCASIONAL'
        ELSE 'RARE'
    END as frequency_class

FROM pg_stat_statements 
WHERE query LIKE '%dataset_%'
AND query NOT LIKE '%pg_stat%'
ORDER BY total_time DESC
LIMIT 100;

-- =============================================================================
-- RELATIONSHIP INTEGRITY VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_relationship_integrity AS
SELECT 
    'dataset_coverage' as relationship_type,
    'one_to_one' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_coverage) as child_count,
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) as missing_relationships,
    (SELECT COUNT(*) FROM dataset_coverage c 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = c.dataset_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status

UNION ALL

SELECT 
    'dataset_usage' as relationship_type,
    'one_to_one' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_usage) as child_count,
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_usage u WHERE u.dataset_id = d.id)) as missing_relationships,
    (SELECT COUNT(*) FROM dataset_usage u 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = u.dataset_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_usage u WHERE u.dataset_id = d.id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status

UNION ALL

SELECT 
    'dataset_metadata' as relationship_type,
    'one_to_one' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_metadata) as child_count,
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_metadata m WHERE m.dataset_id = d.id)) as missing_relationships,
    (SELECT COUNT(*) FROM dataset_metadata m 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = m.dataset_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_metadata m WHERE m.dataset_id = d.id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status

UNION ALL

SELECT 
    'dataset_endpoints' as relationship_type,
    'one_to_many' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_endpoint) as child_count,
    (SELECT COUNT(*) FROM dataset_dataset d 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_endpoint e WHERE e.dataset_id = d.id)) as missing_relationships,
    (SELECT COUNT(*) FROM dataset_endpoint e 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = e.dataset_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_endpoint e 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = e.dataset_id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status

UNION ALL

SELECT 
    'dataset_classifications' as relationship_type,
    'many_to_many' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_classification) as child_count,
    0 as missing_relationships,  -- M:N relationships can have zero links
    (SELECT COUNT(*) FROM dataset_classification dc 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = dc.dataset_id)
     OR NOT EXISTS (SELECT 1 FROM datasets_classification c WHERE c.id = dc.classification_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_classification dc 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = dc.dataset_id)
              OR NOT EXISTS (SELECT 1 FROM datasets_classification c WHERE c.id = dc.classification_id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status

UNION ALL

SELECT 
    'dataset_countries' as relationship_type,
    'many_to_many' as relationship_kind,
    (SELECT COUNT(*) FROM dataset_dataset) as parent_count,
    (SELECT COUNT(*) FROM dataset_country) as child_count,
    0 as missing_relationships,  -- M:N relationships can have zero links
    (SELECT COUNT(*) FROM dataset_country dc 
     WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = dc.dataset_id)
     OR NOT EXISTS (SELECT 1 FROM datasets_country c WHERE c.id = dc.country_id)) as orphaned_children,
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_country dc 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_dataset d WHERE d.id = dc.dataset_id)
              OR NOT EXISTS (SELECT 1 FROM datasets_country c WHERE c.id = dc.country_id)) > 0 THEN 'INTEGRITY_ISSUE'
        ELSE 'HEALTHY'
    END as integrity_status;

-- =============================================================================
-- DATA QUALITY METRICS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_data_quality AS
SELECT 
    'normalized_schema' as schema_name,
    NOW() as assessment_timestamp,
    
    -- Completeness metrics
    ROUND(
        (SELECT COUNT(*) FROM dataset_dataset WHERE title IS NOT NULL AND title != '') * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as title_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_dataset WHERE description IS NOT NULL AND description != '') * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as description_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_dataset WHERE data_type IS NOT NULL) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as data_type_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_coverage), 1), 2
    ) as geometry_completeness_pct,
    
    ROUND(
        (SELECT COUNT(*) FROM dataset_coverage WHERE bbox IS NOT NULL) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_coverage), 1), 2
    ) as bbox_completeness_pct,
    
    -- Quality scores (requires quality fields)
    ROUND(
        (SELECT AVG(quality_completeness) FROM dataset_dataset WHERE quality_completeness IS NOT NULL), 3
    ) as avg_completeness_score,
    
    ROUND(
        (SELECT AVG(quality_accuracy) FROM dataset_dataset WHERE quality_accuracy IS NOT NULL), 3
    ) as avg_accuracy_score,
    
    ROUND(
        (SELECT AVG(quality_currentness) FROM dataset_dataset WHERE quality_currentness IS NOT NULL), 3
    ) as avg_currentness_score,
    
    -- Consistency checks
    (SELECT COUNT(*) FROM dataset_dataset 
     WHERE is_active = true AND is_public = false) as active_but_private_count,
     
    (SELECT COUNT(*) FROM dataset_endpoint 
     WHERE method IS NULL OR url IS NULL) as endpoints_missing_required_fields,
     
    -- Data distribution metrics
    (SELECT COUNT(DISTINCT data_type) FROM dataset_dataset) as unique_data_types,
    (SELECT COUNT(DISTINCT licensing) FROM dataset_dataset) as unique_license_types,
    
    -- Overall quality assessment
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset WHERE title IS NULL OR title = '') > 
             (SELECT COUNT(*) FROM dataset_dataset) * 0.1 THEN 'POOR'
        WHEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NULL) > 
             (SELECT COUNT(*) FROM dataset_coverage) * 0.2 THEN 'FAIR'
        WHEN (SELECT AVG(quality_completeness) FROM dataset_dataset WHERE quality_completeness IS NOT NULL) < 0.7 THEN 'FAIR'
        ELSE 'GOOD'
    END as overall_quality_assessment;

-- =============================================================================
-- USAGE ANALYTICS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_usage_analytics AS
SELECT 
    d.data_type,
    d.licensing,
    COUNT(*) as dataset_count,
    
    -- Usage statistics
    ROUND(AVG(u.download_count), 0) as avg_downloads,
    ROUND(AVG(u.view_count), 0) as avg_views,
    ROUND(AVG(u.api_request_count), 0) as avg_api_requests,
    
    SUM(u.download_count) as total_downloads,
    SUM(u.view_count) as total_views,
    SUM(u.api_request_count) as total_api_requests,
    
    -- Quality metrics by category
    ROUND(AVG(d.quality_completeness), 3) as avg_quality_completeness,
    ROUND(AVG(d.quality_accuracy), 3) as avg_quality_accuracy,
    ROUND(AVG(d.quality_currentness), 3) as avg_quality_currentness,
    
    -- Size metrics
    ROUND(AVG(c.area_sqkm), 2) as avg_coverage_area_sqkm,
    COUNT(e.id) as total_endpoints,
    
    -- Activity metrics
    COUNT(CASE WHEN u.last_downloaded > NOW() - INTERVAL '30 days' THEN 1 END) as recently_downloaded_count,
    COUNT(CASE WHEN d.updated_at > NOW() - INTERVAL '30 days' THEN 1 END) as recently_updated_count

FROM dataset_dataset d
LEFT JOIN dataset_usage u ON u.dataset_id = d.id
LEFT JOIN dataset_coverage c ON c.dataset_id = d.id
LEFT JOIN dataset_endpoint e ON e.dataset_id = d.id
WHERE d.is_active = true
GROUP BY d.data_type, d.licensing
ORDER BY total_downloads DESC;

-- =============================================================================
-- SPATIAL PERFORMANCE VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_spatial_performance AS
SELECT 
    'spatial_operations' as metric_category,
    
    -- Geometry statistics
    (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) as datasets_with_geometry,
    (SELECT COUNT(*) FROM dataset_coverage WHERE bbox IS NOT NULL) as datasets_with_bbox,
    
    -- Geometry complexity metrics
    ROUND(
        (SELECT AVG(ST_NPoints(geometry)) 
         FROM dataset_coverage 
         WHERE geometry IS NOT NULL AND ST_NPoints(geometry) > 0), 2
    ) as avg_geometry_points,
    
    ROUND(
        (SELECT AVG(area_sqkm) 
         FROM dataset_coverage 
         WHERE area_sqkm IS NOT NULL AND area_sqkm > 0), 2
    ) as avg_coverage_area_sqkm,
    
    -- Spatial index usage (requires spatial indexes)
    (SELECT COUNT(*) 
     FROM pg_indexes 
     WHERE tablename = 'dataset_coverage' 
     AND indexdef ILIKE '%gist%') as spatial_index_count,
     
    -- Performance indicators
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) = 0 THEN 'NO_SPATIAL_DATA'
        WHEN (SELECT COUNT(*) FROM pg_indexes WHERE tablename = 'dataset_coverage' AND indexdef ILIKE '%gist%') = 0 THEN 'MISSING_SPATIAL_INDEXES'
        ELSE 'OPTIMAL'
    END as spatial_performance_status,
    
    -- Geometry type distribution
    (SELECT STRING_AGG(geom_type || ': ' || count::text, ', ' ORDER BY count DESC)
     FROM (
         SELECT ST_GeometryType(geometry) as geom_type, COUNT(*) as count
         FROM dataset_coverage 
         WHERE geometry IS NOT NULL
         GROUP BY ST_GeometryType(geometry)
         LIMIT 10
     ) geom_dist
    ) as geometry_type_distribution;

-- =============================================================================
-- CLASSIFICATION ANALYTICS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_classification_analytics AS
SELECT 
    c.scheme,
    c.label,
    COUNT(dc.dataset_id) as dataset_count,
    
    -- Usage metrics
    ROUND(
        COUNT(dc.dataset_id) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as usage_percentage,
    
    -- Quality metrics
    ROUND(AVG(dc.confidence), 3) as avg_confidence,
    COUNT(CASE WHEN dc.is_primary THEN 1 END) as primary_classification_count,
    
    -- Data type distribution
    STRING_AGG(DISTINCT d.data_type, ', ' ORDER BY d.data_type) as data_types_using_classification,
    
    -- Recent activity
    COUNT(CASE WHEN d.created_at > NOW() - INTERVAL '30 days' THEN 1 END) as recent_datasets_count,
    
    -- Classification health
    CASE 
        WHEN COUNT(dc.dataset_id) = 0 THEN 'UNUSED'
        WHEN AVG(dc.confidence) < 0.5 THEN 'LOW_CONFIDENCE'
        WHEN COUNT(dc.dataset_id) > 1000 THEN 'POPULAR'
        ELSE 'NORMAL'
    END as classification_health

FROM datasets_classification c
LEFT JOIN dataset_classification dc ON dc.classification_id = c.id
LEFT JOIN dataset_dataset d ON d.id = dc.dataset_id
GROUP BY c.id, c.scheme, c.label
ORDER BY dataset_count DESC;

-- =============================================================================
-- COUNTRY COVERAGE ANALYTICS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_country_coverage AS
SELECT 
    co.name as country_name,
    co.code as country_code,
    COUNT(dc.dataset_id) as dataset_count,
    
    -- Coverage metrics
    ROUND(
        COUNT(dc.dataset_id) * 100.0 / 
        GREATEST((SELECT COUNT(*) FROM dataset_dataset), 1), 2
    ) as coverage_percentage,
    
    -- Data type distribution
    STRING_AGG(DISTINCT d.data_type, ', ' ORDER BY d.data_type) as available_data_types,
    
    -- Quality metrics
    ROUND(AVG(d.quality_completeness), 3) as avg_quality_completeness,
    ROUND(AVG(d.quality_accuracy), 3) as avg_quality_accuracy,
    
    -- Activity metrics  
    SUM(u.download_count) as total_downloads,
    SUM(u.view_count) as total_views,
    
    -- Recent activity
    COUNT(CASE WHEN d.created_at > NOW() - INTERVAL '30 days' THEN 1 END) as recent_datasets_count,
    COUNT(CASE WHEN d.updated_at > NOW() - INTERVAL '30 days' THEN 1 END) as recently_updated_count,
    
    -- Coverage assessment
    CASE 
        WHEN COUNT(dc.dataset_id) = 0 THEN 'NO_COVERAGE'
        WHEN COUNT(dc.dataset_id) < 10 THEN 'LIMITED_COVERAGE'
        WHEN COUNT(dc.dataset_id) < 50 THEN 'MODERATE_COVERAGE'
        ELSE 'GOOD_COVERAGE'
    END as coverage_assessment

FROM datasets_country co
LEFT JOIN dataset_country dc ON dc.country_id = co.id
LEFT JOIN dataset_dataset d ON d.id = dc.dataset_id
LEFT JOIN dataset_usage u ON u.dataset_id = d.id
GROUP BY co.id, co.name, co.code
ORDER BY dataset_count DESC;

-- =============================================================================
-- MIGRATION STATUS VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_migration_status AS
SELECT 
    'schema_migration' as migration_type,
    NOW() as status_check_timestamp,
    
    -- Migration completeness
    (SELECT COUNT(*) FROM dataset_dataset) as normalized_dataset_count,
    
    -- Check for legacy table existence
    CASE 
        WHEN EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'datasets_dataset') THEN 'LEGACY_TABLE_EXISTS'
        ELSE 'LEGACY_TABLE_REMOVED'
    END as legacy_table_status,
    
    -- Schema validation
    CASE 
        WHEN NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'dataset_coverage') THEN 'INCOMPLETE_SCHEMA'
        WHEN NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'dataset_usage') THEN 'INCOMPLETE_SCHEMA'
        WHEN NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'dataset_metadata') THEN 'INCOMPLETE_SCHEMA'
        ELSE 'COMPLETE_SCHEMA'
    END as schema_status,
    
    -- Data integrity validation
    CASE 
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) > 0 THEN 'DATA_INTEGRITY_ISSUES'
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_usage u WHERE u.dataset_id = d.id)) > 0 THEN 'DATA_INTEGRITY_ISSUES'
        ELSE 'DATA_INTEGRITY_GOOD'
    END as data_integrity_status,
    
    -- Performance status
    CASE 
        WHEN (SELECT COUNT(*) FROM pg_indexes WHERE tablename LIKE 'dataset_%') < 10 THEN 'MISSING_INDEXES'
        WHEN (SELECT 
               ROUND(sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2)
               FROM pg_statio_user_tables WHERE relname LIKE 'dataset_%') < 90 THEN 'POOR_CACHE_PERFORMANCE'
        ELSE 'PERFORMANCE_GOOD'
    END as performance_status,
    
    -- Overall migration status
    CASE 
        WHEN EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'datasets_dataset') THEN 'IN_PROGRESS'
        WHEN NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'dataset_coverage') THEN 'FAILED'
        WHEN (SELECT COUNT(*) FROM dataset_dataset d 
              WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) > 0 THEN 'NEEDS_VALIDATION'
        ELSE 'COMPLETE'
    END as overall_migration_status;

-- =============================================================================
-- PERFORMANCE COMPARISON VIEW
-- =============================================================================

CREATE OR REPLACE VIEW v_performance_comparison AS
SELECT 
    'query_performance' as metric_type,
    'normalized_schema' as schema_version,
    NOW() as measurement_timestamp,
    
    -- Query performance metrics
    (SELECT AVG(mean_time) 
     FROM pg_stat_statements 
     WHERE query LIKE '%dataset_dataset%' 
     AND query NOT LIKE '%pg_stat%') as avg_query_time_ms,
     
    (SELECT COUNT(*) 
     FROM pg_stat_statements 
     WHERE query LIKE '%dataset_dataset%' 
     AND mean_time > 100) as slow_queries_count,
     
    -- Index usage metrics
    (SELECT AVG(idx_scan) 
     FROM pg_stat_user_indexes 
     WHERE relname LIKE 'dataset_%') as avg_index_scans,
     
    -- Cache performance
    (SELECT 
        ROUND(sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2)
     FROM pg_statio_user_tables 
     WHERE relname LIKE 'dataset_%') as cache_hit_ratio_pct,
     
    -- Disk I/O metrics
    (SELECT SUM(heap_blks_read + heap_blks_hit) 
     FROM pg_statio_user_tables 
     WHERE relname LIKE 'dataset_%') as total_block_access,
     
    -- Connection and lock metrics
    (SELECT COUNT(*) 
     FROM pg_stat_activity 
     WHERE state = 'active' 
     AND query LIKE '%dataset_%') as active_dataset_queries,
     
    -- Performance assessment
    CASE 
        WHEN (SELECT AVG(mean_time) FROM pg_stat_statements WHERE query LIKE '%dataset_dataset%') > 200 THEN 'NEEDS_OPTIMIZATION'
        WHEN (SELECT ROUND(sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2)
              FROM pg_statio_user_tables WHERE relname LIKE 'dataset_%') < 90 THEN 'CACHE_ISSUES'
        ELSE 'PERFORMING_WELL'
    END as performance_assessment;

-- =============================================================================
-- HELPER FUNCTIONS FOR MONITORING
-- =============================================================================

-- Function to get detailed table analysis
CREATE OR REPLACE FUNCTION analyze_table_health(table_name text)
RETURNS TABLE (
    metric_name text,
    metric_value text,
    status text,
    recommendation text
) 
LANGUAGE plpgsql
AS $$
DECLARE
    table_size_mb numeric;
    fragmentation_pct numeric;
    last_vacuum_days integer;
    last_analyze_days integer;
BEGIN
    -- Get table metrics
    SELECT 
        ROUND(pg_total_relation_size(table_name::regclass) / 1024.0 / 1024.0, 2),
        CASE WHEN c.relpages > 0 THEN 
            ROUND((c.relpages - c.relallvisible) * 100.0 / c.relpages, 2)
        ELSE 0 END,
        EXTRACT(DAY FROM NOW() - s.last_vacuum)::integer,
        EXTRACT(DAY FROM NOW() - s.last_analyze)::integer
    INTO table_size_mb, fragmentation_pct, last_vacuum_days, last_analyze_days
    FROM pg_class c
    LEFT JOIN pg_stat_user_tables s ON s.relname = c.relname
    WHERE c.relname = table_name;
    
    -- Return analysis results
    RETURN QUERY VALUES
        ('table_size_mb', table_size_mb::text, 
         CASE WHEN table_size_mb > 1000 THEN 'LARGE' ELSE 'NORMAL' END,
         CASE WHEN table_size_mb > 1000 THEN 'Monitor disk usage' ELSE 'No action needed' END),
        
        ('fragmentation_pct', fragmentation_pct::text,
         CASE WHEN fragmentation_pct > 30 THEN 'HIGH' 
              WHEN fragmentation_pct > 10 THEN 'MODERATE' 
              ELSE 'LOW' END,
         CASE WHEN fragmentation_pct > 30 THEN 'Run VACUUM FULL'
              WHEN fragmentation_pct > 10 THEN 'Run VACUUM'
              ELSE 'No action needed' END),
              
        ('vacuum_age_days', COALESCE(last_vacuum_days::text, 'NEVER'),
         CASE WHEN last_vacuum_days IS NULL THEN 'NEVER'
              WHEN last_vacuum_days > 7 THEN 'OVERDUE'
              ELSE 'CURRENT' END,
         CASE WHEN last_vacuum_days IS NULL OR last_vacuum_days > 7 THEN 'Run VACUUM'
              ELSE 'No action needed' END),
              
        ('analyze_age_days', COALESCE(last_analyze_days::text, 'NEVER'),
         CASE WHEN last_analyze_days IS NULL THEN 'NEVER'
              WHEN last_analyze_days > 7 THEN 'OVERDUE'
              ELSE 'CURRENT' END,
         CASE WHEN last_analyze_days IS NULL OR last_analyze_days > 7 THEN 'Run ANALYZE'
              ELSE 'No action needed' END);
END;
$$;

-- Function to generate performance alerts
CREATE OR REPLACE FUNCTION generate_performance_alerts()
RETURNS TABLE (
    alert_type text,
    severity text,
    message text,
    recommendation text
)
LANGUAGE plpgsql
AS $$
BEGIN
    -- Check for data integrity issues
    IF (SELECT COUNT(*) FROM dataset_dataset d 
        WHERE NOT EXISTS (SELECT 1 FROM dataset_coverage c WHERE c.dataset_id = d.id)) > 0 THEN
        RETURN QUERY VALUES (
            'DATA_INTEGRITY', 'HIGH', 
            'Datasets without coverage records found',
            'Investigate missing coverage relationships'
        );
    END IF;
    
    -- Check for performance issues
    IF (SELECT ROUND(sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2)
        FROM pg_statio_user_tables WHERE relname LIKE 'dataset_%') < 90 THEN
        RETURN QUERY VALUES (
            'CACHE_PERFORMANCE', 'MEDIUM',
            'Database cache hit ratio is below 90%',
            'Consider increasing shared_buffers or optimizing queries'
        );
    END IF;
    
    -- Check for unused indexes
    IF (SELECT COUNT(*) FROM pg_stat_user_indexes 
        WHERE relname LIKE 'dataset_%' AND idx_scan = 0 
        AND pg_relation_size(indexrelid) > 10*1024*1024) > 0 THEN
        RETURN QUERY VALUES (
            'UNUSED_INDEXES', 'LOW',
            'Large unused indexes detected',
            'Consider dropping unused indexes to save space'
        );
    END IF;
    
    -- Check for fragmentation
    IF (SELECT COUNT(*) FROM pg_class c
        WHERE c.relname LIKE 'dataset_%'
        AND c.relkind = 'r'
        AND c.relpages > 0
        AND (c.relpages - c.relallvisible) * 100.0 / c.relpages > 30) > 0 THEN
        RETURN QUERY VALUES (
            'TABLE_FRAGMENTATION', 'MEDIUM',
            'High table fragmentation detected',
            'Run VACUUM FULL on fragmented tables'
        );
    END IF;
    
    RETURN;
END;
$$;

-- =============================================================================
-- COMMENTS AND DOCUMENTATION
-- =============================================================================

COMMENT ON VIEW v_schema_health IS 'Overall health dashboard for the normalized schema';
COMMENT ON VIEW v_table_statistics IS 'Detailed statistics and maintenance status for all tables';
COMMENT ON VIEW v_index_performance IS 'Index usage patterns and efficiency metrics';
COMMENT ON VIEW v_query_performance IS 'Query performance analysis from pg_stat_statements';
COMMENT ON VIEW v_relationship_integrity IS 'Foreign key relationship integrity checks';
COMMENT ON VIEW v_data_quality IS 'Data completeness and quality metrics';
COMMENT ON VIEW v_usage_analytics IS 'Dataset usage patterns and trends';
COMMENT ON VIEW v_spatial_performance IS 'Spatial query performance and geometry analysis';
COMMENT ON VIEW v_classification_analytics IS 'Classification usage and effectiveness';
COMMENT ON VIEW v_country_coverage IS 'Geographic coverage analysis by country';
COMMENT ON VIEW v_migration_status IS 'Schema migration progress and validation';
COMMENT ON VIEW v_performance_comparison IS 'Performance metrics for comparison';

COMMENT ON FUNCTION analyze_table_health(text) IS 'Detailed health analysis for a specific table';
COMMENT ON FUNCTION generate_performance_alerts() IS 'Generate alerts for performance and integrity issues';

-- Grant permissions for monitoring views
GRANT SELECT ON v_schema_health TO PUBLIC;
GRANT SELECT ON v_table_statistics TO PUBLIC;
GRANT SELECT ON v_index_performance TO PUBLIC;
GRANT SELECT ON v_query_performance TO PUBLIC;
GRANT SELECT ON v_relationship_integrity TO PUBLIC;
GRANT SELECT ON v_data_quality TO PUBLIC;
GRANT SELECT ON v_usage_analytics TO PUBLIC;
GRANT SELECT ON v_spatial_performance TO PUBLIC;
GRANT SELECT ON v_classification_analytics TO PUBLIC;
GRANT SELECT ON v_country_coverage TO PUBLIC;
GRANT SELECT ON v_migration_status TO PUBLIC;
GRANT SELECT ON v_performance_comparison TO PUBLIC;