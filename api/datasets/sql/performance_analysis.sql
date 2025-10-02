/*
Performance analysis functions and queries for the normalized database schema.

This file contains comprehensive SQL functions and queries for analyzing
database performance, identifying bottlenecks, and providing optimization
recommendations for the normalized 8-table structure.

Usage:
    \i api/datasets/sql/performance_analysis.sql
    SELECT * FROM analyze_query_performance();
*/

-- =============================================================================
-- QUERY PERFORMANCE ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze query performance patterns
CREATE OR REPLACE FUNCTION analyze_query_performance()
RETURNS TABLE (
    query_hash text,
    query_sample text,
    total_calls bigint,
    total_time_ms numeric,
    mean_time_ms numeric,
    median_time_ms numeric,
    max_time_ms numeric,
    stddev_time_ms numeric,
    rows_per_call numeric,
    cache_hit_ratio numeric,
    performance_class text,
    optimization_priority text,
    recommendations text
)
LANGUAGE plpgsql
AS $$
BEGIN
    -- Requires pg_stat_statements extension
    IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements') THEN
        RAISE EXCEPTION 'pg_stat_statements extension is required for query performance analysis';
    END IF;
    
    RETURN QUERY
    WITH query_stats AS (
        SELECT 
            substr(md5(query), 1, 8) as query_hash,
            LEFT(REGEXP_REPLACE(query, '\s+', ' ', 'g'), 100) as query_sample,
            calls,
            total_time as total_time_ms,
            mean_time as mean_time_ms,
            (percentile_cont(0.5) WITHIN GROUP (ORDER BY mean_time) OVER ()) as median_time_ms,
            max_time as max_time_ms,
            stddev_time as stddev_time_ms,
            CASE WHEN calls > 0 THEN rows::numeric / calls ELSE 0 END as rows_per_call,
            CASE 
                WHEN (shared_blks_hit + shared_blks_read) > 0 
                THEN shared_blks_hit * 100.0 / (shared_blks_hit + shared_blks_read)
                ELSE 100
            END as cache_hit_ratio,
            
            -- Performance classification
            CASE 
                WHEN mean_time > 1000 THEN 'VERY_SLOW'
                WHEN mean_time > 500 THEN 'SLOW'
                WHEN mean_time > 100 THEN 'MODERATE'
                WHEN mean_time > 50 THEN 'ACCEPTABLE'
                ELSE 'FAST'
            END as performance_class,
            
            -- Optimization priority
            CASE 
                WHEN mean_time > 1000 AND calls > 100 THEN 'CRITICAL'
                WHEN mean_time > 500 AND calls > 50 THEN 'HIGH'
                WHEN mean_time > 100 AND calls > 10 THEN 'MEDIUM'
                WHEN total_time > 10000 THEN 'MEDIUM'  -- High total impact
                ELSE 'LOW'
            END as optimization_priority,
            
            -- Recommendations
            CASE 
                WHEN mean_time > 1000 AND cache_hit_ratio < 90 THEN 'Optimize indexes and increase cache'
                WHEN mean_time > 500 AND rows::numeric / calls > 1000 THEN 'Add LIMIT clauses or pagination'
                WHEN mean_time > 100 AND query ILIKE '%dataset_%' AND query ILIKE '%JOIN%' THEN 'Optimize join conditions and indexes'
                WHEN cache_hit_ratio < 80 THEN 'Improve cache hit ratio with better indexes'
                WHEN stddev_time > mean_time THEN 'Inconsistent performance - check for locks'
                ELSE 'Monitor and maintain current performance'
            END as recommendations
            
        FROM pg_stat_statements
        WHERE query ILIKE '%dataset_%'  -- Focus on dataset-related queries
        AND calls > 0
        AND query NOT ILIKE '%pg_stat%'  -- Exclude monitoring queries
    )
    SELECT * FROM query_stats
    ORDER BY 
        CASE optimization_priority
            WHEN 'CRITICAL' THEN 1
            WHEN 'HIGH' THEN 2
            WHEN 'MEDIUM' THEN 3
            ELSE 4
        END,
        total_time_ms DESC
    LIMIT 50;
END;
$$;

