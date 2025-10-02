-- Data validation functions for ensuring migration quality and ongoing data integrity
-- These functions validate migrated data and identify potential issues

-- Function to validate dataset migration completeness
CREATE OR REPLACE FUNCTION validate_dataset_migration()
RETURNS TABLE(
    validation_type VARCHAR(50),
    total_original INTEGER,
    total_migrated INTEGER,
    missing_count INTEGER,
    migration_percent DOUBLE PRECISION,
    validation_status VARCHAR(10)
) AS $$
BEGIN
    -- Validate basic dataset migration
    RETURN QUERY
    SELECT 
        'datasets'::VARCHAR(50) as validation_type,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset) as total_original,
        (SELECT COUNT(*)::INTEGER FROM dataset) as total_migrated,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset) - 
        (SELECT COUNT(*)::INTEGER FROM dataset) as missing_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset) > 0
            THEN (SELECT COUNT(*) FROM dataset)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset) * 100
            ELSE 0
        END as migration_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset) = (SELECT COUNT(*) FROM dataset)
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status;
        
    -- Validate dataset coverage migration
    RETURN QUERY
    SELECT 
        'dataset_coverage'::VARCHAR(50) as validation_type,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE bbox_north IS NOT NULL 
           AND bbox_south IS NOT NULL
           AND bbox_east IS NOT NULL
           AND bbox_west IS NOT NULL) as total_original,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as total_migrated,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE bbox_north IS NOT NULL 
           AND bbox_south IS NOT NULL
           AND bbox_east IS NOT NULL
           AND bbox_west IS NOT NULL) - 
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as missing_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE bbox_north IS NOT NULL 
                    AND bbox_south IS NOT NULL
                    AND bbox_east IS NOT NULL
                    AND bbox_west IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE bbox_north IS NOT NULL 
                    AND bbox_south IS NOT NULL
                    AND bbox_east IS NOT NULL
                    AND bbox_west IS NOT NULL) * 100
            ELSE 100
        END as migration_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE bbox_north IS NOT NULL 
                    AND bbox_south IS NOT NULL
                    AND bbox_east IS NOT NULL
                    AND bbox_west IS NOT NULL) <= 
                 (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL)
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status;
        
    -- Validate country relationships
    RETURN QUERY
    SELECT 
        'dataset_countries'::VARCHAR(50) as validation_type,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE countries_covered IS NOT NULL AND array_length(countries_covered, 1) > 0) as total_original,
        (SELECT COUNT(DISTINCT dataset_id)::INTEGER FROM dataset_country) as total_migrated,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE countries_covered IS NOT NULL AND array_length(countries_covered, 1) > 0) - 
        (SELECT COUNT(DISTINCT dataset_id)::INTEGER FROM dataset_country) as missing_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE countries_covered IS NOT NULL AND array_length(countries_covered, 1) > 0) > 0
            THEN (SELECT COUNT(DISTINCT dataset_id) FROM dataset_country)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE countries_covered IS NOT NULL AND array_length(countries_covered, 1) > 0) * 100
            ELSE 100
        END as migration_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE countries_covered IS NOT NULL AND array_length(countries_covered, 1) > 0) <= 
                 (SELECT COUNT(DISTINCT dataset_id) FROM dataset_country)
            THEN 'PASS'::VARCHAR(10)
            ELSE 'REVIEW'::VARCHAR(10)
        END as validation_status;
        
    -- Validate classifications
    RETURN QUERY
    SELECT 
        'dataset_classifications'::VARCHAR(50) as validation_type,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE (topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0)
            OR (inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0)
            OR (themes IS NOT NULL AND array_length(themes, 1) > 0)
            OR (keywords IS NOT NULL AND array_length(keywords, 1) > 0)) as total_original,
        (SELECT COUNT(DISTINCT dataset_id)::INTEGER FROM dataset_classification) as total_migrated,
        (SELECT COUNT(*)::INTEGER FROM datasets_dataset 
         WHERE (topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0)
            OR (inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0)
            OR (themes IS NOT NULL AND array_length(themes, 1) > 0)
            OR (keywords IS NOT NULL AND array_length(keywords, 1) > 0)) - 
        (SELECT COUNT(DISTINCT dataset_id)::INTEGER FROM dataset_classification) as missing_count,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE (topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0)
                     OR (inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0)
                     OR (themes IS NOT NULL AND array_length(themes, 1) > 0)
                     OR (keywords IS NOT NULL AND array_length(keywords, 1) > 0)) > 0
            THEN (SELECT COUNT(DISTINCT dataset_id) FROM dataset_classification)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE (topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0)
                     OR (inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0)
                     OR (themes IS NOT NULL AND array_length(themes, 1) > 0)
                     OR (keywords IS NOT NULL AND array_length(keywords, 1) > 0)) * 100
            ELSE 100
        END as migration_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_dataset 
                  WHERE (topic_categories IS NOT NULL AND array_length(topic_categories, 1) > 0)
                     OR (inspire_themes IS NOT NULL AND array_length(inspire_themes, 1) > 0)
                     OR (themes IS NOT NULL AND array_length(themes, 1) > 0)
                     OR (keywords IS NOT NULL AND array_length(keywords, 1) > 0)) <= 
                 (SELECT COUNT(DISTINCT dataset_id) FROM dataset_classification)
            THEN 'PASS'::VARCHAR(10)
            ELSE 'REVIEW'::VARCHAR(10)
        END as validation_status;
