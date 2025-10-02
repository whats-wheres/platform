-- Optimized database indexes for the normalized schema
-- These indexes are designed for specific query patterns and performance requirements
--
-- NOTE: Core indexes are managed by Django migrations:
-- - datasets_dataset_search_gin (GIN on search_vector) 
-- - datasets_dataset_title_trgm (GIN trigram on title)
-- - datasets_classification_label_trgm (GIN trigram on label)
-- - datasets_metadata_ogc_gin (GIN on ogc_metadata)
-- - datasets_metadata_source_gin (GIN on source_payload)
-- - datasets_coverage_geometry_gist (GIST on geometry)
-- - datasets_coverage_bbox_gist (GIST on bbox)
-- - datasets_country_bbox_gist (GIST on bbox)
--
-- This file contains additional operational indexes not managed by migrations.

-- =============================================
-- SPATIAL INDEXES (GiST)
-- =============================================

-- Note: Primary spatial indexes are migration-managed:
-- - datasets_coverage_geometry_gist (GIST on dataset_coverage.geometry)
-- - datasets_coverage_bbox_gist (GIST on dataset_coverage.bbox)  
-- - datasets_country_bbox_gist (GIST on country.bbox)

-- Spatial index for dataset coverage geometry
-- Standard GIST index for reliable geometric queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_active_dataset_coverage_geometry 
ON dataset_coverage USING GIST (geometry);

-- =============================================
-- SEARCH INDEXES (GIN and Trigram)
-- =============================================

-- Note: Core search indexes are migration-managed:
-- - datasets_dataset_search_gin (GIN on search_vector)
-- - datasets_dataset_title_trgm (GIN trigram on title)

-- Additional trigram indexes for enhanced search

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_description_trgm 
ON dataset USING GIN (description gin_trgm_ops);

-- Note: Classification trigram index is migration-managed:
-- - datasets_classification_label_trgm (GIN trigram on label)

-- =============================================
-- METADATA INDEXES (GIN for JSONB)
-- =============================================

-- Note: Core JSONB indexes are migration-managed:
-- - datasets_metadata_ogc_gin (GIN on ogc_metadata)
-- - datasets_metadata_source_gin (GIN on source_payload)

-- Additional JSONB indexes for extended metadata

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_metadata_lineage_gin 
ON dataset_metadata USING GIN (lineage);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_metadata_custom_gin 
ON dataset_metadata USING GIN (custom_fields);

-- B-tree index for sensor type equality lookups
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_metadata_sensor_type 
ON dataset_metadata ((ogc_metadata->'instrument'->>'type')) 
WHERE ogc_metadata->'instrument'->>'type' IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_metadata_processing_level 
ON dataset_metadata (processing_level) 
WHERE processing_level IS NOT NULL;

-- =============================================
-- FOREIGN KEY AND RELATIONSHIP INDEXES
-- =============================================

