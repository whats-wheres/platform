-- Performance Indexes for Normalised Database Schema
-- Run after migration completes and data validation passes

-- Core dataset indexes
CREATE INDEX CONCURRENTLY idx_dataset_provider ON datasets_dataset (provider);
CREATE INDEX CONCURRENTLY idx_dataset_is_active ON datasets_dataset (is_active) WHERE is_active = TRUE;
CREATE INDEX CONCURRENTLY idx_dataset_search_vector ON datasets_dataset USING GIN (search_vector);
CREATE INDEX CONCURRENTLY idx_dataset_created_at ON datasets_dataset (created_at DESC);
CREATE INDEX CONCURRENTLY idx_dataset_updated_at ON datasets_dataset (updated_at DESC);

-- Spatial indexes
CREATE INDEX CONCURRENTLY idx_coverage_geometry ON datasets_datasetcoverage USING GIST (geometry);
CREATE INDEX CONCURRENTLY idx_coverage_bbox ON datasets_datasetcoverage USING GIST (bbox);
CREATE INDEX CONCURRENTLY idx_coverage_centroid ON datasets_datasetcoverage USING GIST (centroid);
CREATE INDEX CONCURRENTLY idx_coverage_area ON datasets_datasetcoverage (area_km2 DESC) WHERE area_km2 IS NOT NULL;

-- Country relationship indexes
CREATE INDEX CONCURRENTLY idx_dataset_country_dataset ON datasets_datasetcountry (dataset_id);
CREATE INDEX CONCURRENTLY idx_dataset_country_country ON datasets_datasetcountry (country_id);
CREATE INDEX CONCURRENTLY idx_dataset_country_coverage ON datasets_datasetcountry (coverage_percentage DESC);
CREATE INDEX CONCURRENTLY idx_dataset_country_auto_detected ON datasets_datasetcountry (auto_detected);
CREATE INDEX CONCURRENTLY idx_dataset_country_confidence ON datasets_datasetcountry (detection_confidence DESC) WHERE detection_confidence IS NOT NULL;

-- Usage statistics indexes
CREATE INDEX CONCURRENTLY idx_usage_popularity ON datasets_datasetusage (popularity_score DESC);
CREATE INDEX CONCURRENTLY idx_usage_last_accessed ON datasets_datasetusage (last_accessed DESC) WHERE last_accessed IS NOT NULL;
CREATE INDEX CONCURRENTLY idx_usage_view_count ON datasets_datasetusage (view_count DESC);
CREATE INDEX CONCURRENTLY idx_usage_download_count ON datasets_datasetusage (download_count DESC);

-- Metadata indexes (JSONB)
CREATE INDEX CONCURRENTLY idx_metadata_jsonb ON datasets_datasetmetadata USING GIN (metadata);
CREATE INDEX CONCURRENTLY idx_metadata_provider_fields ON datasets_datasetmetadata USING GIN (provider_specific_fields);
CREATE INDEX CONCURRENTLY idx_metadata_harvest ON datasets_datasetmetadata USING GIN (harvest_metadata);

-- Endpoint indexes
CREATE INDEX CONCURRENTLY idx_endpoint_dataset ON datasets_datasetendpoint (dataset_id);
CREATE INDEX CONCURRENTLY idx_endpoint_type ON datasets_datasetendpoint (endpoint_type);
CREATE INDEX CONCURRENTLY idx_endpoint_is_primary ON datasets_datasetendpoint (is_primary) WHERE is_primary = TRUE;
CREATE INDEX CONCURRENTLY idx_endpoint_is_active ON datasets_datasetendpoint (is_active) WHERE is_active = TRUE;
CREATE INDEX CONCURRENTLY idx_endpoint_url_hash ON datasets_datasetendpoint (md5(url));

-- Country reference indexes
CREATE INDEX CONCURRENTLY idx_country_alpha_3 ON datasets_country (alpha_3);
CREATE INDEX CONCURRENTLY idx_country_alpha_2 ON datasets_country (alpha_2) WHERE alpha_2 IS NOT NULL;
CREATE INDEX CONCURRENTLY idx_country_geometry ON datasets_country USING GIST (geometry) WHERE geometry IS NOT NULL;
CREATE INDEX CONCURRENTLY idx_country_name ON datasets_country (name);

-- Classification indexes
CREATE INDEX CONCURRENTLY idx_classification_scheme ON datasets_classification (scheme);
CREATE INDEX CONCURRENTLY idx_classification_code ON datasets_classification (code);
CREATE INDEX CONCURRENTLY idx_classification_scheme_code ON datasets_classification (scheme, code);
CREATE INDEX CONCURRENTLY idx_classification_parent ON datasets_classification (parent_id) WHERE parent_id IS NOT NULL;
CREATE INDEX CONCURRENTLY idx_classification_is_active ON datasets_classification (is_active) WHERE is_active = TRUE;

-- Dataset classification relationship indexes
CREATE INDEX CONCURRENTLY idx_dataset_classification_dataset ON datasets_datasetclassification (dataset_id);
CREATE INDEX CONCURRENTLY idx_dataset_classification_class ON datasets_datasetclassification (classification_id);
CREATE INDEX CONCURRENTLY idx_dataset_classification_confidence ON datasets_datasetclassification (confidence_score DESC) WHERE confidence_score IS NOT NULL;
CREATE INDEX CONCURRENTLY idx_dataset_classification_auto ON datasets_datasetclassification (auto_assigned);
CREATE INDEX CONCURRENTLY idx_dataset_classification_assigned ON datasets_datasetclassification (assigned_at DESC);

-- Composite indexes for common query patterns
CREATE INDEX CONCURRENTLY idx_dataset_provider_active ON datasets_dataset (provider, is_active) WHERE is_active = TRUE;
CREATE INDEX CONCURRENTLY idx_country_coverage_dataset ON datasets_datasetcountry (coverage_percentage DESC, dataset_id);
CREATE INDEX CONCURRENTLY idx_classification_confidence_dataset ON datasets_datasetclassification (confidence_score DESC, dataset_id) WHERE confidence_score IS NOT NULL;

-- Search vector maintenance trigger
CREATE OR REPLACE FUNCTION update_dataset_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector := to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.description, ''));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_search_vector
    BEFORE INSERT OR UPDATE ON datasets_dataset
    FOR EACH ROW
    EXECUTE FUNCTION update_dataset_search_vector();

-- Usage statistics update trigger
CREATE OR REPLACE FUNCTION update_usage_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_usage_timestamp
    BEFORE UPDATE ON datasets_datasetusage
    FOR EACH ROW
    EXECUTE FUNCTION update_usage_updated_at();