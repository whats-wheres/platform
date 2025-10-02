-- Monitoring Views for Normalised Database Schema
-- Performance monitoring and health check views

-- Overall database statistics view
CREATE OR REPLACE VIEW v_database_stats AS
SELECT 
    'datasets' as table_group,
    count(*) as total_datasets,
    count(*) FILTER (WHERE is_active = TRUE) as active_datasets,
    count(DISTINCT provider) as provider_count,
    min(created_at) as earliest_dataset,
    max(created_at) as latest_dataset
FROM datasets_dataset
UNION ALL
SELECT 
    'coverage',
    count(*),
    count(*) FILTER (WHERE geometry IS NOT NULL),
    count(*) FILTER (WHERE area_km2 > 0),
    min((SELECT created_at FROM datasets_dataset d WHERE d.id = dc.dataset_id)),
    max((SELECT created_at FROM datasets_dataset d WHERE d.id = dc.dataset_id))
FROM datasets_datasetcoverage dc
UNION ALL
SELECT 
    'countries',
    count(DISTINCT dataset_id),
    count(*) FILTER (WHERE coverage_percentage >= 50),
    count(DISTINCT country_id),
    min((SELECT created_at FROM datasets_dataset d WHERE d.id = dc.dataset_id)),
    max((SELECT created_at FROM datasets_dataset d WHERE d.id = dc.dataset_id))
FROM datasets_datasetcountry dc;

-- Provider performance summary
CREATE OR REPLACE VIEW v_provider_summary AS
SELECT 
    d.provider,
    count(*) as total_datasets,
    count(*) FILTER (WHERE d.is_active = TRUE) as active_datasets,
    count(dc.dataset_id) as datasets_with_coverage,
    count(du.dataset_id) as datasets_with_usage,
    avg(du.popularity_score) as avg_popularity,
    sum(du.view_count) as total_views,
    sum(du.download_count) as total_downloads,
    max(d.created_at) as latest_harvest
FROM datasets_dataset d
LEFT JOIN datasets_datasetcoverage dc ON dc.dataset_id = d.id
LEFT JOIN datasets_datasetusage du ON du.dataset_id = d.id
GROUP BY d.provider
ORDER BY total_datasets DESC;

-- Classification effectiveness view
CREATE OR REPLACE VIEW v_classification_stats AS
SELECT 
    cl.scheme,
    cl.code,
    cl.label,
    count(dcl.dataset_id) as dataset_count,
    avg(dcl.confidence_score) as avg_confidence,
    count(*) FILTER (WHERE dcl.auto_assigned = TRUE) as auto_assigned_count,
    count(*) FILTER (WHERE dcl.validated_by IS NOT NULL) as validated_count
FROM datasets_classification cl
LEFT JOIN datasets_datasetclassification dcl ON dcl.classification_id = cl.id
WHERE cl.is_active = TRUE
GROUP BY cl.scheme, cl.code, cl.label
ORDER BY dataset_count DESC;

-- Country coverage analysis
CREATE OR REPLACE VIEW v_country_coverage AS
SELECT 
    c.alpha_3,
    c.name,
    count(dc.dataset_id) as dataset_count,
    avg(dc.coverage_percentage) as avg_coverage,
    count(*) FILTER (WHERE dc.coverage_percentage >= 75) as high_coverage_datasets,
    count(*) FILTER (WHERE dc.auto_detected = TRUE) as auto_detected_count,
    max(d.created_at) as latest_dataset
FROM datasets_country c
LEFT JOIN datasets_datasetcountry dc ON dc.country_id = c.id
LEFT JOIN datasets_dataset d ON d.id = dc.dataset_id AND d.is_active = TRUE
GROUP BY c.alpha_3, c.name
HAVING count(dc.dataset_id) > 0
ORDER BY dataset_count DESC;

-- Usage analytics view
CREATE OR REPLACE VIEW v_usage_analytics AS
SELECT 
    d.provider,
    count(*) as dataset_count,
    sum(du.view_count) as total_views,
    sum(du.download_count) as total_downloads,
    avg(du.view_count) as avg_views_per_dataset,
    avg(du.download_count) as avg_downloads_per_dataset,
    avg(du.popularity_score) as avg_popularity,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY du.popularity_score) as median_popularity,
    count(*) FILTER (WHERE du.last_accessed >= CURRENT_DATE - INTERVAL '30 days') as recently_accessed