END
$$ LANGUAGE plpgsql;

-- Function to validate spatial data integrity
CREATE OR REPLACE FUNCTION validate_spatial_data_integrity()
RETURNS TABLE(
    validation_check VARCHAR(50),
    datasets_checked INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    sample_dataset_ids TEXT[]
) AS $$
BEGIN
    -- Check for NULL or empty geometries
    RETURN QUERY
    SELECT 
        'null_empty_geometries'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage) as datasets_checked,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage 
         WHERE geometry IS NULL OR ST_IsEmpty(geometry)) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage) > 0
            THEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NULL OR ST_IsEmpty(geometry))::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_coverage) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NULL OR ST_IsEmpty(geometry)) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT dataset_id::TEXT 
            FROM dataset_coverage 
            WHERE geometry IS NULL OR ST_IsEmpty(geometry)
            LIMIT 5
        ) as sample_dataset_ids;
        
    -- Check for invalid geometries
    RETURN QUERY
    SELECT 
        'invalid_geometries'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as datasets_checked,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage 
         WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry))::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT dataset_id::TEXT 
            FROM dataset_coverage 
            WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)
            LIMIT 5
        ) as sample_dataset_ids;
        
    -- Check for geometries with wrong SRID
    RETURN QUERY
    SELECT 
        'wrong_srid_geometries'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as datasets_checked,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage 
         WHERE geometry IS NOT NULL AND ST_SRID(geometry) != 4326) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND ST_SRID(geometry) != 4326)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND ST_SRID(geometry) != 4326) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT dataset_id::TEXT 
            FROM dataset_coverage 
            WHERE geometry IS NOT NULL AND ST_SRID(geometry) != 4326
            LIMIT 5
        ) as sample_dataset_ids;
        
    -- Check for overly complex geometries (high vertex count)
    RETURN QUERY
    SELECT 
        'complex_geometries'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage WHERE geometry IS NOT NULL) as datasets_checked,
        (SELECT COUNT(*)::INTEGER FROM dataset_coverage 
         WHERE geometry IS NOT NULL AND ST_NPoints(geometry) > 10000) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND ST_NPoints(geometry) > 10000)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_coverage 
                  WHERE geometry IS NOT NULL AND ST_NPoints(geometry) > 10000) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'INFO'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT dataset_id::TEXT 
            FROM dataset_coverage 
            WHERE geometry IS NOT NULL AND ST_NPoints(geometry) > 10000
            ORDER BY ST_NPoints(geometry) DESC
            LIMIT 5
        ) as sample_dataset_ids;
END
$$ LANGUAGE plpgsql;

