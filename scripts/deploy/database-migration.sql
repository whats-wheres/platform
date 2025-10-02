-- Production Database Migration Script for Database Normalisation
-- Data-only migration from legacy wide table to normalised 8-table structure
-- NOTE: Schema is created by Django migrations, this is data migration only
-- References: docs/database-normalisation/sql/normalised-schema.sql
--            gis_data_platform/api/datasets/models/normalised_schema.py

-- Begin transaction with savepoints for granular rollback capability
BEGIN;

-- Create savepoint for initial state
SAVEPOINT migration_start;

-- Set session configuration for optimal performance
SET work_mem = '256MB';
SET maintenance_work_mem = '1GB';
SET checkpoint_completion_target = 0.9;
SET wal_buffers = '64MB';

-- Ensure required extensions are available
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Create progress tracking table if it doesn't exist
CREATE TABLE IF NOT EXISTS migration_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    step_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('STARTED', 'COMPLETED', 'FAILED')),
    start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    end_time TIMESTAMP,
    records_processed INTEGER DEFAULT 0,
    error_message TEXT
);

-- Log migration start
INSERT INTO migration_progress (step_name, status) VALUES ('migration_start', 'STARTED');

-- Function to log progress (fixed parameter naming)
CREATE OR REPLACE FUNCTION log_progress(step_name_arg TEXT, status_arg TEXT, records_count INTEGER DEFAULT 0, error_msg TEXT DEFAULT NULL)
RETURNS VOID AS $$
BEGIN
    IF status_arg = 'STARTED' THEN
        INSERT INTO migration_progress (step_name, status, records_processed)
        VALUES (step_name_arg, status_arg, records_count);
    ELSE
        UPDATE migration_progress 
        SET status = status_arg, 
            end_time = CURRENT_TIMESTAMP,
            records_processed = COALESCE(records_count, records_processed),
            error_message = error_msg
        WHERE step_name = step_name_arg AND end_time IS NULL;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================  
-- PHASE 1: PREPARE LEGACY TABLE
-- ============================================================================

-- Rename existing legacy wide table to avoid naming conflicts with normalised schema
DO $$
BEGIN
    IF EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'datasets_dataset') THEN
        ALTER TABLE datasets_dataset RENAME TO datasets_dataset_legacy;
        RAISE NOTICE 'Renamed existing datasets_dataset to datasets_dataset_legacy';
    END IF;
END $$;

-- Log preparation completion
SELECT log_progress('legacy_preparation', 'COMPLETED');

-- ============================================================================
-- PHASE 2: DATA MIGRATION FUNCTIONS
-- ============================================================================

SELECT log_progress('data_migration', 'STARTED');

-- Count records to migrate
DO $$
DECLARE
    legacy_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO legacy_count FROM datasets_dataset_legacy;
    PERFORM log_progress('legacy_count_check', 'COMPLETED', legacy_count);
END $$;

-- Create UUID-based data transformation function
CREATE OR REPLACE FUNCTION migrate_legacy_dataset(legacy_record datasets_dataset_legacy)
RETURNS UUID AS $$
DECLARE
    new_dataset_id UUID;
    metadata_json JSONB;
    provider_name TEXT;
    source_identifier TEXT;