-- Dataset relationships (most critical for joins)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_data_source 
ON dataset (data_source_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_external_lookup 
ON dataset (data_source_id, external_id);

-- Dataset country relationships
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_country_dataset 
ON dataset_country (dataset_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_country_country 
ON dataset_country (country_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_country_coverage 
ON dataset_country (coverage_percent) 
WHERE coverage_percent >= 1.0; -- Partial index for significant coverage

-- Dataset classification relationships
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_classification_dataset 
ON dataset_classification (dataset_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_classification_class 
ON dataset_classification (classification_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_classification_primary 
ON dataset_classification (dataset_id, is_primary) 
WHERE is_primary = true;

-- Dataset endpoint relationships
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_endpoint_dataset 
ON dataset_endpoint (dataset_id);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_endpoint_method 
ON dataset_endpoint (dataset_id, method);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_endpoint_primary 
ON dataset_endpoint (dataset_id, is_primary) 
WHERE is_primary = true;

-- Classification hierarchy
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_parent 
ON classification (parent_id) 
WHERE parent_id IS NOT NULL;

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_scheme_code 
ON classification (scheme, code);

-- =============================================
-- COMPOSITE INDEXES FOR COMMON QUERY PATTERNS
-- =============================================

-- Dataset filtering by type and licensing (common faceted search)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_type_licensing 
ON dataset (data_type, licensing, is_active, is_public);

-- Temporal coverage queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_temporal_range 
ON dataset (temporal_start, temporal_end) 
WHERE temporal_start IS NOT NULL OR temporal_end IS NOT NULL;

-- Dataset quality scoring
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_quality_composite 
ON dataset (quality_completeness, quality_accuracy, quality_currentness) 
WHERE is_active = true AND is_public = true;

-- Country and continent filtering
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_continent 
ON country (continent, code);

-- Classification scheme filtering
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_scheme_active 
ON classification (scheme, is_active) 
WHERE is_active = true;

-- =============================================
-- USAGE STATISTICS INDEXES
-- =============================================

-- Usage statistics for trending and analytics
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_usage_popularity 
ON dataset_usage (view_count, download_count, api_call_count);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_usage_recent 
ON dataset_usage (last_accessed) 
WHERE last_accessed IS NOT NULL;

-- Daily statistics queries (using GIN for JSONB)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_usage_daily_gin 
ON dataset_usage USING GIN (daily_stats);

-- =============================================
-- COVERING INDEXES (Include additional columns)
-- =============================================

-- Covering index for dataset list queries (avoids table lookups)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_list_covering 
ON dataset (is_active, is_public, data_type) 
INCLUDE (title, description, created_at, updated_at);

-- Covering index for country lookup with names
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_country_code_covering 
ON country (code) INCLUDE (name, continent);

-- Covering index for classification display
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_classification_display_covering 
ON classification (scheme, code) INCLUDE (label, description);

-- =============================================
-- PARTIAL INDEXES FOR FILTERED QUERIES
-- =============================================

-- Active public datasets only (most common filter)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_active_public_datasets 
ON dataset (created_at, data_type) 
WHERE is_active = true AND is_public = true;

-- Index for created_at ordering (time-dependent WHERE clause removed for reliability)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_recent_datasets 
ON dataset (created_at) 
WHERE is_active = true AND is_public = true;

-- High-quality datasets for featured content
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_high_quality_datasets 
ON dataset (quality_completeness, quality_accuracy) 
WHERE quality_completeness >= 0.8 AND quality_accuracy >= 0.8 
AND is_active = true AND is_public = true;

-- Datasets with complete temporal coverage
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_temporal_complete_datasets 
ON dataset (temporal_start, temporal_end) 
WHERE temporal_start IS NOT NULL AND temporal_end IS NOT NULL;

-- =============================================
-- HASH INDEXES FOR EQUALITY LOOKUPS
-- =============================================

-- Hash indexes on primary keys (id fields) are redundant and less efficient 
-- than the existing primary key B-tree indexes. These have been removed:
-- - idx_dataset_id_hash (redundant with dataset_pkey B-tree index)
-- - idx_country_code_hash (redundant with existing B-tree indexes)
-- 
-- Primary key constraints and unique constraints already create optimal B-tree indexes
-- that support both equality and range queries, unlike hash indexes.

-- =============================================
-- EXPRESSION INDEXES
-- =============================================

-- Index on lowercase title for case-insensitive searches
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_title_lower 
ON dataset (LOWER(title));

-- Index on year extraction from temporal fields
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_temporal_year 
ON dataset (EXTRACT(year FROM temporal_start), EXTRACT(year FROM temporal_end)) 
WHERE temporal_start IS NOT NULL;

-- Note: Functional index on PostGIS calculation removed for stability
-- Consider creating a computed column 'area_sqkm' that stores ST_Area(ST_Transform(geometry, 6933))
-- and creating the index on that column instead:
-- ALTER TABLE dataset_coverage ADD COLUMN area_sqkm NUMERIC;
-- UPDATE dataset_coverage SET area_sqkm = ST_Area(ST_Transform(geometry, 6933)) WHERE geometry IS NOT NULL;
-- CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_coverage_area_calculated ON dataset_coverage (area_sqkm);

-- =============================================
-- MAINTENANCE COMMANDS
-- =============================================

-- Update table statistics after creating indexes
-- This should be run after the indexes are created
-- ANALYZE dataset;
-- ANALYZE dataset_coverage;
-- ANALYZE dataset_country;
-- ANALYZE dataset_classification;
-- ANALYZE dataset_endpoint;
-- ANALYZE dataset_usage;
-- ANALYZE dataset_metadata;
-- ANALYZE country;
-- ANALYZE classification;

-- Monitor index usage with this query:
/*
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_tup_read,
    idx_tup_fetch,
    idx_scan
FROM pg_stat_user_indexes 
WHERE tablename IN (
    'dataset', 'dataset_coverage', 'dataset_country', 'dataset_classification',
    'dataset_endpoint', 'dataset_usage', 'dataset_metadata', 'country', 'classification'
)
ORDER BY idx_scan DESC;
*/

-- Check index sizes:
/*
SELECT 
    schemaname,
    tablename,
    indexname,
    pg_size_pretty(pg_relation_size(indexname::regclass)) as index_size
FROM pg_stat_user_indexes 
WHERE tablename IN (
    'dataset', 'dataset_coverage', 'dataset_country', 'dataset_classification',
    'dataset_endpoint', 'dataset_usage', 'dataset_metadata', 'country', 'classification'
)
ORDER BY pg_relation_size(indexname::regclass) DESC;
*/