-- Function to validate country code consistency
CREATE OR REPLACE FUNCTION validate_country_code_consistency()
RETURNS TABLE(
    validation_check VARCHAR(50),
    total_records INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    issue_details TEXT[]
) AS $$
BEGIN
    -- Check for missing alpha2 codes in country table
    RETURN QUERY
    SELECT 
        'missing_alpha2_codes'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM country) as total_records,
        (SELECT COUNT(*)::INTEGER FROM country WHERE alpha2 IS NULL OR alpha2 = '') as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM country) > 0
            THEN (SELECT COUNT(*) FROM country WHERE alpha2 IS NULL OR alpha2 = '')::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM country) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM country WHERE alpha2 IS NULL OR alpha2 = '') = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Country: ' || COALESCE(name, 'Unknown') || ' (code: ' || COALESCE(code, 'NULL') || ')'
            FROM country 
            WHERE alpha2 IS NULL OR alpha2 = ''
            LIMIT 10
        ) as issue_details;
        
    -- Check for orphaned dataset_country relationships
    RETURN QUERY
    SELECT 
        'orphaned_dataset_countries'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_country) as total_records,
        (SELECT COUNT(*)::INTEGER FROM dataset_country dc
         LEFT JOIN dataset d ON dc.dataset_id = d.id
         LEFT JOIN country c ON dc.country_id = c.code
         WHERE d.id IS NULL OR c.code IS NULL) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_country) > 0
            THEN (SELECT COUNT(*) FROM dataset_country dc
                  LEFT JOIN dataset d ON dc.dataset_id = d.id
                  LEFT JOIN country c ON dc.country_id = c.code
                  WHERE d.id IS NULL OR c.code IS NULL)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_country) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_country dc
                  LEFT JOIN dataset d ON dc.dataset_id = d.id
                  LEFT JOIN country c ON dc.country_id = c.code
                  WHERE d.id IS NULL OR c.code IS NULL) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset: ' || COALESCE(dc.dataset_id::TEXT, 'NULL') || 
                   ' -> Country: ' || COALESCE(dc.country_id, 'NULL')
            FROM dataset_country dc
            LEFT JOIN dataset d ON dc.dataset_id = d.id
            LEFT JOIN country c ON dc.country_id = c.code
            WHERE d.id IS NULL OR c.code IS NULL
            LIMIT 10
        ) as issue_details;
        
    -- Check for GlobalGazetteer country code mismatches
    RETURN QUERY
    SELECT 
        'gazetteer_country_mismatches'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM datasets_globalgazetteer WHERE country_code IS NOT NULL) as total_records,
        (SELECT COUNT(*)::INTEGER FROM datasets_globalgazetteer g
         LEFT JOIN country c ON g.country_code = c.alpha2
         WHERE g.country_code IS NOT NULL AND c.alpha2 IS NULL) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_globalgazetteer WHERE country_code IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM datasets_globalgazetteer g
                  LEFT JOIN country c ON g.country_code = c.alpha2
                  WHERE g.country_code IS NOT NULL AND c.alpha2 IS NULL)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM datasets_globalgazetteer WHERE country_code IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM datasets_globalgazetteer g
                  LEFT JOIN country c ON g.country_code = c.alpha2
                  WHERE g.country_code IS NOT NULL AND c.alpha2 IS NULL) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT DISTINCT 'Country code: ' || g.country_code || 
                   ' (found ' || COUNT(*) || ' places)'
            FROM datasets_globalgazetteer g
            LEFT JOIN country c ON g.country_code = c.alpha2
            WHERE g.country_code IS NOT NULL AND c.alpha2 IS NULL
            GROUP BY g.country_code
            ORDER BY COUNT(*) DESC
            LIMIT 10
        ) as issue_details;
END
$$ LANGUAGE plpgsql;