BEGIN
    -- Extract provider and source ID from legacy record
    provider_name := COALESCE(legacy_record.provider, 'legacy');
    source_identifier := COALESCE(legacy_record.source_id, legacy_record.id::text);
    
    -- Build metadata JSON from legacy fields
    metadata_json := jsonb_build_object(
        'keywords', CASE 
            WHEN legacy_record.keywords IS NOT NULL AND legacy_record.keywords != '' 
            THEN string_to_array(replace(legacy_record.keywords, ';', ','), ',')
            ELSE NULL
        END,
        'language', COALESCE(legacy_record.language, 'en'),
        'theme', legacy_record.theme,
        'topic_category', legacy_record.topic_category,
        'metadata_standard', legacy_record.metadata_standard,
        'metadata_language', COALESCE(legacy_record.metadata_language, 'en'),
        'character_set', COALESCE(legacy_record.character_set, 'utf8'),
        'hierarchy_level', COALESCE(legacy_record.hierarchy_level, 'dataset'),
        'maintenance_frequency', legacy_record.maintenance_frequency,
        'date_stamp', COALESCE(legacy_record.date_stamp, CURRENT_TIMESTAMP),
        'contact_info', CASE 
            WHEN legacy_record.contact_name IS NOT NULL OR legacy_record.contact_email IS NOT NULL
            THEN jsonb_build_object(
                'name', legacy_record.contact_name,
                'email', legacy_record.contact_email,
                'organisation', legacy_record.contact_organisation
            )
            ELSE NULL
        END,
        'license_info', CASE 
            WHEN legacy_record.license_name IS NOT NULL
            THEN jsonb_build_object(
                'name', legacy_record.license_name,
                'url', legacy_record.license_url,
                'text', legacy_record.license_text
            )
            ELSE NULL
        END
    );
    
    -- Insert core dataset record (UUID will be auto-generated)
    INSERT INTO datasets_dataset (
        title, description, provider, source_id,
        created_at, updated_at, is_active, search_vector
    ) VALUES (
        COALESCE(legacy_record.title, 'Untitled Dataset'),
        legacy_record.description,
        provider_name,
        source_identifier,
        COALESCE(legacy_record.created_at, CURRENT_TIMESTAMP),
        COALESCE(legacy_record.updated_at, CURRENT_TIMESTAMP),
        COALESCE(legacy_record.is_active, TRUE),
        to_tsvector('english', COALESCE(legacy_record.title, '') || ' ' || COALESCE(legacy_record.description, ''))
    ) RETURNING id INTO new_dataset_id;
    
    -- Insert metadata record
    INSERT INTO datasets_datasetmetadata (
        dataset_id, metadata, provider_specific_fields, harvest_metadata, updated_at
    ) VALUES (
        new_dataset_id,
        metadata_json,
        NULL, -- Provider-specific fields can be populated separately if needed
        NULL, -- Harvest metadata for future use
        CURRENT_TIMESTAMP
    );
    
    -- Insert coverage record if spatial data exists
    IF legacy_record.geometry IS NOT NULL OR legacy_record.bounding_box IS NOT NULL THEN
        INSERT INTO datasets_datasetcoverage (
            dataset_id, geometry, bbox, area_km2, centroid
        ) VALUES (
            new_dataset_id,
            legacy_record.geometry,
            CASE 
                WHEN legacy_record.bounding_box IS NOT NULL 
                THEN ST_GeomFromGeoJSON(legacy_record.bounding_box)::geometry(POLYGON, 4326)
                WHEN legacy_record.geometry IS NOT NULL
                THEN ST_Envelope(legacy_record.geometry)
                ELSE NULL
            END,
            CASE 
                WHEN legacy_record.geometry IS NOT NULL 
                THEN ST_Area(ST_Transform(legacy_record.geometry, 3857)) / 1000000.0 -- Convert to km²
                ELSE NULL
            END,
            CASE 
                WHEN legacy_record.geometry IS NOT NULL
                THEN ST_Centroid(legacy_record.geometry)
                ELSE NULL
            END
        );
    END IF;
    
    -- Insert usage metrics record
    INSERT INTO datasets_datasetusage (
        dataset_id, view_count, download_count, last_accessed, 
        popularity_score, updated_at
    ) VALUES (
        new_dataset_id,
        COALESCE(legacy_record.view_count, 0),
        COALESCE(legacy_record.download_count, 0),
        legacy_record.last_accessed,
        COALESCE(legacy_record.popularity_score, 0.0),
        CURRENT_TIMESTAMP
    );
    
    -- Insert endpoint records if format information exists
    IF legacy_record.format_name IS NOT NULL OR legacy_record.download_url IS NOT NULL THEN
        INSERT INTO datasets_datasetendpoint (
            dataset_id, endpoint_type, url, format_type, access_method,
            is_primary, is_active, created_at
        ) VALUES (
            new_dataset_id,
            'download',
            COALESCE(legacy_record.download_url, legacy_record.service_url),
            legacy_record.format_name,
            CASE 
                WHEN legacy_record.service_type IS NOT NULL THEN legacy_record.service_type
                ELSE 'http'
            END,
            TRUE,
            TRUE,
            CURRENT_TIMESTAMP
        );
    END IF;
    
    RETURN new_dataset_id;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- PHASE 3: EXECUTE DATA MIGRATION
-- ============================================================================

-- Create savepoint before data migration
SAVEPOINT data_migration_start;

SELECT log_progress('dataset_migration', 'STARTED');

-- Migrate all legacy datasets using the UUID function
DO $$
DECLARE
    legacy_record datasets_dataset_legacy%ROWTYPE;
    migrated_count INTEGER := 0;
    error_count INTEGER := 0;
    batch_size INTEGER := 100;
    total_count INTEGER;
    new_id UUID;
