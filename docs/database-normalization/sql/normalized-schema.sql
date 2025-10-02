-- Normalised Database Schema for GIS Data Platform
-- Complete DDL for 8-table architecture

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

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