-- Function to validate endpoint data quality
CREATE OR REPLACE FUNCTION validate_endpoint_data_quality()
RETURNS TABLE(
    validation_check VARCHAR(50),
    total_endpoints INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    sample_issues TEXT[]
) AS $$
BEGIN
    -- Check for invalid URLs
    RETURN QUERY
    SELECT 
        'invalid_urls'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint) as total_endpoints,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint 
         WHERE url IS NOT NULL AND NOT (url ~ '^(https?|ftp)://.+')) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint) > 0
            THEN (SELECT COUNT(*) FROM dataset_endpoint 
                  WHERE url IS NOT NULL AND NOT (url ~ '^(https?|ftp)://.+'))::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_endpoint) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint 
                  WHERE url IS NOT NULL AND NOT (url ~ '^(https?|ftp)://.+')) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset: ' || dataset_id::TEXT || ' - URL: ' || LEFT(url, 50) || '...'
            FROM dataset_endpoint 
            WHERE url IS NOT NULL AND NOT (url ~ '^(https?|ftp)://.+')
            LIMIT 5
        ) as sample_issues;
        
    -- Check for missing endpoint types
    RETURN QUERY
    SELECT 
        'missing_endpoint_types'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint) as total_endpoints,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint 
         WHERE method IS NULL OR method = '') as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint) > 0
            THEN (SELECT COUNT(*) FROM dataset_endpoint 
                  WHERE method IS NULL OR method = '')::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_endpoint) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint 
                  WHERE method IS NULL OR method = '') = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset: ' || dataset_id::TEXT || ' - URL: ' || COALESCE(LEFT(url, 30), 'NULL') || '...'
            FROM dataset_endpoint 
            WHERE method IS NULL OR method = ''
            LIMIT 5
        ) as sample_issues;
        
    -- Check for orphaned endpoints
    RETURN QUERY
    SELECT 
        'orphaned_endpoints'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint) as total_endpoints,
        (SELECT COUNT(*)::INTEGER FROM dataset_endpoint de
         LEFT JOIN dataset d ON de.dataset_id = d.id
         WHERE d.id IS NULL) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint) > 0
            THEN (SELECT COUNT(*) FROM dataset_endpoint de
                  LEFT JOIN dataset d ON de.dataset_id = d.id
                  WHERE d.id IS NULL)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_endpoint) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_endpoint de
                  LEFT JOIN dataset d ON de.dataset_id = d.id
                  WHERE d.id IS NULL) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Endpoint ID: ' || de.id::TEXT || ' - Dataset ID: ' || COALESCE(de.dataset_id::TEXT, 'NULL')
            FROM dataset_endpoint de
            LEFT JOIN dataset d ON de.dataset_id = d.id
            WHERE d.id IS NULL
            LIMIT 5
        ) as sample_issues;
END
$$ LANGUAGE plpgsql;

-- Function to validate classification data quality
CREATE OR REPLACE FUNCTION validate_classification_data_quality()
RETURNS TABLE(
    validation_check VARCHAR(50),
    total_records INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    issue_examples TEXT[]
) AS $$
BEGIN
    -- Check for missing classification names
    RETURN QUERY
    SELECT 
        'missing_classification_names'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM classification) as total_records,
        (SELECT COUNT(*)::INTEGER FROM classification 
         WHERE label IS NULL OR label = '' OR LENGTH(TRIM(label)) = 0) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM classification) > 0
            THEN (SELECT COUNT(*) FROM classification 
                  WHERE label IS NULL OR label = '' OR LENGTH(TRIM(label)) = 0)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM classification) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM classification 
                  WHERE label IS NULL OR label = '' OR LENGTH(TRIM(label)) = 0) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'ID: ' || id::TEXT || ' - Scheme: ' || COALESCE(scheme, 'NULL') || 
                   ' - Code: ' || COALESCE(code, 'NULL')
            FROM classification 
            WHERE label IS NULL OR label = '' OR LENGTH(TRIM(label)) = 0
            LIMIT 5
        ) as issue_examples;
        
    -- Check for duplicate classifications
    RETURN QUERY
    SELECT 
        'duplicate_classifications'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM classification) as total_records,
        (SELECT COUNT(*)::INTEGER FROM (
            SELECT scheme, code, COUNT(*) as duplicate_count
            FROM classification
            WHERE scheme IS NOT NULL AND code IS NOT NULL
            GROUP BY scheme, code
            HAVING COUNT(*) > 1
        ) duplicates) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM classification) > 0
            THEN (SELECT COUNT(*) FROM (
                SELECT scheme, code, COUNT(*) as duplicate_count
                FROM classification
                WHERE scheme IS NOT NULL AND code IS NOT NULL
                GROUP BY scheme, code
                HAVING COUNT(*) > 1
            ) duplicates)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM classification) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM (
                SELECT scheme, code, COUNT(*) as duplicate_count
                FROM classification
                WHERE scheme IS NOT NULL AND code IS NOT NULL
                GROUP BY scheme, code
                HAVING COUNT(*) > 1
            ) duplicates) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT scheme || '/' || code || ' (' || COUNT(*) || ' duplicates)'
            FROM classification
            WHERE scheme IS NOT NULL AND code IS NOT NULL
            GROUP BY scheme, code
            HAVING COUNT(*) > 1
            ORDER BY COUNT(*) DESC
            LIMIT 5
        ) as issue_examples;
        
    -- Check for low confidence classifications
    RETURN QUERY
    SELECT 
        'low_confidence_classifications'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset_classification) as total_records,
        (SELECT COUNT(*)::INTEGER FROM dataset_classification WHERE confidence < 0.3) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_classification) > 0
            THEN (SELECT COUNT(*) FROM dataset_classification WHERE confidence < 0.3)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset_classification) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset_classification WHERE confidence < 0.3) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'INFO'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset: ' || dc.dataset_id::TEXT || ' - Classification: ' || 
                   COALESCE(c.label, c.code) || ' (confidence: ' || 
                   ROUND(dc.confidence::NUMERIC, 2) || ')'
            FROM dataset_classification dc
            JOIN classification c ON dc.classification_id = c.id
            WHERE dc.confidence < 0.3
            ORDER BY dc.confidence
            LIMIT 5
        ) as issue_examples;