BEGIN
    SELECT COUNT(*) INTO total_count FROM datasets_dataset_legacy;
    
    FOR legacy_record IN 
        SELECT * FROM datasets_dataset_legacy ORDER BY created_at
    LOOP
        BEGIN
            -- Migrate the record
            SELECT migrate_legacy_dataset(legacy_record) INTO new_id;
            migrated_count := migrated_count + 1;
            
            -- Log progress in batches
            IF migrated_count % batch_size = 0 THEN
                RAISE NOTICE 'Migrated % of % records', migrated_count, total_count;
            END IF;
            
        EXCEPTION WHEN OTHERS THEN
            error_count := error_count + 1;
            RAISE NOTICE 'Error migrating record ID %: %', legacy_record.id, SQLERRM;
            
            -- Log the error but continue
            INSERT INTO migration_progress (step_name, status, records_processed, error_message)
            VALUES ('migration_error', 'FAILED', legacy_record.id, SQLERRM);
        END;
    END LOOP;
    
    RAISE NOTICE 'Data migration completed: % migrated, % errors', migrated_count, error_count;
    PERFORM log_progress('dataset_migration', 'COMPLETED', migrated_count);
END $$;

-- ============================================================================
-- PHASE 4: POST-MIGRATION VALIDATION
-- ============================================================================

SELECT log_progress('validation', 'STARTED');

-- Validate record counts
DO $$
DECLARE
    legacy_count INTEGER;
    migrated_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO legacy_count FROM datasets_dataset_legacy;
    SELECT COUNT(*) INTO migrated_count FROM datasets_dataset;
    
    IF legacy_count = migrated_count THEN
        PERFORM log_progress('record_count_validation', 'COMPLETED', migrated_count);
    ELSE
        PERFORM log_progress('record_count_validation', 'FAILED', migrated_count, 
                           format('Mismatch: %s legacy vs %s migrated', legacy_count, migrated_count));
    END IF;
END $$;

-- Validate referential integrity
DO $$
DECLARE
    orphaned_metadata INTEGER;
    orphaned_coverage INTEGER;
    orphaned_usage INTEGER;
BEGIN
    -- Check for orphaned metadata records
    SELECT COUNT(*) INTO orphaned_metadata
    FROM datasets_datasetmetadata dm
    LEFT JOIN datasets_dataset d ON dm.dataset_id = d.id
    WHERE d.id IS NULL;
    
    -- Check for orphaned coverage records  
    SELECT COUNT(*) INTO orphaned_coverage
    FROM datasets_datasetcoverage dc
    LEFT JOIN datasets_dataset d ON dc.dataset_id = d.id
    WHERE d.id IS NULL;
    
    -- Check for orphaned usage records
    SELECT COUNT(*) INTO orphaned_usage
    FROM datasets_datasetusage du
    LEFT JOIN datasets_dataset d ON du.dataset_id = d.id
    WHERE d.id IS NULL;
    
    IF orphaned_metadata = 0 AND orphaned_coverage = 0 AND orphaned_usage = 0 THEN
        PERFORM log_progress('referential_integrity_validation', 'COMPLETED');
    ELSE
        PERFORM log_progress('referential_integrity_validation', 'FAILED', 0,
                           format('Orphaned records: metadata=%s, coverage=%s, usage=%s', 
                                  orphaned_metadata, orphaned_coverage, orphaned_usage));
    END IF;
END $$;

-- ============================================================================
-- PHASE 5: OPTIMISATION
-- ============================================================================

SELECT log_progress('optimisation', 'STARTED');

-- Update statistics for query optimiser
ANALYZE datasets_dataset;
ANALYZE datasets_datasetmetadata;
ANALYZE datasets_datasetcoverage;
ANALYZE datasets_datasetusage;
ANALYZE datasets_datasetendpoint;

-- Log optimisation completion
SELECT log_progress('optimisation', 'COMPLETED');

-- ============================================================================
-- FINAL STEPS
-- ============================================================================

-- Clean up migration functions (keep log_progress for monitoring)
DROP FUNCTION IF EXISTS migrate_legacy_dataset(datasets_dataset_legacy);

-- Log migration completion
SELECT log_progress('migration_complete', 'COMPLETED');

-- Create savepoint after successful migration
SAVEPOINT migration_complete;

-- Commit the transaction
COMMIT;

-- Final success message
SELECT 'Data migration completed successfully!' as status,
       (SELECT COUNT(*) FROM datasets_dataset) as datasets_migrated,
       (SELECT COUNT(*) FROM datasets_datasetmetadata) as metadata_records,
       (SELECT COUNT(*) FROM datasets_datasetcoverage) as coverage_records,
       (SELECT COUNT(*) FROM datasets_datasetusage) as usage_records;