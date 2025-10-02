-- Migration Scripts for Database Normalisation
-- Scripts for migrating from legacy wide table to normalised schema

-- Phase 1: Create normalised tables (run normalized-schema.sql first)

-- Phase 2: Data Migration Scripts

-- 2.1 Core dataset data migration
INSERT INTO datasets_dataset (id, title, description, provider, source_id, created_at, updated_at, is_active, search_vector)
SELECT 
    id,
    title,
    description,
    provider,
    source_id,
    created_at,
    updated_at,
    is_active,
    to_tsvector('english', COALESCE(title, '') || ' ' || COALESCE(description, ''))
FROM datasets_dataset_old;

-- 2.2 Spatial coverage data migration  
INSERT INTO datasets_datasetcoverage (dataset_id, geometry, bbox, area_km2, centroid)
SELECT 
    id,
    geometry,
    bbox,
    area_km2,
    ST_Centroid(geometry)
FROM datasets_dataset_old 
WHERE geometry IS NOT NULL;

-- 2.3 Usage statistics migration
INSERT INTO datasets_datasetusage (dataset_id, view_count, download_count, last_accessed, popularity_score)
SELECT 
    id,
    COALESCE(view_count, 0),
    COALESCE(download_count, 0),
    last_accessed,
    CASE 
        WHEN view_count IS NULL THEN 0
        ELSE (view_count * 0.7 + COALESCE(download_count, 0) * 0.3)
    END
FROM datasets_dataset_old;

-- 2.4 Country relationships migration (from ArrayField)
WITH country_mappings AS (
    SELECT 
        d.id as dataset_id,
        c.id as country_id,
        100.0 as coverage_percentage,
        FALSE as auto_detected
    FROM datasets_dataset_old d,
         unnest(d.countries_covered) as country_code
    JOIN datasets_country c ON c.alpha_3 = country_code
    WHERE d.countries_covered IS NOT NULL
)
INSERT INTO datasets_datasetcountry (dataset_id, country_id, coverage_percentage, auto_detected)
SELECT dataset_id, country_id, coverage_percentage, auto_detected
FROM country_mappings
ON CONFLICT (dataset_id, country_id) DO NOTHING;

-- 2.5 Basic metadata migration
INSERT INTO datasets_datasetmetadata (dataset_id, metadata, provider_specific_fields)
SELECT 
    id,
    jsonb_build_object(
        'original_source_id', source_id,
        'migrated_from_legacy', true,
        'migration_date', CURRENT_TIMESTAMP
    ),
    jsonb_build_object()
FROM datasets_dataset_old;

-- Phase 3: Data validation queries

-- Validate record counts
SELECT 
    'datasets_dataset' as table_name,
    (SELECT count(*) FROM datasets_dataset) as new_count,
    (SELECT count(*) FROM datasets_dataset_old) as old_count;

SELECT 
    'datasets_datasetcoverage' as table_name,
    (SELECT count(*) FROM datasets_datasetcoverage) as new_count,
    (SELECT count(*) FROM datasets_dataset_old WHERE geometry IS NOT NULL) as old_count;

SELECT 
    'datasets_datasetusage' as table_name,
    (SELECT count(*) FROM datasets_datasetusage) as new_count,
    (SELECT count(*) FROM datasets_dataset_old) as old_count;

-- Validate foreign key integrity
SELECT 
    'orphaned_coverage_records' as check_name,
    count(*) as issues
FROM datasets_datasetcoverage dc
LEFT JOIN datasets_dataset d ON d.id = dc.dataset_id
WHERE d.id IS NULL;

SELECT 
    'orphaned_usage_records' as check_name,
    count(*) as issues
FROM datasets_datasetusage du
LEFT JOIN datasets_dataset d ON d.id = du.dataset_id
WHERE d.id IS NULL;

-- Phase 4: Performance optimisation
-- Apply indexes from indexes.sql after migration completes

-- Phase 5: Legacy cleanup (run only after validation passes)
-- DROP TABLE datasets_dataset_old CASCADE;