END
$$ LANGUAGE plpgsql;

-- Comprehensive validation report function
CREATE OR REPLACE FUNCTION generate_comprehensive_validation_report()
RETURNS TABLE(
    section VARCHAR(20),
    validation_check VARCHAR(50),
    status VARCHAR(10),
    total_checked INTEGER,
    issues_found INTEGER,
    issue_percentage DOUBLE PRECISION,
    details TEXT
) AS $$
BEGIN
    -- Migration validation
    RETURN QUERY
    SELECT 
        'MIGRATION'::VARCHAR(20) as section,
        validation_type::VARCHAR(50) as validation_check,
        validation_status as status,
        total_migrated as total_checked,
        missing_count as issues_found,
        CASE 
            WHEN missing_count = 0 THEN 0.0
            ELSE 100.0 - migration_percent
        END as issue_percentage,
        'Migration completeness: ' || ROUND(migration_percent::NUMERIC, 1) || '% complete' as details
    FROM validate_dataset_migration();
    
    -- Spatial validation
    RETURN QUERY
    SELECT 
        'SPATIAL'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        datasets_checked as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        'Sample issues in datasets: ' || COALESCE(array_to_string(sample_dataset_ids, ', '), 'None') as details
    FROM validate_spatial_data_integrity();
    
    -- Country validation
    RETURN QUERY
    SELECT 
        'COUNTRIES'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        total_records as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        COALESCE(array_to_string(issue_details[1:3], '; '), 'No issues found') as details
    FROM validate_country_code_consistency();
    
    -- Endpoint validation
    RETURN QUERY
    SELECT 
        'ENDPOINTS'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        total_endpoints as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        COALESCE(array_to_string(sample_issues[1:2], '; '), 'No issues found') as details
    FROM validate_endpoint_data_quality();
    
    -- Classification validation
    RETURN QUERY
    SELECT 
        'CLASSIFICATIONS'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        total_records as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        COALESCE(array_to_string(issue_examples[1:2], '; '), 'No issues found') as details
    FROM validate_classification_data_quality();
    
    -- Temporal validation
    RETURN QUERY
    SELECT 
        'TEMPORAL'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        total_datasets as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        COALESCE(array_to_string(sample_issues[1:2], '; '), 'No issues found') as details
    FROM validate_temporal_consistency();
    
    -- Coordinate system validation
    RETURN QUERY
    SELECT 
        'CRS'::VARCHAR(20) as section,
        validation_check::VARCHAR(50),
        validation_status as status,
        total_datasets as total_checked,
        issues_found,
        issue_percent as issue_percentage,
        COALESCE(array_to_string(sample_issues[1:2], '; '), 'No issues found') as details
    FROM validate_coordinate_systems();
END
$$ LANGUAGE plpgsql;

-- Function to fix common data quality issues
CREATE OR REPLACE FUNCTION fix_data_quality_issues(
    fix_invalid_geometries BOOLEAN DEFAULT false,
    fix_missing_srids BOOLEAN DEFAULT true,
    remove_orphaned_records BOOLEAN DEFAULT false
)
RETURNS TABLE(
    fix_type VARCHAR(50),
    records_processed INTEGER,
    records_fixed INTEGER,
    fix_status VARCHAR(20)
) AS $$
DECLARE
    fixed_count INTEGER;
    processed_count INTEGER;
