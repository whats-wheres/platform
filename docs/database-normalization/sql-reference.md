# SQL Reference for Normalised Database Schema

## Complete Schema DDL

### Core Tables

```sql
-- Core dataset table
CREATE TABLE datasets_dataset (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    description TEXT,
    provider VARCHAR(100) NOT NULL,
    source_id VARCHAR(200) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    search_vector TSVECTOR,
    CONSTRAINT uk_dataset_provider_source UNIQUE (provider, source_id)
);

-- Spatial coverage table
CREATE TABLE datasets_datasetcoverage (
    dataset_id UUID PRIMARY KEY REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    geometry GEOMETRY(GEOMETRY, 4326),
    bbox GEOMETRY(POLYGON, 4326),
    area_km2 DECIMAL(15, 6),
    centroid GEOMETRY(POINT, 4326)
);

-- Country relationships
CREATE TABLE datasets_datasetcountry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    country_id UUID NOT NULL REFERENCES datasets_country(id) ON DELETE CASCADE,
    coverage_percentage DECIMAL(5, 2) CHECK (coverage_percentage >= 0 AND coverage_percentage <= 100),
    auto_detected BOOLEAN DEFAULT FALSE,
    detection_confidence DECIMAL(4, 3) CHECK (detection_confidence >= 0 AND detection_confidence <= 1),
    CONSTRAINT uk_dataset_country UNIQUE (dataset_id, country_id)
);

-- Usage statistics table
CREATE TABLE datasets_datasetusage (
    dataset_id UUID PRIMARY KEY REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    view_count INTEGER DEFAULT 0,
    download_count INTEGER DEFAULT 0,
    last_accessed TIMESTAMP WITH TIME ZONE,
    popularity_score DECIMAL(10, 4) DEFAULT 0.0,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Provider-specific metadata
CREATE TABLE datasets_datasetmetadata (
    dataset_id UUID PRIMARY KEY REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    metadata JSONB,
    provider_specific_fields JSONB,
    harvest_metadata JSONB,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Dataset access endpoints
CREATE TABLE datasets_datasetendpoint (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    endpoint_type VARCHAR(50) NOT NULL,
    url VARCHAR(2000) NOT NULL,
    format_type VARCHAR(100),
    access_method VARCHAR(100),
    is_primary BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_dataset_endpoint_url UNIQUE (dataset_id, url)
);

-- Reference table for countries
CREATE TABLE datasets_country (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    alpha_2 CHAR(2) UNIQUE,
    alpha_3 CHAR(3) UNIQUE NOT NULL,
    name VARCHAR(200) NOT NULL,
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Classification taxonomy
CREATE TABLE datasets_classification (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scheme VARCHAR(100) NOT NULL,
    code VARCHAR(100) NOT NULL,
    label VARCHAR(500) NOT NULL,
    description TEXT,
    parent_id UUID REFERENCES datasets_classification(id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_classification_scheme_code UNIQUE (scheme, code)
);

-- Dataset classification relationships
CREATE TABLE datasets_datasetclassification (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    classification_id UUID NOT NULL REFERENCES datasets_classification(id) ON DELETE CASCADE,
    confidence_score DECIMAL(4, 3) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    auto_assigned BOOLEAN DEFAULT FALSE,
    validated_by VARCHAR(100),
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_dataset_classification UNIQUE (dataset_id, classification_id)
);
```

### Optimised Indexes

```sql
-- Core dataset indexes
CREATE INDEX idx_dataset_provider ON datasets_dataset (provider);
CREATE INDEX idx_dataset_is_active ON datasets_dataset (is_active) WHERE is_active = TRUE;
CREATE INDEX idx_dataset_search_vector ON datasets_dataset USING GIN (search_vector);

-- Spatial indexes
CREATE INDEX idx_coverage_geometry ON datasets_datasetcoverage USING GIST (geometry);
CREATE INDEX idx_coverage_bbox ON datasets_datasetcoverage USING GIST (bbox);

-- Relationship indexes
CREATE INDEX idx_dataset_country_dataset ON datasets_datasetcountry (dataset_id);
CREATE INDEX idx_dataset_country_country ON datasets_datasetcountry (country_id);
CREATE INDEX idx_dataset_country_coverage ON datasets_datasetcountry (coverage_percentage DESC);
CREATE INDEX idx_dataset_country_auto_detected ON datasets_datasetcountry (auto_detected);

-- Usage statistics indexes
CREATE INDEX idx_usage_popularity ON datasets_datasetusage (popularity_score DESC);
CREATE INDEX idx_usage_last_accessed ON datasets_datasetusage (last_accessed DESC);
CREATE INDEX idx_usage_view_count ON datasets_datasetusage (view_count DESC);

-- Metadata indexes
CREATE INDEX idx_metadata_jsonb ON datasets_datasetmetadata USING GIN (metadata);
CREATE INDEX idx_metadata_provider_fields ON datasets_datasetmetadata USING GIN (provider_specific_fields);

-- Endpoint indexes
CREATE INDEX idx_endpoint_dataset ON datasets_datasetendpoint (dataset_id);
CREATE INDEX idx_endpoint_type ON datasets_datasetendpoint (endpoint_type);
CREATE INDEX idx_endpoint_is_primary ON datasets_datasetendpoint (is_primary) WHERE is_primary = TRUE;
CREATE INDEX idx_endpoint_is_active ON datasets_datasetendpoint (is_active) WHERE is_active = TRUE;

-- Country indexes
CREATE INDEX idx_country_alpha_3 ON datasets_country (alpha_3);
CREATE INDEX idx_country_alpha_2 ON datasets_country (alpha_2);
CREATE INDEX idx_country_geometry ON datasets_country USING GIST (geometry);

-- Classification indexes
CREATE INDEX idx_classification_scheme ON datasets_classification (scheme);
CREATE INDEX idx_classification_code ON datasets_classification (code);
CREATE INDEX idx_classification_scheme_code ON datasets_classification (scheme, code);
CREATE INDEX idx_classification_parent ON datasets_classification (parent_id);
CREATE INDEX idx_classification_is_active ON datasets_classification (is_active) WHERE is_active = TRUE;

-- Dataset classification indexes
CREATE INDEX idx_dataset_classification_dataset ON datasets_datasetclassification (dataset_id);
CREATE INDEX idx_dataset_classification_class ON datasets_datasetclassification (classification_id);
CREATE INDEX idx_dataset_classification_confidence ON datasets_datasetclassification (confidence_score DESC);
CREATE INDEX idx_dataset_classification_auto ON datasets_datasetclassification (auto_assigned);
```