FROM datasets_dataset d
LEFT JOIN datasets_datasetusage du ON du.dataset_id = d.id
WHERE d.is_active = TRUE
GROUP BY d.provider
ORDER BY total_views DESC;

-- Spatial coverage distribution
CREATE OR REPLACE VIEW v_spatial_distribution AS
SELECT 
    CASE 
        WHEN area_km2 < 1000 THEN 'Small (< 1,000 km²)'
        WHEN area_km2 < 100000 THEN 'Medium (1K - 100K km²)'  
        WHEN area_km2 < 1000000 THEN 'Large (100K - 1M km²)'
        ELSE 'Very Large (> 1M km²)'
    END as size_category,
    count(*) as dataset_count,
    avg(area_km2) as avg_area_km2,
    min(area_km2) as min_area_km2,
    max(area_km2) as max_area_km2
FROM datasets_datasetcoverage
WHERE area_km2 > 0
GROUP BY 
    CASE 
        WHEN area_km2 < 1000 THEN 'Small (< 1,000 km²)'
        WHEN area_km2 < 100000 THEN 'Medium (1K - 100K km²)'
        WHEN area_km2 < 1000000 THEN 'Large (100K - 1M km²)'
        ELSE 'Very Large (> 1M km²)'
    END
ORDER BY min(area_km2);

-- Index usage monitoring
CREATE OR REPLACE VIEW v_index_usage AS
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan as scans,
    idx_tup_read as tuples_read,
    idx_tup_fetch as tuples_fetched,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size,
    CASE WHEN idx_scan = 0 THEN 'UNUSED' ELSE 'ACTIVE' END as usage_status
FROM pg_stat_user_indexes
WHERE schemaname = 'public' 
  AND tablename LIKE 'datasets_%'
ORDER BY idx_scan DESC, pg_relation_size(indexrelid) DESC;

-- Table size monitoring
CREATE OR REPLACE VIEW v_table_sizes AS
SELECT 
    tablename,
    pg_size_pretty(pg_total_relation_size(quote_ident(tablename))) as total_size,
    pg_size_pretty(pg_relation_size(quote_ident(tablename))) as table_size,
    pg_size_pretty(pg_total_relation_size(quote_ident(tablename)) - pg_relation_size(quote_ident(tablename))) as index_size,
    pg_stat_get_live_tuples(c.oid) as live_tuples,
    pg_stat_get_dead_tuples(c.oid) as dead_tuples
FROM information_schema.tables t
JOIN pg_class c ON c.relname = t.table_name
WHERE t.table_schema = 'public' 
  AND t.table_name LIKE 'datasets_%'
  AND c.relkind = 'r'
ORDER BY pg_total_relation_size(quote_ident(tablename)) DESC;

-- Data quality monitoring
CREATE OR REPLACE VIEW v_data_quality AS
SELECT 
    'datasets' as check_category,
    'missing_titles' as check_name,
    count(*) as issue_count
FROM datasets_dataset 
WHERE title IS NULL OR title = ''
UNION ALL
SELECT 
    'datasets',
    'inactive_datasets',
    count(*)
FROM datasets_dataset 
WHERE is_active = FALSE
UNION ALL
SELECT 
    'coverage',
    'missing_geometry',
    count(*)
FROM datasets_dataset d
LEFT JOIN datasets_datasetcoverage dc ON dc.dataset_id = d.id
WHERE d.is_active = TRUE AND dc.geometry IS NULL
UNION ALL
SELECT 
    'countries',
    'low_confidence_detection',
    count(*)
FROM datasets_datasetcountry
WHERE detection_confidence < 0.5 AND auto_detected = TRUE
UNION ALL
SELECT 
    'classifications',
    'unvalidated_auto_classifications',
    count(*)
FROM datasets_datasetclassification
WHERE auto_assigned = TRUE AND validated_by IS NULL
ORDER BY issue_count DESC;