BEGIN
    -- Fix missing SRIDs
    IF fix_missing_srids THEN
        SELECT COUNT(*) INTO processed_count
        FROM dataset_coverage 
        WHERE geometry IS NOT NULL AND ST_SRID(geometry) = 0;
        
        UPDATE dataset_coverage 
        SET geometry = ST_SetSRID(geometry, 4326)
        WHERE geometry IS NOT NULL AND ST_SRID(geometry) = 0;
        
        GET DIAGNOSTICS fixed_count = ROW_COUNT;
        
        RETURN QUERY SELECT 
            'fix_missing_srids'::VARCHAR(50),
            processed_count,
            fixed_count,
            'COMPLETED'::VARCHAR(20);
    END IF;
    
    -- Fix invalid geometries using ST_MakeValid
    IF fix_invalid_geometries THEN
        SELECT COUNT(*) INTO processed_count
        FROM dataset_coverage 
        WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry);
        
        UPDATE dataset_coverage 
        SET geometry = ST_MakeValid(geometry)
        WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry);
        
        GET DIAGNOSTICS fixed_count = ROW_COUNT;
        
        RETURN QUERY SELECT 
            'fix_invalid_geometries'::VARCHAR(50),
            processed_count,
            fixed_count,
            'COMPLETED'::VARCHAR(20);
    END IF;
    
    -- Remove orphaned dataset_country records
    IF remove_orphaned_records THEN
        SELECT COUNT(*) INTO processed_count
        FROM dataset_country dc
        LEFT JOIN dataset d ON dc.dataset_id = d.id
        LEFT JOIN country c ON dc.country_id = c.code
        WHERE d.id IS NULL OR c.code IS NULL;
        
        DELETE FROM dataset_country 
        WHERE id IN (
            SELECT dc.id 
            FROM dataset_country dc
            LEFT JOIN dataset d ON dc.dataset_id = d.id
            LEFT JOIN country c ON dc.country_id = c.code
            WHERE d.id IS NULL OR c.code IS NULL
        );
        
        GET DIAGNOSTICS fixed_count = ROW_COUNT;
        
        RETURN QUERY SELECT 
            'remove_orphaned_countries'::VARCHAR(50),
            processed_count,
            fixed_count,
            'COMPLETED'::VARCHAR(20);
            
        -- Remove orphaned dataset_endpoint records
        SELECT COUNT(*) INTO processed_count
        FROM dataset_endpoint de
        LEFT JOIN dataset d ON de.dataset_id = d.id
        WHERE d.id IS NULL;
        
        DELETE FROM dataset_endpoint 
        WHERE id IN (
            SELECT de.id 
            FROM dataset_endpoint de
            LEFT JOIN dataset d ON de.dataset_id = d.id
            WHERE d.id IS NULL
        );
        
        GET DIAGNOSTICS fixed_count = ROW_COUNT;
        
        RETURN QUERY SELECT 
            'remove_orphaned_endpoints'::VARCHAR(50),
            processed_count,
            fixed_count,
            'COMPLETED'::VARCHAR(20);
    END IF;
END
$$ LANGUAGE plpgsql;