## Common Query Patterns

### Dataset Retrieval with Relationships

```sql
-- Get dataset with all related data
SELECT 
    d.id,
    d.title,
    d.provider,
    array_agg(DISTINCT c.alpha_3) as countries_covered,
    dc.area_km2,
    du.view_count
FROM datasets_dataset d
LEFT JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
LEFT JOIN datasets_datasetusage du ON d.id = du.dataset_id
LEFT JOIN datasets_datasetcountry dcn ON d.id = dcn.dataset_id
LEFT JOIN datasets_country c ON dcn.country_id = c.id
WHERE d.is_active = TRUE
GROUP BY d.id, d.title, d.provider, dc.area_km2, du.view_count
LIMIT 50;
```

### Country Filtering (High Performance)

```sql
-- Find datasets covering specific countries with coverage percentage
SELECT DISTINCT 
    d.id,
    d.title,
    dcn.coverage_percentage
FROM datasets_dataset d
JOIN datasets_datasetcountry dcn ON d.id = dcn.dataset_id
JOIN datasets_country c ON dcn.country_id = c.id
WHERE c.alpha_3 = 'GBR'
  AND dcn.coverage_percentage >= 50.0
  AND d.is_active = TRUE
ORDER BY dcn.coverage_percentage DESC;
```

### Spatial Queries

```sql
-- Point intersection with datasets
SELECT 
    d.id,
    d.title,
    ST_Distance(dc.centroid, ST_GeomFromText('POINT(-2.5 53.4)', 4326)) / 1000 as distance_km
FROM datasets_dataset d
JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
WHERE ST_Contains(dc.geometry, ST_GeomFromText('POINT(-2.5 53.4)', 4326))
ORDER BY distance_km;

-- Bounding box intersection
SELECT 
    d.id,
    d.title,
    dc.area_km2
FROM datasets_dataset d
JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
WHERE ST_Intersects(
    dc.geometry, 
    ST_GeomFromText('POLYGON((-1 51, 0 51, 0 52, -1 52, -1 51))', 4326)
)
ORDER BY dc.area_km2 DESC;
```

## Performance Queries

### Index Usage Analysis

```sql
-- Monitor index effectiveness
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size,
    CASE 
        WHEN idx_scan = 0 THEN 'Unused'
        WHEN idx_tup_read / GREATEST(idx_tup_fetch, 1) > 100 THEN 'Inefficient'
        ELSE 'Good'
    END as status
FROM pg_stat_user_indexes
WHERE schemaname = 'public' 
AND tablename LIKE 'datasets_%'
ORDER BY idx_scan DESC;
```

### Table Statistics

```sql
-- Comprehensive table statistics
SELECT 
    schemaname,
    tablename,
    n_tup_ins as inserts,
    n_tup_upd as updates,
    n_tup_del as deletes,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as total_size
FROM pg_stat_user_tables
WHERE schemaname = 'public'
AND tablename LIKE 'datasets_%'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

## Maintenance Queries

### VACUUM and ANALYZE

```sql
-- Optimal maintenance sequence
VACUUM (VERBOSE, ANALYZE) datasets_dataset;
VACUUM (VERBOSE, ANALYZE) datasets_datasetcoverage;
VACUUM (VERBOSE, ANALYZE) datasets_datasetcountry;
VACUUM (VERBOSE, ANALYZE) datasets_datasetclassification;

-- For heavily updated tables, consider more frequent maintenance
VACUUM (VERBOSE, ANALYZE) datasets_datasetusage;
```

### Data Integrity Validation

```sql
-- Check for orphaned records
SELECT 'DatasetCoverage orphans' as issue, count(*) as count
FROM datasets_datasetcoverage dc
LEFT JOIN datasets_dataset d ON dc.dataset_id = d.id
WHERE d.id IS NULL

UNION ALL

SELECT 'DatasetCountry orphans', count(*)
FROM datasets_datasetcountry dcn
LEFT JOIN datasets_dataset d ON dcn.dataset_id = d.id
WHERE d.id IS NULL;
```

This SQL reference provides the essential queries for working with the normalised schema efficiently.