-- Function to analyze slow queries in detail
CREATE OR REPLACE FUNCTION analyze_slow_queries(time_threshold_ms numeric DEFAULT 100)
RETURNS TABLE (
    query_id text,
    query_text text,
    calls bigint,
    total_time_sec numeric,
    mean_time_ms numeric,
    rows_returned bigint,
    shared_blks_hit bigint,
    shared_blks_read bigint,
    shared_blks_written bigint,
    temp_blks_read bigint,
    temp_blks_written bigint,
    blk_read_time_ms numeric,
    blk_write_time_ms numeric,
    optimization_suggestions text[]
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH slow_queries AS (
        SELECT 
            substr(md5(s.query), 1, 8) as query_id,
            s.query as query_text,
            s.calls,
            ROUND(s.total_time / 1000.0, 3) as total_time_sec,
            ROUND(s.mean_time, 3) as mean_time_ms,
            s.rows as rows_returned,
            s.shared_blks_hit,
            s.shared_blks_read,
            s.shared_blks_written,
            s.temp_blks_read,
            s.temp_blks_written,
            ROUND(s.blk_read_time, 3) as blk_read_time_ms,
            ROUND(s.blk_write_time, 3) as blk_write_time_ms,
            
            -- Generate optimization suggestions
            ARRAY_REMOVE(ARRAY[
                CASE WHEN s.shared_blks_read > s.shared_blks_hit * 2 THEN 'Add or optimize indexes to improve cache hits' END,
                CASE WHEN s.temp_blks_read > 0 OR s.temp_blks_written > 0 THEN 'Query uses temporary files - increase work_mem or optimize query' END,
                CASE WHEN s.rows::numeric / GREATEST(s.calls, 1) > 10000 THEN 'Large result sets - consider pagination or filtering' END,
                CASE WHEN s.query ILIKE '%ORDER BY%' AND s.query NOT ILIKE '%LIMIT%' THEN 'Add LIMIT clause to ORDER BY queries' END,
                CASE WHEN s.query ILIKE '%DISTINCT%' THEN 'Review DISTINCT usage - may indicate missing indexes' END,
                CASE WHEN s.query ILIKE '%GROUP BY%' AND s.mean_time > 500 THEN 'Optimize GROUP BY with better indexes on grouped columns' END,
                CASE WHEN s.blk_read_time > s.mean_time * 0.3 THEN 'High I/O wait time - consider SSD storage or query optimization' END
            ], NULL) as optimization_suggestions
            
        FROM pg_stat_statements s
        WHERE s.mean_time >= time_threshold_ms
        AND s.query ILIKE '%dataset_%'
        AND s.query NOT ILIKE '%pg_stat%'
        AND s.calls > 0
    )
    SELECT * FROM slow_queries
    ORDER BY mean_time_ms DESC
    LIMIT 25;
END;
$$;

-- =============================================================================
-- INDEX EFFECTIVENESS ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze index usage and effectiveness
CREATE OR REPLACE FUNCTION analyze_index_effectiveness()
RETURNS TABLE (
    schema_name text,
    table_name text,
    index_name text,
    index_size_mb numeric,
    scans bigint,
    tuples_read bigint,
    tuples_fetched bigint,
    selectivity_ratio numeric,
    usage_classification text,
    effectiveness_score numeric,
    maintenance_cost text,
    recommendation text
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH index_analysis AS (
        SELECT 
            i.schemaname as schema_name,
            i.tablename as table_name,
            i.indexname as index_name,
            ROUND(pg_relation_size(c.oid) / 1024.0 / 1024.0, 2) as index_size_mb,
            s.idx_scan as scans,
            s.idx_tup_read as tuples_read,
            s.idx_tup_fetch as tuples_fetched,
            
            -- Selectivity ratio (lower is better)
            CASE 
                WHEN s.idx_tup_read > 0 
                THEN ROUND(s.idx_tup_fetch::numeric / s.idx_tup_read, 4)
                ELSE 0
            END as selectivity_ratio,
            
            -- Usage classification
            CASE 
                WHEN s.idx_scan = 0 THEN 'UNUSED'
                WHEN s.idx_scan < 10 THEN 'RARELY_USED'
                WHEN s.idx_scan < 100 THEN 'MODERATELY_USED'
                WHEN s.idx_scan < 1000 THEN 'FREQUENTLY_USED'
                ELSE 'HEAVILY_USED'
            END as usage_classification,
            
            -- Effectiveness score (0-100)
            CASE 
                WHEN s.idx_scan = 0 THEN 0
                ELSE LEAST(100, (
                    (s.idx_scan::numeric / 1000 * 30) +  -- Usage weight (30%)
                    (CASE WHEN s.idx_tup_read > 0 THEN (s.idx_tup_fetch::numeric / s.idx_tup_read * 40) ELSE 0 END) +  -- Selectivity weight (40%)
                    (CASE WHEN pg_relation_size(c.oid) < 100*1024*1024 THEN 30 ELSE 10 END)  -- Size efficiency weight (30%)
                ))
            END as effectiveness_score,
            
            -- Maintenance cost assessment
            CASE 
                WHEN pg_relation_size(c.oid) > 1024*1024*1024 THEN 'HIGH'  -- > 1GB
                WHEN pg_relation_size(c.oid) > 100*1024*1024 THEN 'MEDIUM'  -- > 100MB
                ELSE 'LOW'
            END as maintenance_cost,
            
            -- Recommendations
            CASE 
                WHEN s.idx_scan = 0 AND pg_relation_size(c.oid) > 50*1024*1024 THEN 'Consider dropping - unused and large'
                WHEN s.idx_scan = 0 THEN 'Monitor usage - currently unused'
                WHEN s.idx_tup_read > 0 AND s.idx_tup_fetch::numeric / s.idx_tup_read < 0.1 THEN 'Poor selectivity - review index definition'
                WHEN s.idx_scan > 1000 AND s.idx_tup_fetch::numeric / s.idx_tup_read > 0.8 THEN 'Excellent performance - maintain'
                WHEN s.idx_scan > 100 THEN 'Good usage - monitor performance'
                ELSE 'Low usage - consider optimization or removal'
            END as recommendation
            
        FROM pg_indexes i
        JOIN pg_class c ON c.relname = i.indexname
        LEFT JOIN pg_stat_user_indexes s ON s.indexrelname = i.indexname
        WHERE i.schemaname = 'public'
        AND (i.tablename LIKE 'dataset_%' OR i.tablename LIKE 'datasets_%')
    )
    SELECT * FROM index_analysis
    ORDER BY effectiveness_score ASC, index_size_mb DESC;
END;
$$;

-- Function to identify missing indexes
CREATE OR REPLACE FUNCTION identify_missing_indexes()
RETURNS TABLE (
    table_name text,
    column_name text,
    seq_scans bigint,
    seq_reads bigint,
    index_scans bigint,
    seq_scan_ratio numeric,
    missing_index_priority text,
    suggested_index text,
    rationale text
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH table_scan_stats AS (
        SELECT 
            t.relname as table_name,
            s.seq_scan,
            s.seq_tup_read,
            s.idx_scan,
            
            -- Sequential scan ratio
            CASE 
                WHEN (s.seq_scan + COALESCE(s.idx_scan, 0)) > 0
                THEN s.seq_scan::numeric / (s.seq_scan + COALESCE(s.idx_scan, 0))
                ELSE 0
            END as seq_scan_ratio,
            
            -- Priority for missing index
            CASE 
                WHEN s.seq_scan > 1000 AND s.seq_tup_read > 100000 THEN 'CRITICAL'
                WHEN s.seq_scan > 100 AND s.seq_tup_read > 10000 THEN 'HIGH'
                WHEN s.seq_scan > 10 AND s.seq_tup_read > 1000 THEN 'MEDIUM'
                ELSE 'LOW'
            END as missing_index_priority
            
        FROM pg_class t
        JOIN pg_stat_user_tables s ON s.relname = t.relname
        WHERE t.relname LIKE 'dataset_%' OR t.relname LIKE 'datasets_%'
    ),
    column_analysis AS (
        SELECT 
            tss.table_name,
            'id' as column_name,  -- Primary key should always be indexed
            tss.seq_scan,
            tss.seq_tup_read,
            COALESCE(tss.idx_scan, 0) as index_scans,
            tss.seq_scan_ratio,
            tss.missing_index_priority,
            'CREATE INDEX idx_' || tss.table_name || '_id ON ' || tss.table_name || ' (id)' as suggested_index,
            'Primary key index for efficient lookups' as rationale
        FROM table_scan_stats tss
        WHERE tss.seq_scan_ratio > 0.3  -- More than 30% sequential scans
        
        UNION ALL
        
        -- Foreign key columns that might need indexes
        SELECT 
            tss.table_name,
            'dataset_id' as column_name,
            tss.seq_scan,
            tss.seq_tup_read,
            COALESCE(tss.idx_scan, 0) as index_scans,
            tss.seq_scan_ratio,
            tss.missing_index_priority,
            'CREATE INDEX idx_' || tss.table_name || '_dataset_id ON ' || tss.table_name || ' (dataset_id)' as suggested_index,
            'Foreign key index for join performance' as rationale
        FROM table_scan_stats tss
        WHERE tss.table_name IN ('dataset_coverage', 'dataset_usage', 'dataset_metadata', 'dataset_endpoint', 'dataset_classification', 'dataset_country')
        AND tss.seq_scan_ratio > 0.2
        
        UNION ALL
        
        -- Commonly filtered columns
        SELECT 
            tss.table_name,
            'data_type' as column_name,
            tss.seq_scan,
            tss.seq_tup_read,
            COALESCE(tss.idx_scan, 0) as index_scans,
            tss.seq_scan_ratio,
            tss.missing_index_priority,
            'CREATE INDEX idx_dataset_data_type ON dataset_dataset (data_type)' as suggested_index,
            'Frequently filtered column for dataset searches' as rationale
        FROM table_scan_stats tss
        WHERE tss.table_name = 'dataset_dataset'
        AND tss.seq_scan_ratio > 0.4
        
        UNION ALL
        
        SELECT 
            tss.table_name,
            'is_active' as column_name,
            tss.seq_scan,
            tss.seq_tup_read,
            COALESCE(tss.idx_scan, 0) as index_scans,
            tss.seq_scan_ratio,
            tss.missing_index_priority,
            'CREATE INDEX idx_dataset_active ON dataset_dataset (is_active) WHERE is_active = true' as suggested_index,
            'Partial index for active datasets filter' as rationale
        FROM table_scan_stats tss
        WHERE tss.table_name = 'dataset_dataset'
        AND tss.seq_scan_ratio > 0.3
    )
    SELECT * FROM column_analysis
    WHERE missing_index_priority IN ('CRITICAL', 'HIGH', 'MEDIUM')
    ORDER BY 
        CASE missing_index_priority
            WHEN 'CRITICAL' THEN 1
            WHEN 'HIGH' THEN 2
            WHEN 'MEDIUM' THEN 3
            ELSE 4
        END,
        seq_reads DESC;
END;
$$;

-- =============================================================================
-- TABLE GROWTH AND STORAGE ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze table growth patterns
CREATE OR REPLACE FUNCTION analyze_table_growth()
RETURNS TABLE (
    table_name text,
    current_size_mb numeric,
    estimated_rows bigint,
    avg_row_size_bytes numeric,
    growth_category text,
    projected_size_6m_mb numeric,
    storage_recommendations text[],
    partition_candidate boolean,
    archive_candidate boolean
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH table_stats AS (
        SELECT 
            t.relname as table_name,
            ROUND(pg_total_relation_size(t.oid) / 1024.0 / 1024.0, 2) as current_size_mb,
            t.reltuples::bigint as estimated_rows,
            CASE 
                WHEN t.reltuples > 0 
                THEN ROUND(pg_relation_size(t.oid) / t.reltuples, 2)
                ELSE 0
            END as avg_row_size_bytes,
            
            -- Growth category based on current size
            CASE 
                WHEN pg_total_relation_size(t.oid) > 5*1024*1024*1024 THEN 'VERY_LARGE'  -- > 5GB
                WHEN pg_total_relation_size(t.oid) > 1*1024*1024*1024 THEN 'LARGE'       -- > 1GB
                WHEN pg_total_relation_size(t.oid) > 100*1024*1024 THEN 'MEDIUM'         -- > 100MB
                ELSE 'SMALL'
            END as growth_category,
            
            -- Projected size in 6 months (simple linear projection)
            ROUND(
                (pg_total_relation_size(t.oid) / 1024.0 / 1024.0) * 
                CASE 
                    WHEN t.relname = 'dataset_dataset' THEN 1.5  -- 50% growth expected
                    WHEN t.relname IN ('dataset_usage', 'dataset_endpoint') THEN 2.0  -- 100% growth
                    ELSE 1.2  -- 20% growth default
                END, 2
            ) as projected_size_6m_mb,
            
            -- Storage recommendations
            ARRAY_REMOVE(ARRAY[
                CASE WHEN pg_total_relation_size(t.oid) > 1*1024*1024*1024 THEN 'Consider table partitioning' END,
                CASE WHEN t.reltuples > 10000000 THEN 'Monitor query performance on large table' END,
                CASE WHEN pg_relation_size(t.oid) / GREATEST(t.reltuples, 1) > 1000 THEN 'Large average row size - consider normalization' END,
                CASE WHEN t.relname ILIKE '%usage%' THEN 'Consider archiving old usage data' END,
                CASE WHEN pg_total_relation_size(t.oid) > 2*1024*1024*1024 THEN 'Consider compression or columnar storage' END
            ], NULL) as storage_recommendations,
            
            -- Partition candidate
            (pg_total_relation_size(t.oid) > 1*1024*1024*1024 OR t.reltuples > 5000000) as partition_candidate,
            
            -- Archive candidate
            (t.relname ILIKE '%usage%' OR t.relname ILIKE '%log%') as archive_candidate
            
        FROM pg_class t
        WHERE t.relname LIKE 'dataset_%' OR t.relname LIKE 'datasets_%'
        AND t.relkind = 'r'  -- Regular tables only
    )
    SELECT * FROM table_stats
    ORDER BY current_size_mb DESC;
END;
$$;

-- =============================================================================
-- MEMORY AND RESOURCE USAGE ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze memory usage patterns
CREATE OR REPLACE FUNCTION analyze_memory_usage()
RETURNS TABLE (
    metric_category text,
    current_value text,
    optimal_range text,
    status text,
    recommendation text,
    impact_level text
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'shared_buffers'::text as metric_category,
        pg_size_pretty(setting::bigint * 8192) as current_value,  -- Convert from 8KB blocks
        '25% of available RAM'::text as optimal_range,
        CASE 
            WHEN setting::bigint * 8192 < (SELECT pg_size_bytes(pg_size_pretty(current_setting('effective_cache_size')::bigint * 8192)) * 0.1) THEN 'LOW'
            WHEN setting::bigint * 8192 > (SELECT pg_size_bytes(pg_size_pretty(current_setting('effective_cache_size')::bigint * 8192)) * 0.4) THEN 'HIGH'
            ELSE 'OPTIMAL'
        END as status,
        CASE 
            WHEN setting::bigint * 8192 < (SELECT pg_size_bytes(pg_size_pretty(current_setting('effective_cache_size')::bigint * 8192)) * 0.1) THEN 'Increase shared_buffers for better cache performance'
            WHEN setting::bigint * 8192 > (SELECT pg_size_bytes(pg_size_pretty(current_setting('effective_cache_size')::bigint * 8192)) * 0.4) THEN 'Reduce shared_buffers to avoid memory pressure'
            ELSE 'Shared buffers configuration is optimal'
        END as recommendation,
        'HIGH'::text as impact_level
    FROM pg_settings 
    WHERE name = 'shared_buffers'
    
    UNION ALL
    
    SELECT 
        'work_mem'::text as metric_category,
        setting as current_value,
        '4MB-16MB per connection'::text as optimal_range,
        CASE 
            WHEN pg_size_bytes(setting) < 4*1024*1024 THEN 'LOW'
            WHEN pg_size_bytes(setting) > 64*1024*1024 THEN 'HIGH'
            ELSE 'OPTIMAL'
        END as status,
        CASE 
            WHEN pg_size_bytes(setting) < 4*1024*1024 THEN 'Increase work_mem for better sort/hash performance'
            WHEN pg_size_bytes(setting) > 64*1024*1024 THEN 'Reduce work_mem to prevent memory exhaustion'
            ELSE 'Work memory configuration is appropriate'
        END as recommendation,
        'MEDIUM'::text as impact_level
    FROM pg_settings 
    WHERE name = 'work_mem'
    
    UNION ALL
    
    SELECT 
        'effective_cache_size'::text as metric_category,
        setting as current_value,
        '50-75% of available RAM'::text as optimal_range,
        'INFO'::text as status,
        'Adjust based on actual available system memory'::text as recommendation,
        'LOW'::text as impact_level
    FROM pg_settings 
    WHERE name = 'effective_cache_size'
    
    UNION ALL
    
    SELECT 
        'maintenance_work_mem'::text as metric_category,
        setting as current_value,
        '64MB-1GB'::text as optimal_range,
        CASE 
            WHEN pg_size_bytes(setting) < 64*1024*1024 THEN 'LOW'
            WHEN pg_size_bytes(setting) > 2*1024*1024*1024 THEN 'HIGH'
            ELSE 'OPTIMAL'
        END as status,
        CASE 
            WHEN pg_size_bytes(setting) < 64*1024*1024 THEN 'Increase for faster VACUUM and index operations'
            WHEN pg_size_bytes(setting) > 2*1024*1024*1024 THEN 'Reduce to avoid memory pressure during maintenance'
            ELSE 'Maintenance work memory is well configured'
        END as recommendation,
        'MEDIUM'::text as impact_level
    FROM pg_settings 
    WHERE name = 'maintenance_work_mem';
END;
$$;

-- =============================================================================
-- DISK I/O AND STORAGE ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze disk I/O patterns
CREATE OR REPLACE FUNCTION analyze_disk_io_patterns()
RETURNS TABLE (
    table_name text,
    heap_blks_read bigint,
    heap_blks_hit bigint,
    idx_blks_read bigint,
    idx_blks_hit bigint,
    cache_hit_ratio numeric,
    io_efficiency text,
    read_pattern text,
    optimization_suggestions text[]
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH io_stats AS (
        SELECT 
            s.relname as table_name,
            s.heap_blks_read,
            s.heap_blks_hit,
            s.idx_blks_read,
            s.idx_blks_hit,
            
            -- Overall cache hit ratio
            CASE 
                WHEN (s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit) > 0
                THEN ROUND(
                    (s.heap_blks_hit + s.idx_blks_hit) * 100.0 / 
                    (s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit), 2
                )
                ELSE 100
            END as cache_hit_ratio,
            
            -- I/O efficiency classification
            CASE 
                WHEN (s.heap_blks_read + s.idx_blks_read) = 0 THEN 'PERFECT_CACHE'
                WHEN (s.heap_blks_hit + s.idx_blks_hit) * 100.0 / 
                     (s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit) > 99 THEN 'EXCELLENT'
                WHEN (s.heap_blks_hit + s.idx_blks_hit) * 100.0 / 
                     (s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit) > 95 THEN 'GOOD'
                WHEN (s.heap_blks_hit + s.idx_blks_hit) * 100.0 / 
                     (s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit) > 85 THEN 'FAIR'
                ELSE 'POOR'
            END as io_efficiency,
            
            -- Read pattern analysis
            CASE 
                WHEN s.heap_blks_read > s.idx_blks_read * 3 THEN 'TABLE_SCAN_HEAVY'
                WHEN s.idx_blks_read > s.heap_blks_read * 3 THEN 'INDEX_SCAN_HEAVY'
                WHEN s.heap_blks_read > 0 AND s.idx_blks_read > 0 THEN 'MIXED'
                ELSE 'CACHE_RESIDENT'
            END as read_pattern,
            
            -- Generate optimization suggestions
            ARRAY_REMOVE(ARRAY[
                CASE WHEN s.heap_blks_read > s.heap_blks_hit THEN 'Increase shared_buffers or optimize queries' END,
                CASE WHEN s.idx_blks_read > s.idx_blks_hit * 2 THEN 'Review index usage and potentially increase cache' END,
                CASE WHEN s.heap_blks_read > 100000 AND s.relname LIKE 'dataset_%' THEN 'Consider table partitioning or archiving' END,
                CASE WHEN (s.heap_blks_hit + s.idx_blks_hit) * 100.0 / GREATEST(s.heap_blks_read + s.heap_blks_hit + s.idx_blks_read + s.idx_blks_hit, 1) < 90 THEN 'Add more memory or optimize query patterns' END,
                CASE WHEN s.heap_blks_read > s.idx_blks_read * 5 THEN 'Excessive table scans - check for missing indexes' END
            ], NULL) as optimization_suggestions
            
        FROM pg_statio_user_tables s
        WHERE s.relname LIKE 'dataset_%' OR s.relname LIKE 'datasets_%'
    )
    SELECT * FROM io_stats
    ORDER BY (heap_blks_read + idx_blks_read) DESC;
END;
$$;

-- =============================================================================
-- CONCURRENCY AND LOCKING ANALYSIS FUNCTIONS
-- =============================================================================

-- Function to analyze lock contention patterns
CREATE OR REPLACE FUNCTION analyze_lock_contention()
RETURNS TABLE (
    lock_type text,
    database_name text,
    relation_name text,
    lock_mode text,
    granted_count bigint,
    waiting_count bigint,
    contention_level text,
    impact_assessment text,
    resolution_suggestions text[]
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH lock_stats AS (
        SELECT 
            l.locktype as lock_type,
            d.datname as database_name,
            COALESCE(c.relname, 'N/A') as relation_name,
            l.mode as lock_mode,
            COUNT(*) FILTER (WHERE l.granted) as granted_count,
            COUNT(*) FILTER (WHERE NOT l.granted) as waiting_count,
            
            -- Contention level
            CASE 
                WHEN COUNT(*) FILTER (WHERE NOT l.granted) > 0 THEN 'HIGH'
                WHEN COUNT(*) > 10 THEN 'MEDIUM'
                WHEN COUNT(*) > 5 THEN 'LOW'
                ELSE 'NONE'
            END as contention_level,
            
            -- Impact assessment
            CASE 
                WHEN COUNT(*) FILTER (WHERE NOT l.granted) > 5 THEN 'CRITICAL - Multiple blocked queries'
                WHEN COUNT(*) FILTER (WHERE NOT l.granted) > 0 THEN 'MODERATE - Some blocked queries'
                WHEN COUNT(*) > 20 THEN 'LOW - High concurrent access'
                ELSE 'MINIMAL'
            END as impact_assessment,
            
            -- Resolution suggestions
            ARRAY_REMOVE(ARRAY[
                CASE WHEN COUNT(*) FILTER (WHERE NOT l.granted) > 0 THEN 'Investigate blocking queries and optimize transaction length' END,
                CASE WHEN l.locktype = 'relation' AND l.mode ILIKE '%exclusive%' THEN 'Review DDL operations and maintenance scheduling' END,
                CASE WHEN COUNT(*) > 20 AND l.locktype = 'relation' THEN 'Consider connection pooling or query optimization' END,
                CASE WHEN l.locktype = 'transactionid' THEN 'Review transaction isolation levels and duration' END
            ], NULL) as resolution_suggestions
            
        FROM pg_locks l
        LEFT JOIN pg_database d ON d.oid = l.database
        LEFT JOIN pg_class c ON c.oid = l.relation
        WHERE (c.relname LIKE 'dataset_%' OR c.relname LIKE 'datasets_%' OR c.relname IS NULL)
        AND l.pid != pg_backend_pid()
        GROUP BY l.locktype, d.datname, c.relname, l.mode
        HAVING COUNT(*) > 1  -- Only show locks with multiple holders
    )
    SELECT * FROM lock_stats
    ORDER BY waiting_count DESC, granted_count DESC;
END;
$$;

-- =============================================================================
-- COMPREHENSIVE PERFORMANCE REPORT FUNCTION
-- =============================================================================

-- Function to generate comprehensive performance report
CREATE OR REPLACE FUNCTION generate_performance_report()
RETURNS TABLE (
    report_section text,
    metric_name text,
    current_value text,
    status text,
    priority text,
    recommendation text
)
LANGUAGE plpgsql
AS $$
BEGIN
    -- Database size and growth metrics
    RETURN QUERY
    SELECT 
        'DATABASE_SIZE'::text as report_section,
        'Total Database Size'::text as metric_name,
        pg_size_pretty(pg_database_size(current_database())) as current_value,
        'INFO'::text as status,
        'MONITOR'::text as priority,
        'Track growth trends and plan for capacity'::text as recommendation
    
    UNION ALL
    
    -- Table size summary
    SELECT 
        'TABLE_SIZES'::text as report_section,
        'Normalized Schema Size'::text as metric_name,
        pg_size_pretty(SUM(pg_total_relation_size(schemaname||'.'||tablename))) as current_value,
        CASE 
            WHEN SUM(pg_total_relation_size(schemaname||'.'||tablename)) > 10*1024*1024*1024 THEN 'LARGE'
            ELSE 'NORMAL'
        END as status,
        'MONITOR'::text as priority,
        'Regular maintenance and optimization needed'::text as recommendation
    FROM pg_tables 
    WHERE tablename LIKE 'dataset_%' OR tablename LIKE 'datasets_%'
    
    UNION ALL
    
    -- Cache hit ratio summary
    SELECT 
        'PERFORMANCE'::text as report_section,
        'Overall Cache Hit Ratio'::text as metric_name,
        ROUND(
            sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1), 2
        )::text || '%' as current_value,
        CASE 
            WHEN sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1) > 95 THEN 'EXCELLENT'
            WHEN sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1) > 90 THEN 'GOOD'
            WHEN sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1) > 80 THEN 'FAIR'
            ELSE 'POOR'
        END as status,
        CASE 
            WHEN sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1) < 90 THEN 'HIGH'
            ELSE 'LOW'
        END as priority,
        CASE 
            WHEN sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1) < 90 THEN 'Increase shared_buffers or optimize queries'
            ELSE 'Maintain current cache performance'
        END as recommendation
    FROM pg_statio_user_tables 
    WHERE relname LIKE 'dataset_%' OR relname LIKE 'datasets_%'
    
    UNION ALL
    
    -- Index usage summary
    SELECT 
        'INDEXES'::text as report_section,
        'Total Indexes'::text as metric_name,
        COUNT(*)::text as current_value,
        CASE 
            WHEN COUNT(*) < 10 THEN 'LOW'
            WHEN COUNT(*) > 50 THEN 'HIGH'
            ELSE 'NORMAL'
        END as status,
        'MONITOR'::text as priority,
        'Review index effectiveness regularly'::text as recommendation
    FROM pg_indexes 
    WHERE tablename LIKE 'dataset_%' OR tablename LIKE 'datasets_%'
    
    UNION ALL
    
    -- Connection count
    SELECT 
        'CONNECTIONS'::text as report_section,
        'Active Connections'::text as metric_name,
        COUNT(*)::text as current_value,
        CASE 
            WHEN COUNT(*) > 50 THEN 'HIGH'
            WHEN COUNT(*) > 20 THEN 'MEDIUM'
            ELSE 'NORMAL'
        END as status,
        CASE 
            WHEN COUNT(*) > 50 THEN 'HIGH'
            ELSE 'LOW'
        END as priority,
        CASE 
            WHEN COUNT(*) > 50 THEN 'Consider connection pooling'
            ELSE 'Connection count is acceptable'
        END as recommendation
    FROM pg_stat_activity 
    WHERE state IN ('active', 'idle in transaction');
END;
$$;

-- =============================================================================
-- PERFORMANCE MONITORING VIEWS
-- =============================================================================

-- View for real-time performance monitoring
CREATE OR REPLACE VIEW v_performance_dashboard AS
SELECT 
    NOW() as snapshot_time,
    
    -- Database metrics
    pg_size_pretty(pg_database_size(current_database())) as database_size,
    
    -- Connection metrics
    (SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active') as active_connections,
    (SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'idle in transaction') as idle_in_transaction,
    
    -- Cache performance
    ROUND(
        (SELECT sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1)
         FROM pg_statio_user_tables WHERE relname LIKE 'dataset_%'), 2
    ) as cache_hit_ratio_pct,
    
    -- Lock information
    (SELECT COUNT(*) FROM pg_locks WHERE NOT granted) as blocked_queries,
    
    -- Slow queries (requires pg_stat_statements)
    (SELECT COUNT(*) FROM pg_stat_statements 
     WHERE mean_time > 100 AND query LIKE '%dataset_%' AND calls > 0) as slow_query_count,
    
    -- Table sizes
    (SELECT COUNT(*) FROM pg_stat_user_tables WHERE relname LIKE 'dataset_%') as monitored_tables,
    
    -- Index usage
    (SELECT COUNT(*) FROM pg_stat_user_indexes 
     WHERE relname LIKE 'dataset_%' AND idx_scan = 0) as unused_indexes,
     
    -- Overall health indicator
    CASE 
        WHEN (SELECT COUNT(*) FROM pg_locks WHERE NOT granted) > 5 THEN 'CRITICAL'
        WHEN (SELECT sum(heap_blks_hit) * 100.0 / GREATEST(sum(heap_blks_hit) + sum(heap_blks_read), 1)
              FROM pg_statio_user_tables WHERE relname LIKE 'dataset_%') < 85 THEN 'WARNING'
        WHEN (SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active') > 30 THEN 'WARNING'
        ELSE 'HEALTHY'
    END as overall_health;

-- =============================================================================
-- COMMENTS AND PERMISSIONS
-- =============================================================================

COMMENT ON FUNCTION analyze_query_performance() IS 'Analyze query performance patterns and provide optimization recommendations';
COMMENT ON FUNCTION analyze_slow_queries(numeric) IS 'Detailed analysis of slow queries with optimization suggestions';
COMMENT ON FUNCTION analyze_index_effectiveness() IS 'Analyze index usage patterns and effectiveness metrics';
COMMENT ON FUNCTION identify_missing_indexes() IS 'Identify potentially missing indexes based on sequential scan patterns';
COMMENT ON FUNCTION analyze_table_growth() IS 'Analyze table growth patterns and storage requirements';
COMMENT ON FUNCTION analyze_memory_usage() IS 'Analyze memory configuration and usage patterns';
COMMENT ON FUNCTION analyze_disk_io_patterns() IS 'Analyze disk I/O patterns and cache performance';
COMMENT ON FUNCTION analyze_lock_contention() IS 'Analyze lock contention and concurrency issues';
COMMENT ON FUNCTION generate_performance_report() IS 'Generate comprehensive performance analysis report';

COMMENT ON VIEW v_performance_dashboard IS 'Real-time performance monitoring dashboard for normalized schema';

-- Grant execute permissions
GRANT EXECUTE ON FUNCTION analyze_query_performance() TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_slow_queries(numeric) TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_index_effectiveness() TO PUBLIC;
GRANT EXECUTE ON FUNCTION identify_missing_indexes() TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_table_growth() TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_memory_usage() TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_disk_io_patterns() TO PUBLIC;
GRANT EXECUTE ON FUNCTION analyze_lock_contention() TO PUBLIC;
GRANT EXECUTE ON FUNCTION generate_performance_report() TO PUBLIC;

GRANT SELECT ON v_performance_dashboard TO PUBLIC;