-- Function to validate temporal consistency
CREATE OR REPLACE FUNCTION validate_temporal_consistency()
RETURNS TABLE(
    validation_check VARCHAR(50),
    total_datasets INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    sample_issues TEXT[]
) AS $$
BEGIN
    -- Check for invalid or inverted date ranges
    RETURN QUERY
    SELECT 
        'invalid_date_ranges'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset WHERE date_start IS NOT NULL OR date_end IS NOT NULL) as total_datasets,
        (SELECT COUNT(*)::INTEGER FROM dataset 
         WHERE (date_start IS NOT NULL AND date_end IS NOT NULL AND date_start > date_end)
            OR (date_start IS NOT NULL AND date_start > CURRENT_DATE)
            OR (date_end IS NOT NULL AND date_end > CURRENT_DATE)
            OR (date_start IS NOT NULL AND date_start < '1900-01-01')
            OR (date_end IS NOT NULL AND date_end < '1900-01-01')) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset WHERE date_start IS NOT NULL OR date_end IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset 
                  WHERE (date_start IS NOT NULL AND date_end IS NOT NULL AND date_start > date_end)
                     OR (date_start IS NOT NULL AND date_start > CURRENT_DATE)
                     OR (date_end IS NOT NULL AND date_end > CURRENT_DATE)
                     OR (date_start IS NOT NULL AND date_start < '1900-01-01')
                     OR (date_end IS NOT NULL AND date_end < '1900-01-01'))::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset WHERE date_start IS NOT NULL OR date_end IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset 
                  WHERE (date_start IS NOT NULL AND date_end IS NOT NULL AND date_start > date_end)
                     OR (date_start IS NOT NULL AND date_start > CURRENT_DATE)
                     OR (date_end IS NOT NULL AND date_end > CURRENT_DATE)
                     OR (date_start IS NOT NULL AND date_start < '1900-01-01')
                     OR (date_end IS NOT NULL AND date_end < '1900-01-01')) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'FAIL'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset ID: ' || id::TEXT || 
                   ' - Start: ' || COALESCE(date_start::TEXT, 'NULL') || 
                   ' - End: ' || COALESCE(date_end::TEXT, 'NULL')
            FROM dataset 
            WHERE (date_start IS NOT NULL AND date_end IS NOT NULL AND date_start > date_end)
               OR (date_start IS NOT NULL AND date_start > CURRENT_DATE)
               OR (date_end IS NOT NULL AND date_end > CURRENT_DATE)
               OR (date_start IS NOT NULL AND date_start < '1900-01-01')
               OR (date_end IS NOT NULL AND date_end < '1900-01-01')
            LIMIT 5
        ) as sample_issues;
        
    -- Check for missing temporal information where expected
    RETURN QUERY
    SELECT 
        'missing_temporal_info'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset WHERE data_type IN ('timeseries', 'satellite', 'climate')) as total_datasets,
        (SELECT COUNT(*)::INTEGER FROM dataset 
         WHERE data_type IN ('timeseries', 'satellite', 'climate')
           AND date_start IS NULL AND date_end IS NULL) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset WHERE data_type IN ('timeseries', 'satellite', 'climate')) > 0
            THEN (SELECT COUNT(*) FROM dataset 
                  WHERE data_type IN ('timeseries', 'satellite', 'climate')
                    AND date_start IS NULL AND date_end IS NULL)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset WHERE data_type IN ('timeseries', 'satellite', 'climate')) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset 
                  WHERE data_type IN ('timeseries', 'satellite', 'climate')
                    AND date_start IS NULL AND date_end IS NULL) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset ID: ' || id::TEXT || ' - Type: ' || data_type
            FROM dataset 
            WHERE data_type IN ('timeseries', 'satellite', 'climate')
              AND date_start IS NULL AND date_end IS NULL
            LIMIT 5
        ) as sample_issues;
END
$$ LANGUAGE plpgsql;

-- Function to validate coordinate systems
CREATE OR REPLACE FUNCTION validate_coordinate_systems()
RETURNS TABLE(
    validation_check VARCHAR(50),
    total_datasets INTEGER,
    issues_found INTEGER,
    issue_percent DOUBLE PRECISION,
    validation_status VARCHAR(10),
    sample_issues TEXT[]
) AS $$
BEGIN
    -- Check for invalid coordinate system values
    RETURN QUERY
    SELECT 
        'invalid_coordinate_systems'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset WHERE coordinate_system IS NOT NULL) as total_datasets,
        (SELECT COUNT(*)::INTEGER FROM dataset 
         WHERE coordinate_system IS NOT NULL 
           AND coordinate_system NOT IN ('EPSG:4326', 'EPSG:3857', 'EPSG:27700', 'EPSG:3035', 'EPSG:32633', 'EPSG:32634', 'CRS84')
           AND NOT (coordinate_system ~ '^EPSG:[0-9]+$')) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset WHERE coordinate_system IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset 
                  WHERE coordinate_system IS NOT NULL 
                    AND coordinate_system NOT IN ('EPSG:4326', 'EPSG:3857', 'EPSG:27700', 'EPSG:3035', 'EPSG:32633', 'EPSG:32634', 'CRS84')
                    AND NOT (coordinate_system ~ '^EPSG:[0-9]+$'))::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset WHERE coordinate_system IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset 
                  WHERE coordinate_system IS NOT NULL 
                    AND coordinate_system NOT IN ('EPSG:4326', 'EPSG:3857', 'EPSG:27700', 'EPSG:3035', 'EPSG:32633', 'EPSG:32634', 'CRS84')
                    AND NOT (coordinate_system ~ '^EPSG:[0-9]+$')) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset ID: ' || id::TEXT || ' - CRS: ' || coordinate_system
            FROM dataset 
            WHERE coordinate_system IS NOT NULL 
              AND coordinate_system NOT IN ('EPSG:4326', 'EPSG:3857', 'EPSG:27700', 'EPSG:3035', 'EPSG:32633', 'EPSG:32634', 'CRS84')
              AND NOT (coordinate_system ~ '^EPSG:[0-9]+$')
            LIMIT 5
        ) as sample_issues;
        
    -- Check for SRID mismatches between dataset.coordinate_system and geometry SRID
    RETURN QUERY
    SELECT 
        'srid_coordinate_system_mismatch'::VARCHAR(50) as validation_check,
        (SELECT COUNT(*)::INTEGER FROM dataset d 
         JOIN dataset_coverage dc ON d.id = dc.dataset_id 
         WHERE d.coordinate_system IS NOT NULL AND dc.geometry IS NOT NULL) as total_datasets,
        (SELECT COUNT(*)::INTEGER FROM dataset d 
         JOIN dataset_coverage dc ON d.id = dc.dataset_id 
         WHERE d.coordinate_system IS NOT NULL 
           AND dc.geometry IS NOT NULL
           AND d.coordinate_system ~ '^EPSG:[0-9]+$'
           AND ST_SRID(dc.geometry) != SUBSTRING(d.coordinate_system FROM 'EPSG:([0-9]+)')::INTEGER) as issues_found,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset d 
                  JOIN dataset_coverage dc ON d.id = dc.dataset_id 
                  WHERE d.coordinate_system IS NOT NULL AND dc.geometry IS NOT NULL) > 0
            THEN (SELECT COUNT(*) FROM dataset d 
                  JOIN dataset_coverage dc ON d.id = dc.dataset_id 
                  WHERE d.coordinate_system IS NOT NULL 
                    AND dc.geometry IS NOT NULL
                    AND d.coordinate_system ~ '^EPSG:[0-9]+$'
                    AND ST_SRID(dc.geometry) != SUBSTRING(d.coordinate_system FROM 'EPSG:([0-9]+)')::INTEGER)::DOUBLE PRECISION / 
                 (SELECT COUNT(*) FROM dataset d 
                  JOIN dataset_coverage dc ON d.id = dc.dataset_id 
                  WHERE d.coordinate_system IS NOT NULL AND dc.geometry IS NOT NULL) * 100
            ELSE 0
        END as issue_percent,
        CASE 
            WHEN (SELECT COUNT(*) FROM dataset d 
                  JOIN dataset_coverage dc ON d.id = dc.dataset_id 
                  WHERE d.coordinate_system IS NOT NULL 
                    AND dc.geometry IS NOT NULL
                    AND d.coordinate_system ~ '^EPSG:[0-9]+$'
                    AND ST_SRID(dc.geometry) != SUBSTRING(d.coordinate_system FROM 'EPSG:([0-9]+)')::INTEGER) = 0
            THEN 'PASS'::VARCHAR(10)
            ELSE 'WARN'::VARCHAR(10)
        END as validation_status,
        ARRAY(
            SELECT 'Dataset ID: ' || d.id::TEXT || 
                   ' - Declared CRS: ' || d.coordinate_system || 
                   ' - Geometry SRID: ' || ST_SRID(dc.geometry)::TEXT
            FROM dataset d 
            JOIN dataset_coverage dc ON d.id = dc.dataset_id 
            WHERE d.coordinate_system IS NOT NULL 
              AND dc.geometry IS NOT NULL
              AND d.coordinate_system ~ '^EPSG:[0-9]+$'
              AND ST_SRID(dc.geometry) != SUBSTRING(d.coordinate_system FROM 'EPSG:([0-9]+)')::INTEGER
            LIMIT 5
        ) as sample_issues;
END
$$ LANGUAGE plpgsql;

-- Create view for ongoing data quality monitoring
CREATE OR REPLACE VIEW data_quality_dashboard AS
SELECT 
    'Data Quality Summary' as dashboard_section,
    jsonb_build_object(
        'migration_status', (
            SELECT jsonb_object_agg(
                validation_type,
                jsonb_build_object(
                    'status', validation_status,
                    'completeness_percent', migration_percent,
                    'missing_count', missing_count
                )
            )
            FROM validate_dataset_migration()
        ),
        'critical_issues', (
            SELECT COUNT(*)
            FROM generate_comprehensive_validation_report()
            WHERE status IN ('FAIL', 'ERROR')
        ),
        'warnings', (
            SELECT COUNT(*)
            FROM generate_comprehensive_validation_report()
            WHERE status = 'WARN'
        ),
        'passed_checks', (
            SELECT COUNT(*)
            FROM generate_comprehensive_validation_report()
            WHERE status = 'PASS'
        )
    ) as summary_metrics;